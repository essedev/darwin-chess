"""The network goes away without closing the connections, as when a cable is unplugged: the
sockets stay open and nothing arrives any more, not even a keep-alive. No engine runs here."""

import asyncio
from pathlib import Path

import pytest

from darwin.ledger.store import Ledger
from darwin.lichess import client as client_module
from darwin.lichess.client import LichessClient
from darwin.lichess.game import Game
from darwin.referee.models import EngineSpec

from .conftest import bot_settings, running_bot, until
from .fake_lichess import GAME_ID, FakeLichess
from .test_lobby import offer


async def test_the_bot_reopens_a_dead_event_stream_and_hears_the_next_challenge(
    tmp_path: Path,
    fake: FakeLichess,
    lichess_url: str,
    ledger: Ledger,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Longer than the second between two keep-alives of the fake server.
    monkeypatch.setattr(client_module, "SILENCE_S", 2.0)
    await ledger.seed("0" * 40)

    async def champion() -> tuple[int, EngineSpec] | None:
        return 0, EngineSpec(name="gen-0", image="none", command=("none",))

    async with running_bot(bot_settings(tmp_path, lichess_url), ledger, champion):
        await until(lambda: fake.streams_opened == 1, 5)
        await asyncio.sleep(3)
        assert fake.streams_opened == 1  # quiet is not dead: keep-alives hold it open

        fake.dead_streams = 1
        await until(lambda: fake.streams_opened == 2, 10)
        fake.events.put_nowait(offer("in1", "Fine"))
        await until(lambda: fake.accepted == ["in1"], 5)


async def test_a_dead_game_stream_is_opened_again(
    tmp_path: Path,
    fake: FakeLichess,
    lichess_url: str,
    ledger: Ledger,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(client_module, "SILENCE_S", 0.5)
    await ledger.seed("0" * 40)
    client = LichessClient(lichess_url, "test-token")
    game = Game(
        bot_settings(tmp_path, lichess_url), ledger, client,
        game_id=GAME_ID, color="white", me="darwinbot",
    )  # fmt: skip
    following = asyncio.create_task(game._follow(0, None))
    # The fake game sends nothing after its first event. Its clocks allow five minutes.
    await until(lambda: fake.games_opened >= 2, 10)
    following.cancel()
    await asyncio.gather(following, return_exceptions=True)
    await client.close()
    assert not game.abandoned
