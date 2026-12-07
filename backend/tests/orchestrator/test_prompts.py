from dataclasses import replace
from datetime import UTC, datetime, timedelta

from darwin.config import Settings
from darwin.ledger import models as m
from darwin.orchestrator import prompts
from darwin.orchestrator.prompts import SessionContext, session_prompt
from darwin.orchestrator.sandbox import Workbench
from darwin.referee.judge import Phase

NOW = datetime(2026, 11, 25, tzinfo=UTC)


def context(kind: str = "iteration", new_lichess_losses: int = 0) -> SessionContext:
    last = m.Experiment(
        id=7,
        phase="evolution",
        status="rejected",
        rejected_at_gate="smoke",
        hypothesis="Faster move ordering",
        base_commit="b" * 40,
        trigger="t",
    )
    gate = m.GateResult(
        gate="smoke",
        passed=False,
        detail={"problem": "illegal_move", "pgn": '[White "candidate"] 1. e4'},
        duration_ms=10,
        experiment_id=7,
    )
    return SessionContext(
        kind=kind,
        trigger="verdict:7",
        phase=Phase.EVOLUTION,
        champion=m.Generation(id=3, commit_sha="c" * 40),
        base_commit="c" * 40,
        recent=[last],
        gates_of_last=[gate],
        jobs=[],
        notes="n" * 10000,
        strategy="- keep it simple",
        max_tool_calls=80,
        new_lichess_losses=new_lichess_losses,
    )


def test_the_last_verdict_comes_with_its_failing_game_and_a_lesson_request() -> None:
    text = session_prompt(context())
    assert "gen-3" in text and "#7: rejected" in text
    assert "illegal_move" in text and "1. e4" in text
    assert "lesson_for_previous" in text
    assert "Continue your work" in text


def test_notes_are_cut_to_their_tail() -> None:
    assert session_prompt(context()).count("n") < 5000


def test_a_reflection_forbids_submitting() -> None:
    text = session_prompt(context("reflection"))
    assert "do not submit" in text and "STRATEGY.md" in text


def test_new_lichess_losses_are_announced_only_when_there_are_some() -> None:
    assert "Lichess" not in session_prompt(context())
    assert "1 new loss since" in session_prompt(context(new_lichess_losses=1))
    assert "3 new losses since your last session" in session_prompt(context(new_lichess_losses=3))


def test_the_session_prompt_states_every_limit_and_the_start_time() -> None:
    ctx = replace(context(), started_at=datetime(2026, 11, 25, 22, 51, tzinfo=UTC))
    text = session_prompt(ctx)
    assert "started at 22:51 UTC" in text
    assert "40 minutes, 80 tool calls, 0.25 $" in text


def test_a_failed_job_comes_with_its_purpose_and_why_it_failed() -> None:
    failed = m.Job(
        id=2, status="failed", purpose="Self-play games", command="python3 selfplay.py",
        log_tail="Traceback (most recent call last):\nFileNotFoundError: target/release/genome\n",
    )  # fmt: skip
    old = m.Job(id=1, status="done", purpose=None, command="python3 train.py", log_tail="ok\n")
    prompt = session_prompt(replace(context(), jobs=[failed, old]))
    assert (
        "- job 2: failed (FileNotFoundError: target/release/genome), Self-play games: "
        "`python3 selfplay.py`" in prompt
    )
    assert "- job 1: done, no purpose given: `python3 train.py`" in prompt


def test_the_system_prompt_states_this_deployment_job_limits() -> None:
    text = prompts.system_prompt(
        Settings(job_cpus=3, job_memory="6g", job_max_hours=36, job_disk_gb=5, jobs_disk_gb=20)
    )
    assert "3 CPUs, 6 GB of RAM, up to 36 hours each" in text
    assert "(5 GB each, 20 GB in total)" in text
    assert "<job_" not in text and "<jobs_" not in text


def bench(**changes: object) -> Workbench:
    base = Workbench(head="d" * 40, fresh=False, rebased=False, behind=False, ahead=0)
    return replace(base, **changes)  # type: ignore[arg-type]


def test_the_workbench_says_where_the_work_stands() -> None:
    ahead = bench(ahead=2, commits=["d1 wip-9: half a tool", "d0 exp-8: a candidate"])
    text = session_prompt(replace(context(), workbench=ahead))
    assert "## Your workbench" in text and "on top of the champion gen-3" in text
    assert "2 commit(s) the champion does not have (newest first):" in text
    assert "- d1 wip-9: half a tool\n- d0 exp-8: a candidate" in text
    fresh = session_prompt(replace(context(), workbench=bench(fresh=True)))
    assert "It starts at the champion, gen-3." in fresh
    assert "Nothing on it that the champion does not have." in fresh
    moved = session_prompt(replace(context(), workbench=bench(rebased=True)))
    assert "Moved onto the new champion gen-3" in moved


def test_a_workbench_left_behind_asks_the_agent_to_settle_it() -> None:
    many = bench(behind=True, ahead=40, commits=["d1 last"])
    text = session_prompt(replace(context(), workbench=many))
    assert "does not contain the champion gen-3" in text
    assert "git rebase refs/darwin/gen-3" in text
    assert "(newest first, the last 1):" in text


def test_no_session_is_asked_to_submit() -> None:
    text = session_prompt(context())
    assert "submit it" not in text.split("## Task")[-1]
    assert "no session or day has to end with a submission" in prompts.system_prompt(Settings())


def test_an_asked_reflection_says_the_rules_changed() -> None:
    asked = session_prompt(replace(context("reflection"), trigger=prompts.ASKED))
    assert "how you work has changed" in asked and "Reread the system prompt" in asked
    periodic = session_prompt(replace(context("reflection"), trigger="reflection"))
    assert "how you work has changed" not in periodic
    iteration = session_prompt(replace(context(), trigger=prompts.ASKED))
    assert "how you work has changed" not in iteration


def test_a_run_of_bare_sessions_is_one_line_and_a_job_breaks_it() -> None:
    def unsubmitted(id: int, lesson: str | None = None) -> m.Experiment:
        return m.Experiment(id=id, kind="iteration", phase="evolution", status="unsubmitted",
                            lesson=lesson, base_commit="c" * 40, trigger="continue")  # fmt: skip

    recent = [unsubmitted(n) for n in range(40, 20, -1)]
    recent += [unsubmitted(20, lesson="Probes lie"), unsubmitted(19), unsubmitted(18)]
    job = m.Job(id=5, experiment_id=19, status="running", command="farm", purpose="games",
                max_hours=20.0, created_at=NOW)  # fmt: skip
    text = session_prompt(replace(context(), recent=recent, jobs=[job]))
    lines = text.split("## Recent experiments (newest first)\n")[1].split("\n\n")[0].splitlines()
    assert lines == [
        "- #21 to #40 [evolution] unsubmitted: 20 sessions in a row ended without a "
        "submission, a lesson or a job",
        "- #20 [evolution] unsubmitted: (no submission) | lesson: Probes lie",
        "- #19 [evolution] unsubmitted: (no submission)",
        "- #18 [evolution] unsubmitted: (no submission)",
    ]


def test_a_running_job_shows_its_clock_and_last_output() -> None:
    running = m.Job(id=33, experiment_id=1, status="running", command="python3 farm.py",
                    purpose="A long match", max_hours=20.0, created_at=NOW)  # fmt: skip
    done = m.Job(id=32, experiment_id=1, status="done", command="train", purpose="Training",
                 max_hours=2.0, created_at=NOW, exit_code=0)  # fmt: skip
    ctx = replace(
        context(),
        started_at=NOW + timedelta(hours=4, minutes=24),
        jobs=[running, done],
        job_logs={33: "160 games score 0.531\n180 games score 0.528\n\n"},
    )
    text = session_prompt(ctx)
    assert "- job 33: running for 4.4 of its 20 hours, A long match" in text
    assert "  last output: 180 games score 0.528" in text
    assert "- job 32: done, Training" in text
