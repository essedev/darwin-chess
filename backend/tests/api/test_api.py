import asyncio
import json
import os
import time
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from darwin.api import live as live_module
from darwin.api.app import app
from darwin.api.live import Follower, LiveGame, MatchStreams, read_live_game
from darwin.config import get_settings
from darwin.ledger import commentary, lichess
from darwin.ledger import models as m
from darwin.ledger.store import Ledger
from darwin.referee.judge import Phase, Verdict
from darwin.referee.models import Gate, GateResult


@pytest.fixture
def client(
    ledger_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("DARWIN_LEDGER_URL", ledger_url)
    monkeypatch.setenv("DARWIN_DATA_DIR", str(tmp_path / "data"))
    get_settings.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def seed(ledger_url: str) -> None:
    async def go() -> None:
        ledger = Ledger(ledger_url)
        await ledger.seed("0" * 40)
        exp = await ledger.start_experiment(
            kind="iteration",
            phase=Phase.GENESIS,
            base_commit="0" * 40,
            base_generation_id=0,
            trigger="start",
        )
        await ledger.set_submission(exp, "Write the move generator", "a" * 40, {"files": 3})
        await ledger.add_llm_call(
            exp, "claude-haiku-5-5", input_tokens=300, cached_tokens=900, output_tokens=50,
            cost_usd=0.004, cache_write_tokens=100,
        )  # fmt: skip
        thought = await ledger.add_event(exp, "thought", {"text": "Bitboards first."})
        await commentary.add(
            ledger, commentary.Subject(commentary.THOUGHT, thought), text_it="Prima le bitboard.",
            text_en="Bitboards first.", model="m", input_tokens=1, output_tokens=1, cost_usd=0.0,
        )  # fmt: skip
        await ledger.record_verdict(
            exp,
            Verdict(
                False, [GateResult(Gate.PERFT, False, {"problem": "wrong_count"}, 9)], None, None
            ),
        )
        await ledger.close()

    asyncio.run(go())


def test_overview_before_the_seed_says_not_ready(client: TestClient) -> None:
    assert client.get("/api/overview").json() == {"ready": False}


def test_overview_tells_the_story(client: TestClient, ledger_url: str) -> None:
    seed(ledger_url)
    body = client.get("/api/overview").json()
    assert body["phase"] == "genesis"
    assert body["champion"]["id"] == 0
    assert body["current"]["hypothesis"] == "Write the move generator"
    assert body["current"]["gates"] == [
        {"gate": "perft", "passed": False, "detail": {"problem": "wrong_count"}}
    ]
    assert body["experiments"]["total"] == 1
    assert body["spend"]["tokens"] == {
        "input": 300,
        "cached": 900,
        "cache_write": 100,
        "output": 50,
    }
    assert body["spend"]["model"] and body["spend"]["effort"]
    assert body["events"][-1]["payload"] == {"text": "Bitboards first."}
    assert body["events"][-1]["text_it"] == "Prima le bitboard."


def test_live_game_follows_the_newest_running_game(tmp_path: Path) -> None:
    match = tmp_path / "abc"
    match.mkdir()
    lines = [
        {
            "event": "game_started",
            "game": 1,
            "white": "candidate",
            "black": "random",
            "start_fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        },
        {"event": "move", "game": 1, "move": "e2e4"},
        {
            "event": "game_started",
            "game": 2,
            "white": "random",
            "black": "candidate",
            "start_fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        },
        {"event": "move", "game": 1, "move": "e7e5"},
        {"event": "game_finished", "game": 2, "result": "1-0", "termination": "illegal_move"},
    ]
    (match / "events.ndjson").write_text("\n".join(json.dumps(x) for x in lines) + '\n{"event"')
    game = read_live_game(MatchStreams(tmp_path))
    assert game is not None
    assert (game["game"], game["san"], game["last_move"]) == (1, ["e4", "e5"], "e7e5")
    assert game["result"] is None
    assert game["tally"]["candidate"] == {"wins": 0, "draws": 0, "losses": 1}
    assert game["running"] == 1


def test_lichess_without_games_is_empty(client: TestClient) -> None:
    assert client.get("/api/lichess").json() == {
        "live": None,
        "profile_url": "https://lichess.org/@/darwin-chess-bot/all",
        "recent": [],
        "performance": {},
    }


def test_lichess_shows_the_live_game_and_the_finished_ones(
    client: TestClient, ledger_url: str, tmp_path: Path
) -> None:
    async def go() -> None:
        ledger = Ledger(ledger_url)
        await ledger.seed("0" * 40)
        await lichess.start_game(
            ledger,
            lichess_id="AbCd1234",
            generation_id=0,
            color="black",
            opponent="maia1",
            opponent_rating=1500,
            opponent_title="BOT",
            rated=True,
            time_control="180+2",
        )
        await lichess.finish_game(
            ledger, "AbCd1234", status="mate", result="win", moves="e2e4", rating_after=1520
        )
        await ledger.close()

    asyncio.run(go())
    current = tmp_path / "data" / "lichess" / "current.json"
    current.parent.mkdir(parents=True)
    state = {
        "game_id": "XyZ98765",
        "url": "https://lichess.org/XyZ98765",
        "generation": 0,
        "color": "white",
        "opponent": {"name": "maia5", "rating": 1600, "title": "BOT"},
        "time_control": "180+2",
        "initial_fen": "startpos",
        "moves": ["e2e4", "e7e5", "g1f3"],
        "wtime": 170000,
        "btime": 175000,
        "status": "started",
        "result": None,
        "updated_at": "2026-11-25T10:00:00+00:00",
    }
    current.write_text(json.dumps(state))

    body = client.get("/api/lichess").json()
    live = body["live"]
    assert live["game_id"] == "XyZ98765"
    assert live["opponent"] == {"name": "maia5", "rating": 1600, "title": "BOT"}
    assert live["san"] == ["e4", "e5", "Nf3"]
    assert live["last_move"] == "g1f3"
    assert live["fen"].startswith("rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b")
    assert body["recent"] == [
        {
            "lichess_id": "AbCd1234",
            "url": "https://lichess.org/AbCd1234",
            "opponent": "maia1",
            "opponent_rating": 1500,
            "opponent_title": "BOT",
            "color": "black",
            "result": "win",
            "status": "mate",
            "generation_id": 0,
            "time_control": "180+2",
            "finished_at": body["recent"][0]["finished_at"],
            "commentary": None,
        }
    ]
    assert body["performance"] == {
        "0": {"games": 1, "wins": 1, "draws": 0, "losses": 0, "performance": 1900}
    }

    current.write_text(json.dumps({**state, "status": "mate", "result": "win"}))
    assert client.get("/api/lichess").json()["live"] is None


def test_overview_lists_only_the_running_jobs(client: TestClient, ledger_url: str) -> None:
    seed(ledger_url)

    async def go() -> None:
        ledger = Ledger(ledger_url)
        async with ledger.session() as s:
            s.add(
                m.Job(
                    experiment_id=1,
                    command="selfplay --games 100",
                    purpose="Self-play games for tuning",
                    cpus=2,
                    max_hours=4,
                )
            )
            s.add(
                m.Job(
                    experiment_id=1,
                    command="train",
                    cpus=2,
                    max_hours=1,
                    status="failed",
                    exit_code=2,
                    finished_at=m.utcnow(),
                )
            )
        await ledger.close()

    asyncio.run(go())
    jobs = client.get("/api/overview").json()["jobs"]
    assert [(j["purpose"], j["command"], j["max_hours"]) for j in jobs["running"]] == [
        ("Self-play games for tuning", "selfplay --games 100", 4)
    ]
    assert jobs["running"][0]["experiment_id"] == 1
    # How a job ended belongs to its session's page, not to the live view.
    assert jobs.keys() == {"running"}


def test_the_board_follows_one_game_to_its_end_then_holds_it() -> None:
    now = [0.0]
    follower = Follower(hold_s=3.0, clock=lambda: now[0])
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    first, second = (
        LiveGame("m1", 1, "candidate", "champion", fen),
        LiveGame("m1", 2, "champion", "candidate", fen),
    )
    assert follower.pick([first, second]) is first
    third = LiveGame("m1", 3, "candidate", "champion", fen)
    assert follower.pick([first, second, third]) is first  # a newer game does not steal the board
    first.result = "1-0"
    assert follower.pick([first, second, third]) is first  # the final position stays a moment
    now[0] = 2.9
    assert follower.pick([first, second, third]) is first
    now[0] = 3.1
    assert follower.pick([first, second, third]) is second  # then the oldest still running
    batch = LiveGame("m2", 1, "candidate", "champion", fen)
    assert follower.pick([batch]) is batch  # a new batch: its own games


def test_a_match_untouched_for_ten_minutes_leaves_the_board(tmp_path: Path) -> None:
    match = tmp_path / "abc"
    match.mkdir()
    stream = match / "events.ndjson"
    lines = [
        {"event": "game_started", "game": 1, "white": "gen-38", "black": "stockfish-2800",
         "start_fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"},
        {"event": "move", "game": 1, "move": "e2e4"},
        {"event": "game_finished", "game": 1, "result": "0-1", "termination": "mate"},
    ]  # fmt: skip
    stream.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    written = stream.stat().st_mtime
    matches = MatchStreams(tmp_path)
    assert read_live_game(matches, now=written + 599) is not None  # the finish shows a while
    assert read_live_game(matches, now=written + 601) is None


def _write_stream(match: Path, at: float) -> Path:
    match.mkdir(exist_ok=True)
    stream = match / "events.ndjson"
    stream.write_text("{}\n")
    os.utime(stream, (at, at))
    return stream


def test_the_poller_leaves_the_archive_alone_and_still_sees_every_match_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now, clock = time.time(), [0.0]
    old = [_write_stream(tmp_path / f"old{i}", now - 5000) for i in range(20)]
    matches = MatchStreams(tmp_path, clock=lambda: clock[0])
    assert matches.newest(now) is None

    looked_at: list[Path] = []
    modified = live_module._modified

    def watched(path: Path) -> float | None:
        looked_at.append(path)
        return modified(path)

    monkeypatch.setattr(live_module, "_modified", watched)
    assert matches.newest(now) is None
    assert looked_at == [tmp_path]  # nothing new: the archive is not read again

    started = tmp_path / "new"
    started.mkdir()  # the folder comes first, the stream a moment later
    os.utime(tmp_path, (now + 1, now + 1))
    assert matches.newest(now) is None
    stream = _write_stream(started, now)
    os.utime(tmp_path, (now + 1, now + 1))
    looked_at.clear()
    assert matches.newest(now) == stream
    assert len(looked_at) == 2

    os.utime(old[3], (now + 5, now + 5))  # an old match resumes in its folder
    assert matches.newest(now + 5) == stream
    clock[0] = live_module.RESCAN_S
    assert matches.newest(now + 5) == old[3]


def test_the_overview_says_until_when_the_agent_waits(client: TestClient, ledger_url: str) -> None:
    seed(ledger_url)

    async def go(hours: float) -> int:
        ledger = Ledger(ledger_url)
        exp = await ledger.start_experiment(
            kind="iteration", phase=Phase.EVOLUTION, base_commit="0" * 40,
            base_generation_id=0, trigger="continue",
        )  # fmt: skip
        await ledger.add_event(exp, "status", {"state": "waiting", "hours": hours})
        await ledger.finish_experiment(exp, "unsubmitted")
        await ledger.close()
        return exp

    waiting_session = asyncio.run(go(4.0))
    body = client.get("/api/overview").json()
    assert body["agent"] == "waiting"
    waiting = body["waiting"]
    assert waiting["session"] == waiting_session
    since, until = (datetime.fromisoformat(waiting[k]) for k in ("since", "until"))
    assert until - since == timedelta(hours=4)

    asyncio.run(go(0.0))  # a wait already over: the agent is idle again
    body = client.get("/api/overview").json()
    assert (body["agent"], body["waiting"]) == ("idle", None)


def test_a_paused_agent_is_frozen_and_waits_for_nothing(
    client: TestClient, ledger_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(ledger_url)

    async def go() -> None:
        ledger = Ledger(ledger_url)
        exp = await ledger.start_experiment(
            kind="iteration", phase=Phase.EVOLUTION, base_commit="0" * 40,
            base_generation_id=0, trigger="continue",
        )  # fmt: skip
        await ledger.add_event(exp, "status", {"state": "waiting", "hours": 4.0})
        await ledger.finish_experiment(exp, "unsubmitted")
        await ledger.close()

    asyncio.run(go())
    monkeypatch.setenv("DARWIN_AGENT_ENABLED", "false")
    get_settings.cache_clear()
    body = client.get("/api/overview").json()
    assert (body["agent"], body["waiting"]) == ("frozen", None)
