"""Read-only queries for the API and the dashboard."""

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select

from darwin.ledger import commentary, strength
from darwin.ledger import models as m
from darwin.ledger.lichess import performance
from darwin.ledger.store import Ledger


async def generations_with_story(ledger: Ledger) -> list[dict[str, Any]]:
    """Every champion with the hypothesis that won it, how many attempts it took and its joint
    Elo estimate (`darwin.ledger.strength`)."""
    joint = await strength.joint_elo(ledger)
    async with ledger.session() as s:
        gens = (await s.scalars(select(m.Generation).order_by(m.Generation.id))).all()
        rows: list[dict[str, Any]] = []
        previous_experiment = 0
        for gen in gens:
            hypothesis, title, tried = None, None, 0
            if gen.experiment_id is not None:
                title = (await commentary.of(s, commentary.TITLE, [gen.experiment_id])).get(
                    gen.experiment_id
                )
                winner = await s.get_one(m.Experiment, gen.experiment_id)
                hypothesis = winner.hypothesis
                tried = (
                    await s.scalar(
                        select(func.count(m.Experiment.id)).where(
                            m.Experiment.kind == "iteration",
                            m.Experiment.id > previous_experiment,
                            m.Experiment.id <= gen.experiment_id,
                        )
                    )
                    or 0
                )
                previous_experiment = gen.experiment_id
            rating = joint.get(gen.id)
            rows.append(
                {
                    "id": gen.id,
                    "commit": gen.commit_sha,
                    "elo_vs_parent": gen.elo_vs_parent,
                    "elo_absolute": rating.elo if rating else None,
                    "elo_absolute_error": rating.error if rating else None,
                    "hypothesis": hypothesis,
                    "title": commentary.view(title),
                    "tried": tried,
                    "created_at": gen.created_at.isoformat(),
                }
            )
        return rows


async def experiment_counts(ledger: Ledger) -> dict[str, int]:
    """Sessions by status, reflections included: they share the numbering (#25 is one), and
    Evolution counts them the same way."""
    async with ledger.session() as s:
        query = select(m.Experiment.status, func.count())
        result = await s.execute(query.group_by(m.Experiment.status))
        counts = {status: int(count) for status, count in result}
    return {"total": sum(counts.values()), **counts}


async def on_trial(ledger: Ledger) -> m.Experiment | None:
    """The experiment the referee is judging now: queued ones are "judging" too, but have no
    progress until the referee takes them."""
    async with ledger.session() as s:
        query = select(m.Experiment).where(
            m.Experiment.status == "judging", m.Experiment.progress.is_not(None)
        )
        return await s.scalar(query.order_by(m.Experiment.id.desc()).limit(1))


async def latest_experiments(ledger: Ledger, limit: int) -> Sequence[m.Experiment]:
    async with ledger.session() as s:
        query = select(m.Experiment).where(m.Experiment.kind == "iteration")
        return (await s.scalars(query.order_by(m.Experiment.id.desc()).limit(limit))).all()


async def experiment_view(ledger: Ledger, row: m.Experiment) -> dict[str, Any]:
    async with ledger.session() as s:
        gates = (
            await s.scalars(
                select(m.GateResult)
                .where(m.GateResult.experiment_id == row.id)
                .order_by(m.GateResult.id)
            )
        ).all()
        match = await s.scalar(
            select(m.Match).where(m.Match.experiment_id == row.id).order_by(m.Match.id.desc())
        )
        italian = await commentary.of(s, commentary.HYPOTHESIS, [row.id])
        title = await commentary.of(s, commentary.TITLE, [row.id])
    return {
        "id": row.id,
        "phase": row.phase,
        "status": row.status,
        "title": commentary.view(title.get(row.id)),
        "hypothesis": row.hypothesis,
        "hypothesis_it": commentary.italian(italian.get(row.id)),
        "rejected_at_gate": row.rejected_at_gate,
        "lesson": row.lesson,
        "diff_stat": row.diff_stat,
        "progress": row.progress,
        "created_at": row.created_at.isoformat(),
        "gates": [gate_view(g) for g in gates],
        "match": None if match is None else match_view(match),
    }


def gate_view(gate: m.GateResult) -> dict[str, Any]:
    """A gate without its bulky fields (games, build log)."""
    return {
        "gate": gate.gate,
        "passed": gate.passed,
        "detail": {k: v for k, v in gate.detail.items() if k not in {"pgn", "log"}},
    }


def match_view(match: m.Match) -> dict[str, Any]:
    return {
        "opponent": match.engine_b,
        "wins": match.wins,
        "draws": match.draws,
        "losses": match.losses,
        "pentanomial": match.pentanomial,
        "elo": match.elo_diff,
        "elo_error": match.elo_error,
        "llr": match.llr,
        "verdict": match.verdict,
        "time_control": match.time_control,
    }


async def spend(ledger: Ledger, since: datetime) -> dict[str, Any]:
    """The agent's model calls since `since`: cost, sessions and tokens. Input splits in three:
    read at full price, read from the prompt cache, written to it."""
    async with ledger.session() as s:
        total, fresh, cached, cache_write, written = (
            await s.execute(
                select(
                    func.coalesce(func.sum(m.LlmCall.cost_usd), 0.0),
                    func.coalesce(func.sum(m.LlmCall.input_tokens), 0),
                    func.coalesce(func.sum(m.LlmCall.cached_tokens), 0),
                    func.coalesce(func.sum(m.LlmCall.cache_write_tokens), 0),
                    func.coalesce(func.sum(m.LlmCall.output_tokens), 0),
                ).where(m.LlmCall.created_at >= since)
            )
        ).one()
        sessions = await s.scalar(
            select(func.count(m.Experiment.id)).where(m.Experiment.created_at >= since)
        )
    return {
        "usd": float(total or 0.0),
        "sessions": int(sessions or 0),
        "tokens": {
            "input": int(fresh),
            "cached": int(cached),
            "cache_write": int(cache_write),
            "output": int(written),
        },
    }


async def events_after(ledger: Ledger, after_id: int, limit: int = 200) -> list[dict[str, Any]]:
    async with ledger.session() as s:
        query = select(m.AgentEvent).where(m.AgentEvent.id > after_id)
        rows = (await s.scalars(query.order_by(m.AgentEvent.id).limit(limit))).all()
        italian = await commentary.of(
            s, commentary.THOUGHT, [e.id for e in rows if e.kind == "thought"]
        )
    return [event_view(e, italian.get(e.id)) for e in rows]


def event_view(event: m.AgentEvent, italian: m.Commentary | None) -> dict[str, Any]:
    return {
        "id": event.id,
        "experiment_id": event.experiment_id,
        "kind": event.kind,
        "payload": event.payload,
        # A thought's Italian arrives a few seconds after it: a later read carries it.
        "text_it": commentary.italian(italian),
        "at": event.created_at.isoformat(),
    }


async def last_event_id(ledger: Ledger) -> int:
    async with ledger.session() as s:
        return int(await s.scalar(select(func.coalesce(func.max(m.AgentEvent.id), 0))) or 0)


async def recent_events(ledger: Ledger, limit: int) -> list[dict[str, Any]]:
    start = max(0, await last_event_id(ledger) - limit)
    return await events_after(ledger, start, limit)


async def lichess_summary(
    ledger: Ledger, site: str, account: str, recent: int = 20
) -> dict[str, Any]:
    """The last finished Lichess games, with their commentary, and the performance of every
    generation that played.

    Performance counts every finished game, not only the recent ones.
    """
    async with ledger.session() as s:
        query = select(m.LichessGame).where(m.LichessGame.finished_at.is_not(None))
        rows = (await s.scalars(query.order_by(m.LichessGame.id.desc()))).all()
        texts = await commentary.of(s, commentary.LICHESS_GAME, [g.id for g in rows[:recent]])
    return {
        "profile_url": f"{site.rstrip('/')}/@/{account}/all" if account else None,
        "recent": [
            {
                "lichess_id": g.lichess_id,
                "url": f"{site.rstrip('/')}/{g.lichess_id}",
                "opponent": g.opponent,
                "opponent_rating": g.opponent_rating,
                "opponent_title": g.opponent_title,
                "color": g.color,
                "result": g.result,
                "status": g.status,
                "generation_id": g.generation_id,
                "time_control": g.time_control,
                "finished_at": g.finished_at.isoformat() if g.finished_at else None,
                "commentary": commentary.view(texts.get(g.id)),
            }
            for g in rows[:recent]
        ],
        "performance": performance(rows),
    }


async def jobs_view(ledger: Ledger) -> dict[str, Any]:
    """The long jobs running now: what the agent is doing in the background. How a job ended
    belongs to the session that started it (`job_view` in `sessions`)."""
    async with ledger.session() as s:
        running = (
            await s.scalars(
                select(m.Job).where(m.Job.status == "running").order_by(m.Job.id.desc())
            )
        ).all()
    return {
        "running": [
            {
                "id": j.id,
                "experiment_id": j.experiment_id,
                "purpose": j.purpose,
                "command": j.command,
                "created_at": j.created_at.isoformat(),
                "max_hours": j.max_hours,
            }
            for j in running
        ]
    }


def job_view(j: m.Job) -> dict[str, Any]:
    """One job as the session that started it shows it, with how it ended."""
    return {
        "id": j.id,
        "purpose": j.purpose,
        "command": j.command,
        "status": j.status,
        "exit_code": j.exit_code,
        "reason": j.reason,
        "max_hours": j.max_hours,
        "created_at": j.created_at.isoformat(),
        "finished_at": j.finished_at.isoformat() if j.finished_at else None,
    }


async def waiting(
    ledger: Ledger, latest: m.Experiment | None, now: datetime
) -> dict[str, Any] | None:
    """The wait the last session ended on, while it lasts: since its end, at most until
    `hours` later (a job's end or a verdict ends it sooner). None when the last session did
    not ask to wait, is still open, or its wait is over."""
    if latest is None or latest.finished_at is None:
        return None
    async with ledger.session() as s:
        events = (
            await s.scalars(
                select(m.AgentEvent)
                .where(m.AgentEvent.experiment_id == latest.id, m.AgentEvent.kind == "status")
                .order_by(m.AgentEvent.id.desc())
            )
        ).all()
    asked = next((e for e in events if e.payload.get("state") == "waiting"), None)
    if asked is None:
        return None
    until = latest.finished_at + timedelta(hours=float(asked.payload.get("hours") or 0))
    if until <= now:
        return None
    return {
        "session": latest.id,
        "since": latest.finished_at.isoformat(),
        "until": until.isoformat(),
    }
