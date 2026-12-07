"""Runs of bare sessions read as one entry, on the real ledger: the site's pages of
experiments and the agent's `experiments` tool."""

from pathlib import Path
from typing import Any, cast

import pytest

from darwin.config import Settings
from darwin.ledger import history
from darwin.ledger.runs import group
from darwin.ledger.store import Ledger
from darwin.orchestrator.jobs import Jobs
from darwin.orchestrator.sandbox import Sandbox
from darwin.orchestrator.tools import SessionTools
from darwin.referee.judge import Phase


def test_group_keeps_single_bare_items_and_order() -> None:
    bare = {2, 3, 5, 7, 8, 9}
    assert group(range(1, 10), lambda n: n in bare) == [[1], [2, 3], [4], [5], [6], [7, 8, 9]]
    assert group([], lambda n: True) == []


async def lab(ledger: Ledger) -> None:
    """Ids 1-12: 1 rejected, 4 a reflection, 8 has a lesson, 10 started a job; the other
    unsubmitted iterations are bare: 2-3, 5-7, 9 alone, 11-12."""
    await ledger.seed("0" * 40)
    for n in range(1, 13):
        kind = "reflection" if n == 4 else "iteration"
        exp_id = await ledger.start_experiment(
            kind=kind, phase=Phase.EVOLUTION, base_commit="0" * 40,
            base_generation_id=0, trigger="continue",
        )  # fmt: skip
        assert exp_id == n
        status = {1: "rejected", 4: "reflected"}.get(n, "unsubmitted")
        await ledger.finish_experiment(n, status)
    await ledger.set_lesson(8, "Probes lie")
    await ledger.start_job(10, "farm", "games", 4.0, 1.0)


def entries(page: dict[str, Any]) -> list[Any]:
    return [(e["first_id"], e["last_id"]) if e["type"] == "run" else e["id"] for e in page["items"]]


@pytest.mark.parametrize("batch", [100, 2])  # 2: runs and pages cross the reads
async def test_pages_count_a_run_as_one_entry(
    ledger: Ledger, monkeypatch: pytest.MonkeyPatch, batch: int
) -> None:
    monkeypatch.setattr(history, "ENTRY_BATCH", batch)
    await lab(ledger)
    first = await history.experiments_page(ledger, 2, None)
    assert entries(first) == [(11, 12), 10]
    assert (first["next_before_id"], first["position"]) == (10, 0)
    second = await history.experiments_page(ledger, 3, 10)
    assert entries(second) == [9, 8, (5, 7)]
    assert (second["next_before_id"], second["position"]) == (5, 3)
    last = await history.experiments_page(ledger, 3, 5)
    assert entries(last) == [4, (2, 3), 1]
    assert (last["next_before_id"], last["position"]) == (None, 8)
    assert first["counts"]["total"] == 12


async def test_a_run_carries_its_span_cost_and_sessions(ledger: Ledger) -> None:
    await lab(ledger)
    page = await history.experiments_page(ledger, 1, 8)
    (run,) = page["items"]
    assert (run["count"], run["cost_usd"], run["jobs_read"]) == (3, 0.0, [])
    assert [s["id"] for s in run["sessions"]] == [7, 6, 5]
    assert run["created_at"] == run["sessions"][-1]["created_at"]
    assert run["finished_at"] == run["sessions"][0]["finished_at"]


async def test_a_filter_joins_the_runs_it_brings_together(ledger: Ledger) -> None:
    """Without the reflection between them, 5-7 and 2-3 are one run of unsubmitted."""
    await lab(ledger)
    page = await history.experiments_page(ledger, 10, None, ["unsubmitted"])
    assert entries(page) == [(11, 12), 10, 9, 8, (2, 7)]


async def test_the_agent_reads_a_run_as_one_experiment(tmp_path: Path, ledger: Ledger) -> None:
    await lab(ledger)
    tools = SessionTools(Settings(data_dir=tmp_path), ledger, cast(Jobs, None),
                         cast(Sandbox, None), 13, "0" * 40, None)  # fmt: skip
    lines = (await tools.call("experiments", {"limit": 4})).splitlines()
    assert lines[0].startswith("#11 to #12 [evolution] unsubmitted: 2 sessions in a row")
    assert lines[1].startswith("#10 [evolution] unsubmitted")
    assert lines[2].startswith("#9 [evolution] unsubmitted")
    assert lines[3].startswith("#8 [evolution] unsubmitted")
