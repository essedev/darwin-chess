"""What a monitor reads: the bot is silent when no game has started for hours."""

import asyncio
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from darwin.api.app import app
from darwin.config import get_settings
from darwin.ledger import lichess
from darwin.ledger import models as m
from darwin.ledger.store import Ledger


@pytest.fixture
def client(
    ledger_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("DARWIN_LEDGER_URL", ledger_url)
    monkeypatch.setenv("DARWIN_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DARWIN_LICHESS_ENABLED", "true")
    get_settings.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def game_started(ledger_url: str, hours_ago: float) -> None:
    async def write() -> None:
        ledger = Ledger(ledger_url)
        await ledger.seed("0" * 40)
        await lichess.start_game(
            ledger, lichess_id="AbCd1234", generation_id=0, color="white", opponent="maia1",
            opponent_rating=1500, opponent_title="BOT", rated=True, time_control="180+2",
        )  # fmt: skip
        async with ledger.session() as s:
            when = m.utcnow() - timedelta(hours=hours_ago)
            await s.execute(update(m.LichessGame).values(created_at=when))
        await ledger.close()

    asyncio.run(write())


@pytest.mark.parametrize(("hours_ago", "status", "code"), [(3, "ok", 200), (7, "silent", 503)])
def test_a_long_silence_is_a_failure(
    client: TestClient, ledger_url: str, hours_ago: float, status: str, code: int
) -> None:
    game_started(ledger_url, hours_ago)
    response = client.get("/api/health/bot")
    assert (response.status_code, response.json()["status"]) == (code, status)


def test_without_a_bot_there_is_nothing_to_watch(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DARWIN_LICHESS_ENABLED", "false")
    get_settings.cache_clear()
    response = client.get("/api/health/bot")
    assert (response.status_code, response.json()) == (200, {"status": "off"})
