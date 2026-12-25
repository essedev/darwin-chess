"""Read-only API for the dashboard: overview, live game, Lichess, history, code and memory, and a
server-sent event stream.

The API never writes: it reads the ledger (SQLite in WAL, while core writes), the fastchess
event streams under the data dir, the file the Lichess bot keeps for its current game, the
trusted git mirror and the agent's memory files (`explore.py`).
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from darwin.api.code import BadRequest, GitError, Mirror, NotFound
from darwin.api.explore import router as explore_router
from darwin.api.hub import Full, Hub
from darwin.api.lichess_live import read_lichess_live
from darwin.api.live import Follower, MatchStreams, read_live_game
from darwin.config import get_settings
from darwin.ledger import lichess as lichess_records
from darwin.ledger import queries
from darwin.ledger.store import Ledger
from darwin.orchestrator.budget import allowance, day_start

STREAM_TICK_S = 1.0


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.ledger = Ledger(settings.ledger_url)
    app.state.mirror = Mirror(settings.mirror_dir)
    data_dir = settings.data_dir
    follower = Follower()
    matches = app.state.matches = MatchStreams(data_dir / "matches")
    app.state.hub = Hub(
        app.state.ledger,
        {
            # One follower for the stream: every viewer sees the same game, held to its end.
            "game": lambda: read_live_game(matches, follower),
            "lichess": lambda: read_lichess_live(data_dir),
        },
    )
    await app.state.hub.start()
    yield
    await app.state.hub.stop()
    await app.state.ledger.close()


# Same-origin everything (the bundle, its fonts and the API) but Umami's script and collect
# endpoint on `analytics.esse.dev` (`frontend/src/lib/analytics.ts`). Inline styles stay
# allowed because React and the board set `style` attributes.
SECURITY_HEADERS = [
    (b"content-security-policy", b"default-src 'self'; "
     b"script-src 'self' https://analytics.esse.dev; "
     b"style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; "
     b"connect-src 'self' https://analytics.esse.dev; "
     b"object-src 'none'; base-uri 'self'; form-action 'none'; "
     b"frame-ancestors 'none'"),
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
]  # fmt: skip


class SecurityHeaders:
    """Adds the headers above to every HTTP response. Plain ASGI, not BaseHTTPMiddleware,
    so the event stream is never buffered."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *SECURITY_HEADERS]
            await send(message)

        await self.app(scope, receive, with_headers)


# Public, read-only: no generated docs or schema to browse.
app = FastAPI(
    title="darwin-chess", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
)
app.include_router(explore_router)
app.add_middleware(SecurityHeaders)


def _error(status: int) -> Any:
    async def handler(_: Request, exc: Exception) -> JSONResponse:
        detail = "bad parameters" if isinstance(exc, RequestValidationError) else str(exc)
        return JSONResponse({"detail": detail}, status_code=status)

    return handler


# Bad parameters are 400, not FastAPI's 422; git failures are not the caller's fault.
app.add_exception_handler(RequestValidationError, _error(400))
app.add_exception_handler(BadRequest, _error(400))
app.add_exception_handler(NotFound, _error(404))
app.add_exception_handler(GitError, _error(503))


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/health/bot")
async def bot_health(request: Request) -> JSONResponse:
    """For a monitor: 503 when the Lichess bot is on and has started no game for hours, which
    neither its container nor `/api/health` would show."""
    settings = get_settings()
    if not settings.lichess_enabled:
        return JSONResponse({"status": "off"})
    last = await lichess_records.last_start(request.app.state.ledger)
    silent = last is None or datetime.now(UTC) - last > timedelta(hours=settings.lichess_silence_h)
    return JSONResponse(
        {"status": "silent" if silent else "ok", "last_game_at": last and last.isoformat()},
        status_code=503 if silent else 200,
    )


@app.get("/api/overview")
async def overview(request: Request) -> dict[str, Any]:
    ledger: Ledger = request.app.state.ledger
    settings = get_settings()
    now = datetime.now(UTC)
    try:
        state = await ledger.state()
    except LookupError:
        return {"ready": False}
    latest = await queries.latest_experiments(ledger, 1)
    current = [await queries.experiment_view(ledger, row) for row in latest]
    previous = await queries.latest_experiments(ledger, 2)
    spent = await queries.spend(ledger, day_start(now))
    trial = await queries.on_trial(ledger)
    running = bool(latest) and latest[0].status in {"running", "judging"}
    waiting = (
        await queries.waiting(ledger, latest[0] if latest else None, now)
        if settings.agent_enabled
        else None  # a paused agent waits for nothing (DECISIONS #36)
    )
    quota = allowance(now, settings.daily_budget_usd)
    paused = spent["usd"] + settings.session_max_usd > quota
    return {
        "ready": True,
        "phase": state.phase.value,
        "champion": {"id": state.champion.id, "commit": state.champion.commit_sha},
        "generations": await queries.generations_with_story(ledger),
        "experiments": await queries.experiment_counts(ledger),
        "current": current[0] if current else None,
        "on_trial": None if trial is None else await queries.experiment_view(ledger, trial),
        "previous": await queries.experiment_view(ledger, previous[1])
        if len(previous) > 1
        else None,
        "agent": "working"
        if running
        else "frozen"
        if not settings.agent_enabled
        else "waiting"
        if waiting
        else "paused"
        if paused
        else "idle",
        "waiting": waiting,
        "spend": {
            **spent,
            "budget": settings.daily_budget_usd,
            "quota_now": quota,
            "model": settings.llm_model,
            "effort": settings.llm_thinking,
        },
        "events": await queries.recent_events(ledger, 30),
        "jobs": await queries.jobs_view(ledger),
    }


@app.get("/api/live")
async def live(request: Request) -> dict[str, Any] | None:
    return await asyncio.to_thread(read_live_game, request.app.state.matches)


@app.get("/api/lichess")
async def lichess(request: Request) -> dict[str, Any]:
    ledger: Ledger = request.app.state.ledger
    settings = get_settings()
    live = await asyncio.to_thread(read_lichess_live, settings.data_dir)
    summary = await queries.lichess_summary(ledger, settings.lichess_url, settings.lichess_account)
    return {"live": live, **summary}


def _serve_dashboard() -> None:
    dist = get_settings().frontend_dist
    if dist is not None and dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")


@app.get("/api/stream")
async def stream(request: Request) -> StreamingResponse:
    hub: Hub = request.app.state.hub
    try:
        queue = hub.subscribe()
    except Full as exc:
        raise HTTPException(503, "too many live viewers, retry later") from exc

    async def events() -> AsyncIterator[str]:
        try:
            while not await request.is_disconnected():
                try:
                    yield await asyncio.wait_for(queue.get(), STREAM_TICK_S * 15)
                except TimeoutError:
                    yield ": keep-alive\n\n"  # proxies close idle streams
        finally:
            hub.unsubscribe(queue)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


_serve_dashboard()  # after the API routes, so /api/* wins
