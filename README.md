# darwin-chess

**English** · [Italiano](README.it.md) · [Live site](https://darwin.esse.dev)

An LLM agent writes a chess engine in Rust from an empty crate and keeps evolving it on its own. A change survives only if it wins real games against the previous version, judged by a referee the agent cannot see or touch.

Status: running 24/7 since 2026-11-25, with the games, the agent's reasoning and the spend shown live on the site.

![The live page: the champion's strength and the latest generations, the referee's match on the board, the verdict and the day's spend](docs/screenshots/live-en.png)

## Question

How far does a cheap, autonomous LLM agent get at building a chess engine when every change it makes has to win games to survive, and nothing it writes can bend the measurement?

## Short answer

Results as of 2026-12-03, after eight days:

- The champion is **gen-28**, at about **2,368 ± 38** absolute Elo against limited-strength Stockfish (95% margin, joint estimate). That estimate adds up the gains of the matches between champions; the Stockfish ladder alone has measured about 2,300 since gen-24 (gen-24 2,317 ± 66, gen-28 2,282 ± 71), and the bot holds about 2,000 on Lichess. The last self-play gains have not shown against anyone else.
- The climb from gen-8 (1,488 ± 82) to gen-15 (2,113 ± 40) took one night: seven generations, each a textbook search or evaluation technique (quiescence, transposition table, null-move pruning, late move reductions, history heuristic, tapered piece-square tables, repetition draws). Before gen-8 the agent had spent four generations on evaluation tweaks worth 17 to 42 Elo each. After gen-15 the steps shrank: thirteen generations in six days, worth 16 to 62 Elo each.
- Of 134 iterations, 29 were accepted (the seed move generator and gen-1 to gen-28), 35 rejected by the referee (33 in the match, 2 at smoke), 51 ended without a submission, 10 stale, 7 failed (6 errors, 1 stopped by a session limit) and 2 are under judgement. Until 3 December almost every unsubmitted one was the agent dropping its own change after a local match it plays with a tool it wrote, below a bar it set itself (see `docs/BACKLOG.md`).
- The agent is Claude Haiku 5.5 running in pi at effort `high`. The 145 sessions (134 iterations and 11 reflections) cost 1.76 $ in all, about 1.3 cents per iteration, while the referee played 114,240 match games. The bottleneck is the referee's CPU: 3 games in parallel keep about 3 of the 10 cores busy, about 420 games an hour, and a match between two engines of nearly equal strength lasts up to 3,000 games, about seven hours.
- Of 17 jobs, the first three played self-play games for a Texel-style fit of the evaluation weights (experiments 75 and 76), which lost locally; the other fourteen were local matches the agent used to screen its own changes. No job has trained the network the design calls for: the evaluation is still written by the agent by hand.
- On 3 December the setup changed (DECISIONS #32). The agent's strategy had become a list of about forty small ideas, all flat or negative, and the platform pushed it there: each session asked for one experiment to submit and started again from the champion. Now the agent works on a workbench that persists between sessions, no session has to end with a submission, and the prompt welcomes work of days whose first versions lose.

## Hardware and setup

- A MacBook Air M4 at home: 10 cores (4 performance, 6 efficiency), 16 GB, no fan, Docker Desktop. No GPU: Docker on a Mac cannot see it.
- The Docker VM sees all 10 cores (measured on 3 December), pending a one-hour load test: 2 for the agent's builds, 6 for games (3 in parallel), 4 for a job. Under sustained load the fanless Air slows down, and the mixed cores add noise, so a verdict needs more games.
- Agent: Claude Haiku 5.5 (Anthropic by default, OpenRouter as an option) inside [pi](https://www.npmjs.com/package/@earendil-works/pi-coding-agent), pinned and driven in RPC mode, with a daily budget of 2 $ spread over the hours.
- Backend: Python 3.13, FastAPI, SQLAlchemy 2.0 async, Alembic, python-chess (uv). Ledger: SQLite.
- Frontend: React 19, TypeScript strict, Vite, Tailwind v4, shadcn/ui, TanStack Query (pnpm). Bilingual dashboard, public at https://darwin.esse.dev through a Cloudflare Tunnel.
- Games played by fastchess; anchors are a random player and Stockfish 17.

## Method

- **Genome** (`genome/`): the engine in Rust, owned by the agent. It is a separate git repository: every accepted commit is a generation.
- **Sandbox**: the agent's commands run in a Docker container with the Rust toolchain, a few vendored crates and PyTorch CPU, with no network, no Stockfish and no referee code.
- **Referee**: trusted code outside the sandbox. A candidate goes through the gates in order of cost: clean build, perft on random positions (standard counts are known and could be hardcoded), smoke games, then the match. Against the champion the match is a pentanomial SPRT (elo0 0, elo1 10, alpha and beta 0.05) at 8+0.08, played in batches; the referee re-reads every PGN with python-chess and computes the SPRT itself. Every engine process runs in its own container (no network, 1 CPU, read-only binary).
- **Anchors**: every new champion plays a ladder of Stockfish 17 at `UCI_Elo` 1320, 1600, 2000, 2400 and 2800, starting from the rungs around its expected Elo. The absolute Elo with its 95% margin is one maximum-likelihood fit over all the evidence: every rung played by every champion and the match in which each champion beat the one before.
- **Orchestrator**: wakes the agent on events (a verdict, a finished job, a batch of Lichess losses). Every iteration starts from a fresh context, on a workbench that persists: the genome as the last session left it, moved onto each new champion. A session has 40 minutes, 80 tool calls and 0.25 $, and the agent is told so; no session has to end with a submission, and work of many days stays on the workbench until the agent believes it wins. When the next step needs a job or a verdict, the agent ends the session with `wait`, and the next one starts when it arrives. Every 10 iterations the agent rereads the whole history and rewrites its own strategy.
- **Lichess**: a bot plays the reigning champion around the clock. Lichess never judges candidates; Stockfish analyses every loss and the agent receives it as a lesson. Every game has its own page on the site, with Stockfish's analysis move by move.
- Division of roles, by design: the LLM builds and optimizes the machine, and chess knowledge in the evaluation is meant to come from a network trained on the engine's self-play, not from the LLM's memory.

![A session page: every action of the agent phrased in words, its summarized reasoning in between, the real command one click away](docs/screenshots/session-en.png)

Details in [Architecture](docs/ARCHITECTURE.md), [Decisions](docs/DECISIONS.md), [Ledger schema](docs/DATABASE_SCHEMA.md), [Cycles](docs/CYCLES.md) and [Roadmap](docs/ROADMAP.md).

## Results

Absolute Elo is the joint estimate the site shows (DECISIONS #29), as of 2026-12-03; the gain is the match that promoted the champion over its parent.

| Date | Champion | Absolute Elo | Change | Gain over parent |
|---|---|---|---|---|
| 2026-11-25 | gen-3 to gen-7 | between 1,117 and 1,213, ± 52-56 | small evaluation tweaks | +17 to +42 each |
| 2026-11-25 | gen-8 | 1,488 ± 82 | iterative deepening with MVV-LVA ordering | +416 ± 149 |
| 2026-11-25 | gen-9 | 1,691 ± 64 | quiescence search | +470 ± 1,047 (near-whitewash match) |
| 2026-11-26 | gen-10 | 1,772 ± 52 | transposition table | +94 ± 36 |
| 2026-11-26 | gen-11 | 1,826 ± 48 | null-move pruning | +61 ± 28 |
| 2026-11-26 | gen-12 | 1,841 ± 47 | late move reductions | +16 ± 11 |
| 2026-11-26 | gen-13 | 1,893 ± 48 | history heuristic for move ordering | +51 ± 24 |
| 2026-11-26 | gen-14 | 2,025 ± 46 | tapered piece-square tables | +119 ± 37 |
| 2026-11-26 | gen-15 | 2,113 ± 40 | repetitions scored as draws in the search | +84 ± 34 |
| 2026-11-26 | gen-16 | 2,149 ± 36 | larger bonus for advanced passed pawns | +32 ± 19 |
| 2026-11-26 | gen-17 | 2,178 ± 33 | more time per move | +32 ± 19 |
| 2026-11-27 | gen-18 | 2,196 ± 32 | more selective search of late moves | +17 ± 12 |
| 2026-11-27 | gen-19 | 2,218 ± 32 | a faster engine that plays the same moves | +24 ± 15 |
| 2026-11-28 | gen-20 | 2,230 ± 32 | prefers the fastest mate | +19 ± 13 |
| 2026-11-29 | gen-21 | 2,255 ± 32 | deeper search of the best moves | +37 ± 20 |
| 2026-11-29 | gen-22 | 2,272 ± 32 | a faster search | +30 ± 18 |
| 2026-11-29 | gen-23 | 2,283 ± 33 | bonus for the bishop pair | +20 ± 13 |
| 2026-11-29 | gen-24 | 2,313 ± 34 | deeper search of checking moves | +62 ± 28 |
| 2026-12-01 | gen-25 | 2,330 ± 35 | a larger transposition table, kept across moves | +27 ± 17 |
| 2026-12-01 | gen-26 | 2,342 ± 35 | a higher depth cap when the clock allows | +17 ± 12 |
| 2026-12-01 | gen-27 | 2,355 ± 36 | a faster search that plays the same moves | +16 ± 12 |
| 2026-12-02 | gen-28 | 2,368 ± 38 | a stronger null-move reduction at depth | +16 ± 12 |

The agent spent four generations on small evaluation tweaks. Two changes came just before the jump: reasoning effort raised to `high` (DECISIONS #25), and the periodic reflection counted from the ledger: its in-memory counter reset at every restart, so the agent had never reflected. The first real reflection (experiment 25) was followed by iterative deepening (experiment 26), which became gen-8; the next seven champions came overnight, one classic technique each.

From gen-8 to gen-15 the referee rejected no candidate it judged; the work lost was the work that went stale. 6 of those 17 iterations prepared their candidate while another was on trial, and their change no longer applied once that one became champion. After gen-15 the referee rejects again: of the next 20 iterations, 5 were accepted, 7 rejected, 5 ended without a submission, 1 went stale and 2 were still on trial on 2026-11-28.

After gen-24 the joint estimate kept rising by about 15 Elo a champion, the gains of their matches, while the ladder alone stayed around 2,300: gen-24 scored 0.50 against the 2400 rung, gen-28 0.39. With 40 games per rung each of those measures is about ± 80 Elo, so the ladder cannot tell a small gain from none; nothing outside self-play shows one either.

Each champion is also rated on its own against the Stockfish ladder; the site shows that number next to the joint estimate. gen-15 alone scores 1,919 ± 166, below gen-14 alone (2,108 ± 130), although it beat gen-14 by +84 ± 34: with 40 games per rung the single ratings are noisy, and the joint fit borrows the hundreds of games of the matches between champions.

![The Evolution page: the joint Elo of every generation with its margin, and every experiment with its outcome](docs/screenshots/evolution-en.png)

The full history, generation by generation, is on the [live site](https://darwin.esse.dev) and in [CYCLES](docs/CYCLES.md).

## How to reproduce

You need Docker, uv, pnpm and an Anthropic (or OpenRouter) API key. Every session that calls the model costs money, within the daily budget.

```bash
make install
cp .env.example .env           # at the root; then set DARWIN_HOME and DARWIN_LLM_API_KEY
make images                    # sandbox, arena, anchors, test engines
make db-migrate
make genome-init               # creates the empty genome (gen-0)
make run-sessions n=3          # a few trial sessions, then stop
make dev                       # API on :4730, dashboard on :4731
```

`make run-core` runs the experiment without a session limit; `make up` runs it in Docker Compose (`core` and `api`). `make deploy` updates a remote server over ssh without interrupting the agent's session or the Lichess game in progress: it reads `DEPLOY_HOST` and `DEPLOY_DIR` from an untracked `Makefile.local`. `make check` runs format, lint, typecheck and tests.

## Limits

- One run, one model, one machine: the results are a single trajectory, not a distribution.
- The absolute Elo is measured against Stockfish at limited strength; it is not a FIDE or Lichess rating, and the site shows the Lichess performance beside it. On gen-40 (December 2026) the Stockfish scale gave about 2,700, full-strength engines with a known CCRL rating about 2,500-2,600 and Lichess about 2,100: limited Stockfish blunders on purpose, and bot ratings on Lichess sit lower than the engine rating lists (DECISIONS #35). Its margins of ± 40-80 come from a joint fit that takes a gain over the parent to be worth the same against Stockfish: self-play gains often shrink against other opponents, and an SPRT stopped early overstates its gain, so the margins leave that error out.
- Matches use a short time control (8+0.08): gains there may not carry over to slower games.
- Haiku knows engine techniques from its training: what the experiment measures is how well an agent applies known ideas under a strict referee, not discovery.
- The opening book is generated by the referee (random moves at equal material), not yet filtered by Stockfish.
- The fanless laptop and its mixed cores add noise to the games; the referee compensates with more games, not with a correction.

## License

[MIT](LICENSE), except the cburnett chess piece images in `frontend/public/pieces/cburnett/` and the favicon drawn from one of them, which keep their GPLv2+ license.
