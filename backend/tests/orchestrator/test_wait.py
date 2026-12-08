"""`wait`: the agent ends a session and the next one waits for an event instead of starting
two minutes later. No container and no model: the session runner is a stand-in."""

import asyncio
import time
from pathlib import Path
from typing import Any, cast

import pytest
from sqlalchemy import select

from darwin.config import Settings
from darwin.ledger import models as m
from darwin.ledger.store import Ledger
from darwin.orchestrator import loop
from darwin.orchestrator.jobs import Jobs
from darwin.orchestrator.loop import REFLECT_FILE, WAIT_OVER, Orchestrator
from darwin.orchestrator.sandbox import Sandbox
from darwin.orchestrator.session import Outcome
from darwin.orchestrator.tools import SessionTools, ToolError
from darwin.referee.judge import Phase

SECOND = 1 / 3600  # in hours


async def tools(tmp_path: Path, ledger: Ledger) -> SessionTools:
    await ledger.seed("0" * 40)
    current = await ledger.start_experiment(
        kind="iteration", phase=Phase.EVOLUTION, base_commit="0" * 40,
        base_generation_id=0, trigger="continue",
    )  # fmt: skip
    return SessionTools(Settings(data_dir=tmp_path, job_max_hours=24.0), ledger,
                        cast(Jobs, None), cast(Sandbox, None), current, "0" * 40, None)  # fmt: skip


async def test_wait_ends_the_session_with_the_hours_capped(tmp_path: Path, ledger: Ledger) -> None:
    session = await tools(tmp_path, ledger)
    text = await session.call("wait", {"hours": 100})
    assert session.wait_hours == 24.0
    assert text.startswith("This session is over")
    async with ledger.session() as s:  # for the site: until when it waits
        statuses = (await s.scalars(select(m.AgentEvent.payload))).all()
    assert {"state": "waiting", "hours": 24.0} in statuses
    with pytest.raises(ToolError, match="called wait"):
        await session.call("experiments", {})


async def test_wait_defaults_to_four_hours_and_refuses_nonsense(
    tmp_path: Path, ledger: Ledger
) -> None:
    session = await tools(tmp_path, ledger)
    with pytest.raises(ToolError, match="number"):
        await session.call("wait", {"hours": "soon"})
    assert session.wait_hours is None
    await session.call("wait", {})
    assert session.wait_hours == 4.0


def orchestrator(tmp_path: Path, ledger: Ledger) -> Orchestrator:
    settings = Settings(data_dir=tmp_path, llm_provider="anthropic", daily_budget_usd=100.0)
    (tmp_path / "control").mkdir(exist_ok=True)
    return Orchestrator(settings, ledger)


async def run_sessions(orch: Orchestrator, outcomes: list[Outcome]) -> list[tuple[str, str, float]]:
    """Runs one session per outcome, recording kind, trigger and the time it started."""
    runs: list[tuple[str, str, float]] = []

    async def record(*, kind: str, trigger: str, **_: Any) -> Outcome:
        runs.append((kind, trigger, time.monotonic()))
        return outcomes[len(runs) - 1]

    orch.sessions.run = record  # type: ignore[method-assign]
    await orch.agent_loop(max_sessions=len(outcomes))
    return runs


async def test_the_next_session_starts_at_the_first_event(
    tmp_path: Path, ledger: Ledger, monkeypatch: pytest.MonkeyPatch
) -> None:
    await ledger.seed("0" * 40)
    monkeypatch.setattr(loop, "RETRY_AFTER_FAILURE_S", 3600.0)  # never the two minutes
    orch = orchestrator(tmp_path, ledger)
    waiting = Outcome(1, None, "unsubmitted", 0.0, wait_hours=1.0)

    async def job_ends() -> None:
        await asyncio.sleep(0.2)
        await orch._job_done(33)

    ending = asyncio.create_task(job_ends())
    started = time.monotonic()
    runs = await asyncio.wait_for(
        run_sessions(orch, [waiting, Outcome(2, None, "unsubmitted", 0.0)]), 5
    )
    await ending
    assert [trigger for _, trigger, _ in runs] == ["start", "job_done:33"]
    assert runs[1][2] - started < 2


async def test_without_an_event_the_wait_ends_on_its_own(tmp_path: Path, ledger: Ledger) -> None:
    await ledger.seed("0" * 40)
    orch = orchestrator(tmp_path, ledger)
    waiting = Outcome(1, None, "unsubmitted", 0.0, wait_hours=0.3 * SECOND)
    runs = await asyncio.wait_for(
        run_sessions(orch, [waiting, Outcome(2, None, "reflected", 0.0)]), 5
    )
    assert [trigger for _, trigger, _ in runs] == ["start", WAIT_OVER]


async def test_an_event_from_the_waiting_session_wakes_the_next_at_once(
    tmp_path: Path, ledger: Ledger
) -> None:
    """A verdict that came while the session ran is news the session never saw."""
    await ledger.seed("0" * 40)
    orch = orchestrator(tmp_path, ledger)
    orch.triggers.append("verdict:12")  # queued behind "start", as during the first session
    waiting = Outcome(1, None, "unsubmitted", 0.0, wait_hours=1.0)
    runs = await asyncio.wait_for(
        run_sessions(orch, [waiting, Outcome(2, None, "reflected", 0.0)]), 5
    )
    assert [trigger for _, trigger, _ in runs] == ["start", "verdict:12"]


async def test_an_asked_reflection_ends_the_wait(tmp_path: Path, ledger: Ledger) -> None:
    await ledger.seed("0" * 40)
    orch = orchestrator(tmp_path, ledger)
    waiting = Outcome(1, None, "unsubmitted", 0.0, wait_hours=1.0)

    async def host_asks() -> None:
        await asyncio.sleep(0.2)
        (tmp_path / "control" / REFLECT_FILE).touch()

    asking = asyncio.create_task(host_asks())
    runs = await asyncio.wait_for(
        run_sessions(orch, [waiting, Outcome(2, None, "reflected", 0.0)]), 10
    )
    await asking
    assert [(kind, trigger) for kind, trigger, _ in runs] == [
        ("iteration", "start"),
        ("reflection", "asked"),
    ]
