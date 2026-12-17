"""The orchestrator: agent sessions and the referee, paced by events and the budget.

- One agent session at a time. A new one starts when the budget quota allows it and the
  referee is not already holding a queued candidate (one judging, at most one waiting).
- The referee judges candidates one by one. A candidate whose base was overtaken by a new
  champion is replayed on top of it first; if that conflicts it is stale.
- Every few iterations, the session is a reflection instead.
- A session the agent ends with `wait` holds the next one until an event: a job's end, a
  verdict, the host's drain or reflection, or the hours it asked for.
- When enabled, the Lichess bot plays the champion of the time alongside all of this.
- With the agent paused (`agent_enabled` off) only the bot, the commentary and the backups
  run, and the referee judges only what was already queued (DECISIONS #36).
- A commentary worker writes texts for the public site from finished games, verdicts and
  submissions, in its own task and budget: it never holds any of the above up.
"""

import asyncio
import contextlib
import logging
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import uvicorn

from darwin.commentary.worker import CommentaryWorker
from darwin.config import Settings
from darwin.ledger import backup, strength
from darwin.ledger.commentary import LICHESS_GAME
from darwin.ledger.elo_fit import FitError
from darwin.ledger.store import Ledger
from darwin.lichess.bot import LichessBot
from darwin.lichess.client import LichessClient
from darwin.orchestrator import budget, prompts, sandbox
from darwin.orchestrator import memory as agent_memory
from darwin.orchestrator.drain import CHECK_EVERY_S, Drain
from darwin.orchestrator.jobs import Jobs
from darwin.orchestrator.session import SessionRunner
from darwin.orchestrator.tools import ToolRouter
from darwin.referee import docker, engines
from darwin.referee.build import build_gate
from darwin.referee.checkpoint import MatchCheckpoint
from darwin.referee.errors import RefereeError
from darwin.referee.judge import Phase, judge
from darwin.referee.models import Binary, EngineSpec
from darwin.referee.rating import LADDER, rate

log = logging.getLogger(__name__)

STARTED = {"games": 0, "wins": 0, "draws": 0, "losses": 0, "llr": 0.0, "bounds": None}

SEED_MEMORY = Path(__file__).resolve().parents[4] / "seed"
RETRY_AFTER_FAILURE_S = 120.0
MAX_WAITING = 1
REFLECT_FILE = "reflect"
WAIT_OVER = "wait_over"  # the trigger of a session woken by the end of its wait, not an event
RATING_PAIRS = 20
RATING_TC = "8+0.08"


class Orchestrator:
    def __init__(self, settings: Settings, ledger: Ledger) -> None:
        self.settings = settings
        self.ledger = ledger
        self.commentary = CommentaryWorker.from_settings(settings, ledger)
        self.router = ToolRouter(notify=self.commentary.enqueue)
        self.jobs = Jobs(settings, ledger, self._job_done)
        self.sessions = SessionRunner(settings, ledger, self.router, self.jobs)
        self.queue: asyncio.Queue[int] = asyncio.Queue()
        self.judging = 0
        self.wake = asyncio.Event()
        self.drain = Drain(settings)
        self.draining = asyncio.Event()
        self.triggers: list[str] = ["start"]

    # Setup

    async def prepare(self) -> None:
        self.drain.reset()
        leftovers = await docker.remove_instance_containers(self.settings)
        if leftovers:
            log.info("removed %d containers left by a previous run", leftovers)
        gen0 = await sandbox.init_mirror(self.settings)
        await self.ledger.seed(gen0)
        memory = self.settings.data_dir / "agent" / "memory"
        memory.mkdir(parents=True, exist_ok=True)
        for name in ("NOTES.md", "STRATEGY.md"):
            if not (memory / name).exists():
                (memory / name).write_text((SEED_MEMORY / name).read_text())
        await agent_memory.keep(self.settings, "startup")
        await self.jobs.recover(adopt=self.settings.agent_enabled)
        for row in await self.ledger.unfinished_experiments():
            if row.status == "judging" and row.candidate_commit:
                self.queue.put_nowait(row.id)  # judged again after a restart
            else:
                await self.ledger.finish_experiment(row.id, "error", error="orchestrator restarted")

    def tools_server(self) -> uvicorn.Server:
        config = uvicorn.Config(
            self.router.app(), host="127.0.0.1", port=self.settings.tools_port, log_level="warning"
        )
        return uvicorn.Server(config)

    def lichess_client(self) -> LichessClient | None:
        s = self.settings
        if not s.lichess_enabled:
            return None
        token = s.lichess_token.get_secret_value()
        if not token:
            log.warning("lichess: enabled but DARWIN_LICHESS_TOKEN is not set, bot off")
            return None
        return LichessClient(s.lichess_url, token)

    async def champion_engine(self) -> tuple[int, EngineSpec] | None:
        """The engine the Lichess bot plays: the champion, built (cached by commit) on demand.
        None while gen-0, the empty seed, is the champion."""
        champion = (await self.ledger.state()).champion
        if champion.id < 1:
            return None
        gate, binary = await build_gate(self.settings, champion.commit_sha)
        if binary is None:
            log.error("lichess: gen-%d does not build: %s", champion.id, gate.detail)
            return None
        return champion.id, engines.candidate(self.settings, binary, name=f"gen-{champion.id}")

    # Events

    async def _job_done(self, job_id: int) -> None:
        self._trigger(f"job_done:{job_id}")

    def _trigger(self, name: str) -> None:
        self.triggers.append(name)
        self.wake.set()

    # Running

    async def run_lichess_only(self, games: int) -> None:
        """Only the Lichess bot, for `games` games: no agent session, nothing spent."""
        await self.prepare()
        client = self.lichess_client()
        if client is None:
            raise SystemExit("Lichess is off: set DARWIN_LICHESS_ENABLED and DARWIN_LICHESS_TOKEN")
        bot = LichessBot(self.settings, self.ledger, client, self.champion_engine, max_games=games)
        try:
            await bot.run()
        finally:
            await client.close()

    async def run(self, *, max_sessions: int | None = None) -> None:
        await self.prepare()
        tools = self.tools_server()
        serving = asyncio.create_task(tools.serve())
        judging = asyncio.create_task(self.judge_loop())
        catching_up = asyncio.create_task(self._catch_up_rating())
        commenting = asyncio.create_task(self.commentary.run())
        translating_memory = asyncio.create_task(self.commentary.run_memory())
        backing_up = asyncio.create_task(backup.run(self.settings))
        lichess = self.lichess_client()
        playing = None
        bot = None
        if lichess is not None:
            bot = LichessBot(
                self.settings,
                self.ledger,
                lichess,
                self.champion_engine,
                on_game_finished=lambda game_id: self.commentary.enqueue(LICHESS_GAME, game_id),
            )
            playing = asyncio.create_task(bot.run())
        watching = asyncio.create_task(self._watch_drain(bot))
        try:
            if self.settings.agent_enabled:
                await self.agent_loop(max_sessions)
            else:
                log.info("the agent is paused: no sessions, the bot plays the champion")
                await self.draining.wait()
            if max_sessions is not None:  # test runs: wait for the last verdict
                await self.queue.join()
            if self.draining.is_set():
                await self.settle(bot)
                await asyncio.Event().wait()  # drained: wait to be stopped
        finally:
            tasks = (judging, playing, catching_up, commenting, translating_memory, backing_up,
                     watching)  # fmt: skip
            for task in tasks:
                if task is not None:
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await task
            await self.commentary.close()
            if lichess is not None:
                await lichess.close()
            tools.should_exit = True  # orderly stop: cancelling it logs a bogus traceback
            # Engines, arena and sandbox of this run: within the stop's grace period.
            try:
                await docker.remove_instance_containers(self.settings)
            except Exception:
                log.exception("cannot remove this run's containers; the next start will")
            await serving

    # Draining

    async def _watch_drain(self, bot: LichessBot | None) -> None:
        while not self.drain.requested():  # noqa: ASYNC110 - a file from the host, no event
            await asyncio.sleep(CHECK_EVERY_S)
        log.info("drain requested: no new sessions or Lichess games")
        self.draining.set()
        self.wake.set()  # out of _wait_for_room
        if bot is not None:
            bot.drain()

    async def settle(self, bot: LichessBot | None) -> None:
        """Once the agent loop has stopped: waits for the Lichess game in progress, if any,
        then tells the host it can restart."""
        while bot is not None and bot.busy():  # noqa: ASYNC110 - busy() is a state, not an event
            await asyncio.sleep(CHECK_EVERY_S)
        self.drain.mark_done()
        log.info("drained: safe to restart")

    # Agent side

    async def agent_loop(self, max_sessions: int | None) -> None:
        sessions = 0
        while max_sessions is None or sessions < max_sessions:
            await self._wait_for_room()
            await self._wait_for_budget()
            if self.draining.is_set():
                return  # a session in progress has ended: none starts
            asked = self._reflection_asked()
            # An asked reflection leaves the waiting event, if any, to wake the next session.
            waiting = self.triggers.pop(0) if self.triggers and not asked else "continue"
            trigger = prompts.ASKED if asked else waiting
            reflect = asked or (
                await self.ledger.iterations_since_reflection() >= self.settings.reflection_every
            )
            outcome = await self.sessions.run(
                kind="reflection" if reflect else "iteration",
                trigger=trigger,
                state=await self.ledger.state(),
            )
            sessions += 1
            more = max_sessions is None or sessions < max_sessions
            if outcome.submitted is not None:
                self.queue.put_nowait(outcome.experiment_id)
                self.commentary.after_submit(outcome.experiment_id)  # never raises
            elif outcome.wait_hours is not None and more:
                await self._wait_for_event(outcome.wait_hours)
            elif outcome.status in {"error", "budget_stop", "unsubmitted"} and more:
                await asyncio.sleep(RETRY_AFTER_FAILURE_S)

    async def _wait_for_event(self, hours: float) -> None:
        """After a session ended with `wait`: returns at the first event (a job's end or a
        verdict, queued in `triggers`, even one that came during that session), a drain, an
        asked reflection, or when `hours` pass, which wakes the next session as WAIT_OVER."""
        log.info("the agent waits for an event, at most %g hours", hours)
        deadline = time.monotonic() + hours * 3600
        while not (
            self.triggers
            or self.draining.is_set()
            or (self.drain.dir / REFLECT_FILE).exists()  # left for _reflection_asked
        ):
            left = deadline - time.monotonic()
            if left <= 0:
                self.triggers.append(WAIT_OVER)
                return
            self.wake.clear()
            # The reflection is a file from the host, with no event: looked at every few seconds.
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.wake.wait(), min(left, CHECK_EVERY_S))

    def _reflection_asked(self) -> bool:
        """A reflection out of turn, asked by the host with `make reflect` (a file in the
        control folder, like the drain): after a change to how the agent works, its strategy
        is rewritten at once instead of up to ten iterations later. Consumed here."""
        asked = self.drain.dir / REFLECT_FILE
        if not asked.exists():
            return False
        asked.unlink(missing_ok=True)
        log.info("reflection asked by the host")
        return True

    async def _wait_for_room(self) -> None:
        """Working while the referee judges pays off only in evolution, where most candidates
        are rejected. Before that a verdict usually moves the base, and work started on the
        old one ends up stale: wait for it."""
        while True:
            pending = self.queue.qsize() + self.judging
            phase = (await self.ledger.state()).phase
            limit = MAX_WAITING if phase is Phase.EVOLUTION else 0
            if pending <= limit or self.draining.is_set():
                return
            self.wake.clear()
            await self.wake.wait()

    async def _wait_for_budget(self) -> None:
        s = self.settings
        while True:
            now = datetime.now(UTC)
            spent = await self.ledger.spend_since(budget.day_start(now))
            delay = budget.wait_before_session(now, spent, s.daily_budget_usd, s.session_max_usd)
            if delay.total_seconds() <= 0 or self.draining.is_set():
                return
            log.info("budget: %.3f $ spent today, next session in %s", spent, delay)
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.draining.wait(), min(delay.total_seconds(), 600))

    # Referee side

    async def judge_loop(self) -> None:
        while True:
            experiment_id = await self.queue.get()
            self.judging += 1
            try:
                await self.judge_one(experiment_id)
            except Exception as exc:
                log.exception("judging %s failed", experiment_id)
                await self.ledger.finish_experiment(experiment_id, "error", error=str(exc)[-4000:])
            finally:
                self.judging -= 1
                self.queue.task_done()
                self._trigger(f"verdict:{experiment_id}")

    async def judge_one(self, experiment_id: int) -> None:
        s = self.settings
        row = await self.ledger.experiment(experiment_id)
        state = await self.ledger.state()
        assert row.candidate_commit is not None
        commit = row.candidate_commit
        if row.base_commit != state.base_commit:
            rebased = await sandbox.rebase(
                s, commit, row.base_commit, state.base_commit, f"exp-{experiment_id}-rebased"
            )
            if rebased is None:
                await self.ledger.finish_experiment(
                    experiment_id, "stale", error="conflicts with the new base"
                )
                return
            await self.ledger.rebased(experiment_id, rebased)
            commit = rebased
        champion = None
        if state.phase is Phase.EVOLUTION:
            gate, champion = await build_gate(s, state.champion.commit_sha)
            if champion is None:
                raise RefereeError(f"the champion does not build: {gate.detail}")
        await self.ledger.add_event(
            experiment_id, "status", {"state": "judging", "phase": state.phase.value}
        )
        # An empty progress marks the experiment the referee is on; queued ones have none.
        await self.ledger.set_progress(experiment_id, STARTED)

        async def on_batch(progress: dict[str, Any]) -> None:
            await self.ledger.set_progress(experiment_id, progress)

        # A restart resumes the match from its last batch instead of replaying hours of games.
        opponent = state.champion.commit_sha if champion is not None else "random"
        checkpoint = MatchCheckpoint.for_match(s.data_dir, experiment_id, commit, opponent)
        try:
            verdict = await judge(
                s, commit, state.phase, champion=champion, seed=experiment_id,
                on_batch=on_batch, checkpoint=checkpoint,
            )  # fmt: skip
            promoted = await self.ledger.record_verdict(experiment_id, verdict)
        except Exception:
            checkpoint.clear()  # the experiment ends in error: it is never judged again
            raise
        checkpoint.clear()
        await self.commentary.after_verdict(experiment_id)  # never raises
        if promoted is not None:
            done = await sandbox.helper(
                s, sandbox.update_ref_script(f"gen-{promoted.id}", promoted.commit_sha)
            )
            if done.code != 0:
                raise RefereeError(f"cannot tag gen-{promoted.id}: {done.output}")
            log.info("gen-%d: %s", promoted.id, promoted.commit_sha[:12])
            if verdict.binary is not None:
                await self.rate(promoted.id, verdict.binary, experiment_id)

    async def rate(self, generation_id: int, binary: Binary, seed: int) -> None:
        """Absolute Elo of a new champion against Stockfish. Informative only: a failure here
        is logged and never undoes the promotion."""
        spec = engines.candidate(self.settings, binary, name=f"gen-{generation_id}")
        try:
            expected = await strength.expected_elo(self.ledger, generation_id)
        except FitError:
            log.exception("gen-%d: no expected Elo, the ladder starts at the bottom", generation_id)
            expected = None
        try:
            rating = await rate(
                self.settings, spec, pairs=RATING_PAIRS, tc=RATING_TC, seed=seed, expected=expected
            )
        except RefereeError:
            log.exception("rating gen-%d failed", generation_id)
            return
        if rating.elo is not None:
            await self.ledger.add_rating(
                generation_id, "anchors", rating.elo, rating.error, rating.detail()
            )
        else:
            # Recorded too, as the bottom of the ladder: it marks the champion as measured,
            # and the dashboard only plots "anchors", so no fake Elo appears.
            log.info("gen-%d is below the anchor ladder", generation_id)
            await self.ledger.add_rating(
                generation_id, "anchors_below", float(LADDER[0]), None, rating.detail()
            )

    async def _catch_up_rating(self) -> None:
        try:
            await self.rate_champion_if_missing()
        except Exception:
            log.exception("rating catch-up failed")

    async def rate_champion_if_missing(self) -> None:
        """A restart can interrupt the rating of a new champion: catch up at startup."""
        state = await self.ledger.state()
        if state.champion.id < 1 or await self.ledger.has_rating(state.champion.id):
            return
        gate, binary = await build_gate(self.settings, state.champion.commit_sha)
        if binary is None:
            log.error("rating: gen-%d does not build: %s", state.champion.id, gate.detail)
            return
        await self.rate(state.champion.id, binary, seed=state.champion.id)
