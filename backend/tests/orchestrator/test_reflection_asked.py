"""A reflection asked by the host out of turn: the next session reflects, once. No container
and no model: the session runner is a stand-in that records what it was asked to run."""

from pathlib import Path
from typing import Any

import pytest

from darwin.config import Settings
from darwin.ledger.store import Ledger
from darwin.orchestrator.loop import REFLECT_FILE, Orchestrator
from darwin.orchestrator.session import Outcome


async def run_sessions(orch: Orchestrator, n: int) -> list[tuple[str, str]]:
    runs: list[tuple[str, str]] = []

    async def record(*, kind: str, trigger: str, **_: Any) -> Outcome:
        runs.append((kind, trigger))
        return Outcome(len(runs), None, "reflected" if kind == "reflection" else "running", 0.0)

    orch.sessions.run = record  # type: ignore[method-assign]
    await orch.agent_loop(max_sessions=n)
    return runs


async def test_an_asked_reflection_runs_once_and_keeps_the_waiting_event(
    tmp_path: Path, ledger: Ledger, monkeypatch: pytest.MonkeyPatch
) -> None:
    await ledger.seed("0" * 40)
    settings = Settings(data_dir=tmp_path, llm_provider="anthropic", daily_budget_usd=100.0)
    orch = Orchestrator(settings, ledger)
    (tmp_path / "control").mkdir()
    (tmp_path / "control" / REFLECT_FILE).touch()
    runs = await run_sessions(orch, 2)
    assert runs == [("reflection", "asked"), ("iteration", "start")]
    assert not (tmp_path / "control" / REFLECT_FILE).exists()
