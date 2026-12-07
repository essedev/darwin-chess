"""Consecutive sessions that ended without a submission and left nothing on record, read as
one: the site's Evolution list and what the agent reads of its past show a run of them as a
single entry. The ledger keeps every row (it is append-only); only the reading changes
(DECISIONS #34).

A session is bare when it is an iteration that ended unsubmitted with no lesson and no job
started: its line would say nothing but its number. A wait for a job read every few minutes
(#313 to #379 on 7 December) is the case this is for.
"""

from collections.abc import Callable, Container, Iterable

from darwin.ledger import models as m

MIN_RUN = 2  # a single bare session stays a row of its own


def is_bare(row: m.Experiment, job_starters: Container[int]) -> bool:
    """Whether the session left nothing to show but its number; `job_starters` are the ids
    of the experiments that started a job."""
    return (
        row.kind == "iteration"
        and row.status == "unsubmitted"
        and not row.lesson
        and row.id not in job_starters
    )


def group[T](items: Iterable[T], bare: Callable[[T], bool]) -> list[list[T]]:
    """`items` in their order, adjacent bare ones together: every group is either one item or
    a run of at least MIN_RUN bare ones."""
    groups: list[list[T]] = []
    run: list[T] = []

    def close() -> None:
        if len(run) >= MIN_RUN:
            groups.append(list(run))
        else:
            groups.extend([item] for item in run)
        run.clear()

    for item in items:
        if bare(item):
            run.append(item)
            continue
        close()
        groups.append([item])
    close()
    return groups


def describe_run(run: list[m.Experiment]) -> str:
    """A run of bare sessions, newest first, in one line for the agent."""
    return (
        f"#{run[-1].id} to #{run[0].id} [{run[0].phase}] unsubmitted: {len(run)} sessions in a "
        "row ended without a submission, a lesson or a job"
    )
