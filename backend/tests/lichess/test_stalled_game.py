"""A game Lichess lost track of: the stream stays open on keep-alives and nobody ever moves.
The bot must leave it and go back to playing. No engine runs here."""

import asyncio
import contextlib
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from darwin.config import Settings
from darwin.ledger import lichess as records
from darwin.ledger.store import Ledger
from darwin.lichess import game as game_module
from darwin.lichess.client import LichessClient
from darwin.lichess.game import Game
from darwin.referee import uci
from darwin.referee.models import EngineSpec

from . import fake_lichess
from .conftest import bot_settings, running_bot, until
from .fake_lichess import GAME_ID, FakeLichess


@pytest.fixture(autouse=True)
def short_clocks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fake_lichess, "CLOCK_MS", 100)
    monkeypatch.setattr(game_module, "STALL_MARGIN_S", 0.3)
    monkeypatch.setattr(game_module, "RATING_SETTLE_S", 0.0)


async def test_a_silent_game_is_checked_once_more_then_aborted(
    tmp_path: Path, fake: FakeLichess, lichess_url: str, ledger: Ledger
) -> None:
    fake.lost = True
    await ledger.seed("0" * 40)
    client = LichessClient(lichess_url, "test-token")
    game = Game(
        bot_settings(tmp_path, lichess_url), ledger, client,
        game_id=GAME_ID, color="black", me="darwinbot",
    )  # fmt: skip
    async with asyncio.timeout(10):
        await game._follow(0, None)
    await client.close()

    assert game.abandoned
    assert fake.games_opened == 2  # the end may have been missed: one reconnection first
    assert fake.aborted == [GAME_ID]
    assert game.live is not None and game.live.result == "aborted"


async def test_the_bot_is_free_again_and_does_not_take_the_stalled_game_back(
    tmp_path: Path,
    fake: FakeLichess,
    lichess_url: str,
    ledger: Ledger,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake.lost = True
    await ledger.seed("0" * 40)

    async def champion() -> tuple[int, EngineSpec] | None:
        return 0, EngineSpec(name="gen-0", image="none", command=("none",))

    @contextlib.asynccontextmanager
    async def no_engine(settings: Settings, spec: EngineSpec) -> AsyncIterator[uci.UciSession]:
        raise uci.EngineFault("no Docker here")  # the game goes on without an engine
        yield

    monkeypatch.setattr(uci, "session", no_engine)
    async with running_bot(bot_settings(tmp_path, lichess_url), ledger, champion) as bot:
        fake.start_game()
        await until(lambda: bot.stalled == {GAME_ID}, 10)
        await until(lambda: not bot.busy(), 5)
        opened = fake.games_opened

        fake.start_game()  # announced again, as after a reconnection
        await asyncio.sleep(0.5)
        assert not bot.busy()
        assert fake.games_opened == opened
    (row,) = await records.games(ledger)
    assert (row.status, row.result) == ("aborted", "aborted")
