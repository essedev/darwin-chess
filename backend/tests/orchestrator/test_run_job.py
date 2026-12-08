"""The `run_job` tool: a job needs a purpose, and its status reads back with it."""

from pathlib import Path
from typing import cast

import pytest

from darwin.config import Settings
from darwin.ledger.store import Ledger
from darwin.orchestrator.jobs import Jobs
from darwin.orchestrator.sandbox import Sandbox
from darwin.orchestrator.tools import SessionTools, ToolError
from darwin.referee.judge import Phase


async def tools(tmp_path: Path, ledger: Ledger) -> tuple[SessionTools, int]:
    await ledger.seed("0" * 40)
    experiment = await ledger.start_experiment(
        kind="iteration", phase=Phase.EVOLUTION, base_commit="0" * 40,
        base_generation_id=0, trigger="start",
    )  # fmt: skip
    settings = Settings(data_dir=tmp_path)

    async def ignore(_job_id: int) -> None:
        return None

    jobs = Jobs(settings, ledger, on_done=ignore)
    session = SessionTools(settings, ledger, jobs, cast(Sandbox, None), experiment, "0" * 40, None)
    return session, experiment


@pytest.mark.parametrize("purpose", [None, "", "   "])
async def test_a_job_without_a_purpose_is_refused(
    tmp_path: Path, ledger: Ledger, purpose: str | None
) -> None:
    session, _ = await tools(tmp_path, ledger)
    with pytest.raises(ToolError, match="purpose"):
        await session.run_job({"action": "start", "command": "true", "purpose": purpose})
    assert await ledger.jobs() == []


async def test_the_status_names_each_job_by_its_purpose(tmp_path: Path, ledger: Ledger) -> None:
    session, experiment = await tools(tmp_path, ledger)
    job = await ledger.start_job(experiment, "python3 selfplay.py", "Self-play games", 2, 2)
    await ledger.finish_job(job, "killed", None, "time limit\n")
    status = await session.run_job({"action": "status"})
    assert f"job {job}: killed (exit None) Self-play games: `python3 selfplay.py`" in status


async def test_a_running_job_reads_with_its_clock_and_log_so_far(
    tmp_path: Path, ledger: Ledger, monkeypatch: pytest.MonkeyPatch
) -> None:
    session, experiment = await tools(tmp_path, ledger)
    job = await ledger.start_job(experiment, "python3 farm.py", "A long match", 4, 20)

    async def live_log(job_id: int) -> str:  # the container's side is tested with Docker
        return "180 games score 0.528\n"

    monkeypatch.setattr(session.jobs, "live_log", live_log)
    status = await session.run_job({"action": "status"})
    assert f"job {job}: running for 0.0 of its 20 hours A long match" in status
    assert "log so far: 180 games score 0.528" in status


async def test_stopping_a_job_that_is_not_running_is_refused(
    tmp_path: Path, ledger: Ledger
) -> None:
    session, experiment = await tools(tmp_path, ledger)
    job = await ledger.start_job(experiment, "true", "Done already", 1, 1)
    await ledger.finish_job(job, "done", 0, "")
    with pytest.raises(ToolError, match="not running"):
        await session.run_job({"action": "stop", "job_id": job})
