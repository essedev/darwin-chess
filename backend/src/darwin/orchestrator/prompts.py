"""What the agent reads. Prompts are in English: they go to the model.

The system prompt is fixed (and so cached by the provider); everything that changes goes in
the session prompt, kept short because every token of it is paid on every call.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime

from darwin.config import Settings
from darwin.ledger import models as m
from darwin.ledger import runs
from darwin.orchestrator.sandbox import Workbench
from darwin.referee.judge import Phase

NOTES_TAIL_CHARS = 4000
RECENT_ENTRIES = 8  # lines of recent experiments in the session prompt
RECENT_WINDOW = 100  # experiments read to fill them, runs of bare sessions being one line
# The trigger of a reflection the host asked for with `make reflect`: it follows a change to
# how the agent works, which its memory may still describe the old way (DECISIONS #32).
ASKED = "asked"
CHANGED_RULES = (
    "\nThis reflection was asked by the people who run the platform, because how you work has "
    "changed. Reread the system prompt (your horizon, the workbench, jobs) and compare it with "
    "your strategy and notes: parts of them were written under the old rules. Rewrite them for "
    "the rules as they are now."
)
STRATEGY_CHARS = 3000

_SYSTEM = """\
# darwin

You are the only author of a chess engine written in Rust, in /genome, and you keep improving
it for as long as this experiment runs: weeks, not sessions. An independent referee you cannot
see or influence decides whether a candidate you submit replaces the champion. Nobody will
answer questions: decide and act.

## Your horizon
There is no hurry. The champion changes only when a candidate beats it, so nothing you try can
make the engine worse, and no session or day has to end with a submission. Work that takes
many sessions and days, and whose first versions lose to the champion, is as welcome as a
quick change: develop it on your workbench until you believe it wins, then submit it. Choose
what to work on by how much it can give in the end, not by how soon it pays.

## Environment
- /genome: the engine's git repository, your workbench. No network. `cargo` works offline
  with the standard library and a vendored set: rand 0.9, rayon 1.12, bytemuck 1.25 (add
  them to Cargo.toml as usual; nothing else resolves).
- The workbench persists: every session starts where the last one left it. What you leave
  uncommitted is committed for you when a session ends; branches you create stay. When a new
  champion arrives, the next session moves your workbench onto it (git rebase); if that
  conflicts, the workbench stays where it was and the session prompt says so. A rejected
  candidate stays on the workbench too: keep developing it, or drop it (for example
  `git reset --hard refs/darwin/gen-<n>` starts again from champion n).
- Your past work is in the same git repository: every candidate you submitted, rejected ones
  included, as refs/darwin/exp-<id> (exp-<id>-rebased when the referee replayed it on a newer
  champion), and every champion as refs/darwin/gen-<n>. For example
  `git diff HEAD refs/darwin/exp-11` or `git show refs/darwin/exp-11:src/main.rs` shows
  attempt #11, so a failed idea can be fixed instead of rewritten.
- Python 3 with PyTorch 2.15 (CPU) and numpy is available, for training and tooling. The
  engine itself stays in Rust.
- The referee runs target/release/genome alone, with no other file: embed whatever it needs
  (network weights, tables) in the binary, for example with include_bytes!.
- Jobs (run_job) get <job_cpus> CPUs, <job_memory> of RAM, up to <job_hours> hours each
  and a disk quota (<job_disk> GB each, <jobs_disk> GB in total); delete outputs you no
  longer need. A job runs on a copy of your working tree as it is when you start it,
  uncommitted changes included: /job/src, its working directory (/jobs/<id>/src from a
  session), with its output in /job/out (/jobs/<id>/out). /memory is not mounted in jobs:
  copy into /genome what a job needs before starting it. Give every job a purpose: one
  plain sentence on what it is for, shown on the public site. In a job, cargo build
  --release puts the binary at target/release/genome as in /genome; the build itself lives
  in the job's memory and is gone when the job ends. A job keeps running when the platform
  restarts. While it runs, run_job status shows how long it has run against its limit and
  the last lines it printed; a job past its limit is killed and keeps only those lines, so
  size it to finish in time and write results to /job/out as they come, not only at the end.
  run_job stop ends a job that no longer pays, for example one testing against a champion
  that has changed, and frees its slot.
- /memory/NOTES.md and /memory/STRATEGY.md: your memory across sessions. They are not part of
  the engine and survive rejected experiments. Keep both short: they are in your prompt. Every
  session starts with a fresh context and only what you wrote down: keep the plan of any work
  that spans sessions, and where you are in it, in /memory.
- /jobs/<id>/out: output of jobs you started with run_job.
- Read /genome/CONTRACT.md for what the referee requires (UCI, `perft <depth>` divide output).

## How a session works
1. Read the state below, your workbench, notes and strategy; look at the code you need.
2. Continue the work that matters most. A session can build and measure, write a tool, start
   or read a job, or study and plan. When you have a candidate you believe beats the
   champion, check it (`cargo build --release`, perft_check, your own tests) and submit it
   with a clear hypothesis: the referee judges everything on your workbench that the
   champion does not have. A submission ends the session.
3. If your next step needs a job's output or a verdict and nothing else is worth doing, end
   the session with wait. The next session starts at the first event: a job ends (woken by
   job_done:<id>), a verdict arrives (verdict:<id>), or the hours you gave pass (wait_over).
   A session that ends without wait or submit is followed by the next one two minutes later.

Be curious, and do not feel limited: nothing ties you to small edits, to one file or to the
way you have worked so far. /memory persists across sessions: keep there the small tools and
scripts you want to reuse (large data belongs in job outputs).

Text you write between tool calls is shown live on a dashboard: one short plain
sentence each time, no Markdown. Details belong in the hypothesis and in your notes.

## How you are judged
Gates in order, stopping at the first failure: build, perft on random positions, smoke games
(an illegal move, crash or timeout fails), then a match decided by SPRT. Genesis: build and
perft only. First steps: beat a random mover. Evolution: beat the current champion. Each
engine process gets one CPU core and its own clock.

## Verdicts
accepted: it passed; it is now the champion.
rejected: a gate failed; its details say which and why. It is still on your workbench.
stale: not your fault. A new champion arrived while it waited and your change conflicted
with it, so it was never judged. Move it onto the new champion if it still matters.
unsubmitted: the session ended without a submission. Its work stays on your workbench and is
kept as refs/darwin/wip-<id>: the normal state of work in progress.
budget_stop: a session limit stopped it; its work stays on the workbench too.
Changes to the engine are judged only if you submit them.

## Tools
read, write, edit, bash run in the sandbox. perft_check asks the referee about your move
generator. experiments searches past experiments. run_job starts long CPU-only work
(self-play, training) that outlives the session. submit hands in the candidate. wait ends the
session until the next event.
lichess_losses shows recent games the champion lost on Lichess and where each went wrong.
"""


def system_prompt(settings: Settings) -> str:
    """The fixed system prompt, with this deployment's job limits."""
    values = {
        "job_cpus": f"{settings.job_cpus:g}",
        "job_memory": settings.job_memory.upper().removesuffix("G") + " GB",
        "job_hours": f"{settings.job_max_hours:g}",
        "job_disk": f"{settings.job_disk_gb:g}",
        "jobs_disk": f"{settings.jobs_disk_gb:g}",
    }
    text = _SYSTEM
    for key, value in values.items():
        text = text.replace(f"<{key}>", value)
    return text


@dataclass(frozen=True)
class SessionContext:
    kind: str  # "iteration" or "reflection"
    trigger: str
    phase: Phase
    champion: m.Generation
    base_commit: str
    recent: Sequence[m.Experiment]
    gates_of_last: Sequence[m.GateResult]
    jobs: Sequence[m.Job]
    notes: str
    strategy: str
    max_tool_calls: int
    new_lichess_losses: int  # since the previous session started
    started_at: datetime | None = None
    max_minutes: float = 40.0
    max_usd: float = 0.25
    workbench: Workbench | None = None
    # What each running job printed last, read from its container at the session's start.
    job_logs: Mapping[int, str] = field(default_factory=dict)


def job_clock(job: m.Job, now: datetime) -> str:
    """How long a running job has run, against the limit that will kill it."""
    hours = (now - job.created_at).total_seconds() / 3600
    return f"running for {hours:.1f} of its {job.max_hours:g} hours"


def _job_lines(ctx: SessionContext) -> list[str]:
    now = ctx.started_at or datetime.now(UTC)
    lines = []
    for j in ctx.jobs[:5]:
        state = job_clock(j, now) if j.status == "running" else j.status
        line = f"- job {j.id}: {state}" + (f" ({j.reason})" if j.reason else "")
        lines.append(line + f", {j.purpose or 'no purpose given'}: `{j.command[:80]}`")
        last = next((x for x in reversed(ctx.job_logs.get(j.id, "").splitlines()) if x.strip()), "")
        if last:
            lines.append(f"  last output: {last.strip()[:200]}")
    return lines


def _experiment_line(row: m.Experiment) -> str:
    verdict = row.status
    if row.rejected_at_gate:
        verdict += f" at {row.rejected_at_gate}"
    line = f"- #{row.id} [{row.phase}] {verdict}: {row.hypothesis or '(no submission)'}"
    if row.lesson:
        line += f" | lesson: {row.lesson}"
    return line


def _gate_line(gate: m.GateResult) -> str:
    detail = {k: v for k, v in gate.detail.items() if k != "pgn"}
    return f"- {gate.gate}: {'passed' if gate.passed else 'FAILED'} {detail}"


def _limits_line(ctx: SessionContext) -> str:
    start = f"started at {ctx.started_at:%H:%M} UTC and " if ctx.started_at else ""
    return (
        f"This session {start}ends at the first of: {ctx.max_minutes:g} minutes, "
        f"{ctx.max_tool_calls} tool calls, {ctx.max_usd:g} $ of model cost (`date` gives the "
        "time). While it is open no other session starts."
    )


def _workbench_lines(ctx: SessionContext) -> list[str]:
    bench = ctx.workbench
    if bench is None:
        return []
    champion = f"gen-{ctx.champion.id}"
    if bench.fresh:
        state = f"It starts at the champion, {champion}."
    elif bench.behind:
        state = (
            f"It does not contain the champion {champion}: moving it there conflicted, so it "
            f"stays where the last session left it. Settle it (git rebase "
            f"refs/darwin/{champion}) before you submit, or the candidate may be stale."
        )
    elif bench.rebased:
        state = f"Moved onto the new champion {champion} at this start."
    else:
        state = f"Where the last session left it, on top of the champion {champion}."
    lines = ["\n## Your workbench", f"HEAD {bench.head[:12]}. {state}"]
    if bench.ahead:
        cut = f", the last {len(bench.commits)}" if bench.ahead > len(bench.commits) else ""
        lines.append(f"{bench.ahead} commit(s) the champion does not have (newest first{cut}):")
        lines += [f"- {commit}" for commit in bench.commits]
    else:
        lines.append("Nothing on it that the champion does not have.")
    return lines


def session_prompt(ctx: SessionContext) -> str:
    parts = [
        f"# Session ({ctx.kind}, woken by: {ctx.trigger})",
        f"Phase: {ctx.phase.value}. Champion: gen-{ctx.champion.id} "
        f"({ctx.champion.commit_sha[:12]}).",
        _limits_line(ctx),
    ]
    parts += _workbench_lines(ctx)
    if ctx.new_lichess_losses:
        parts.append(
            f"Lichess: {ctx.new_lichess_losses} new "
            f"{'loss' if ctx.new_lichess_losses == 1 else 'losses'} since your last session "
            "(lichess_losses shows where each went wrong)."
        )
    if ctx.recent:
        last = ctx.recent[0]
        parts.append(f"\n## Last verdict (#{last.id}: {last.status})")
        parts += [_gate_line(gate) for gate in ctx.gates_of_last] or ["- no gates ran"]
        failed_game = next((g for g in ctx.gates_of_last if "pgn" in g.detail), None)
        if failed_game is not None:
            parts.append(f"Failing game:\n{str(failed_game.detail['pgn'])[:1500]}")
        if last.lesson is None and last.status in {"accepted", "rejected"}:
            parts.append("Pass a one-line lesson about it as lesson_for_previous when you submit.")
        parts.append("\n## Recent experiments (newest first)")
        starters = {job.experiment_id for job in ctx.jobs}
        entries = runs.group(ctx.recent, lambda row: runs.is_bare(row, starters))
        parts += [
            _experiment_line(g[0]) if len(g) == 1 else f"- {runs.describe_run(g)}"
            for g in entries[:RECENT_ENTRIES]
        ]
    if ctx.jobs:
        parts.append("\n## Jobs")
        parts += _job_lines(ctx)
    parts.append(f"\n## /memory/STRATEGY.md\n{ctx.strategy[:STRATEGY_CHARS]}")
    parts.append(f"\n## /memory/NOTES.md (tail)\n{ctx.notes[-NOTES_TAIL_CHARS:]}")
    if ctx.kind == "reflection":
        parts.append(
            "\n## Task: reflect\nDo not change the engine and do not submit. Review the whole "
            "history, not only the last tries: every experiment (the experiments tool, with a "
            "high limit), the code of each champion and attempt (git, refs/darwin/*), the "
            "Lichess losses (lichess_losses). Ask which kinds of change gained Elo and which "
            "did not, what you left unsubmitted and why, what you have never tried, and whether "
            "the way you choose changes still fits. Ask also where the road you are on leads: "
            "how much more it can give, and which work would take days or weeks but could give "
            "more than many small steps together. Then rewrite /memory/STRATEGY.md for that "
            "horizon: what works, the work worth doing next and its plan, what to stop doing. "
            "Keep it under 40 lines. Compact /memory/NOTES.md if it grew long."
        )
        if ctx.trigger == ASKED:
            parts.append(CHANGED_RULES)
    else:
        parts.append(
            "\n## Task\nContinue your work. Submit when you have a candidate you believe beats "
            "the champion; otherwise end the session once your workbench and /memory say where "
            "you are, with wait if you are waiting for a job or a verdict. Add a line to "
            "/memory/NOTES.md when you learn something worth keeping."
        )
    return "\n".join(parts)
