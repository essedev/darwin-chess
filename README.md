# darwin-chess

**English** · [Italiano](README.it.md) · [Live site](https://darwin.esse.dev)

An LLM agent writes a chess engine in Rust from an empty crate and keeps evolving it on its own. A change survives only if it wins real games against the previous version, judged by a referee the agent cannot see or touch.

Status: the agent has been paused since 2026-12-17 (DECISIONS #36). The champion, gen-42, keeps playing on Lichess, and the site keeps the whole history: games, the agent's reasoning, verdicts and spend. It ran 24/7 from 2026-11-25.

![The live page of the paused experiment: the champion's strength and the latest generations, the closing card with why it stopped and its final numbers, the referee's balance, what it cost and the bot's latest games](docs/screenshots/live-en.png)

## Question

How far does a cheap, autonomous LLM agent get at building a chess engine when every change it makes has to win games to survive, and nothing it writes can bend the measurement?

## Short answer

Results as of 2026-12-17, when the agent was paused after 22 days:

- The champion is **gen-42**, at about **2,756 ± 53** absolute Elo against limited-strength Stockfish (95% margin, joint estimate) and about **2,220** on Lichess (265 rated games). Against full-strength engines with a known CCRL rating, gen-40 measured about 200 below the Stockfish scale (DECISIONS #35).
- The climb from gen-8 (1,488 ± 82) to gen-15 (2,113 ± 40) took one night: seven generations, each a textbook search or evaluation technique (quiescence, transposition table, null-move pruning, late move reductions, history heuristic, tapered piece-square tables, repetition draws). Before gen-8 the agent had spent four generations on evaluation tweaks worth 17 to 42 Elo each. After gen-15 the steps shrank: thirteen generations in six days, worth 16 to 62 Elo each.
- From 3 December, on the long horizon (DECISIONS #32), gen-29 to gen-42 came in ten days. The largest steps came from an evaluation the agent trained instead of writing it: a small network on top of its hand-written evaluation (+63 Elo over the parent), then the same network on labels from a depth-8 search (+82). Beside them, a clock that spends more time on uncertain positions (+82) and shallow pruning (+33 to +62).
- After 13 December nothing passed: three submissions (-9.7, +2.8 inconclusive after 3,000 games, -8.2) and about forty local screens of the agent's own, all near zero. The ideas left are worth +2 to +5 Elo, while the referee's SPRT (bounds 0 and 10, at most 3,000 games) passes mainly gains of +10 or more, and resolving smaller ones takes more games than the server plays in a day. The agent wrote the same diagnosis in its own strategy: the measurement is the bottleneck.
- Of 456 iterations, 43 were accepted, 50 rejected by the referee, 337 ended without a submission, 17 were stale, 6 failed and 3 were stopped by a session limit. The agent is Claude Haiku 5.5 running in pi at effort `high`: the 500 sessions (456 iterations and 44 reflections) cost 5.47 $ in all. Most of the agent's 94 jobs were local matches screening its changes; the others generated self-play labels and trained the network.
- On 3 December the setup changed (DECISIONS #32). The agent's strategy had become a list of about forty small ideas, all flat or negative, and the platform pushed it there: each session asked for one experiment to submit and started again from the champion. Now the agent works on a workbench that persists between sessions, no session has to end with a submission, and the prompt welcomes work of days whose first versions lose.

## Hardware and setup

- The experiment ran on a MacBook Air M4 at home: 10 cores (4 performance, 6 efficiency), 16 GB, no fan, Docker Desktop. No GPU: Docker on a Mac cannot see it.
- The Docker VM sees all 10 cores (measured on 3 December), pending a one-hour load test: 2 for the agent's builds, 6 for games (3 in parallel), 4 for a job. Under sustained load the fanless Air slows down, and the mixed cores add noise, so a verdict needs more games.
- Since 24 December 2026 the Lichess bot and the site run on a Lenovo ThinkCentre M920q (i5-8500T, 6 cores, 16 GB, Ubuntu): gen-42 searches there at about 38% of its speed on the M4, so its Lichess rating before and after that day does not compare (DECISIONS #38).
- Agent: Claude Haiku 5.5 (Anthropic by default, OpenRouter as an option) inside [pi](https://www.npmjs.com/package/@earendil-works/pi-coding-agent), pinned and driven in RPC mode, with a daily budget of 2 $ spread over the hours.
- Backend: Python 3.13, FastAPI, SQLAlchemy 2.0 async, Alembic, python-chess (uv). Ledger: SQLite.
- Frontend: React 19, TypeScript strict, Vite, Tailwind v4, shadcn/ui, TanStack Query (pnpm). Bilingual dashboard, public at https://darwin.esse.dev through a Cloudflare Tunnel.
- Games played by fastchess; anchors are a random player and Stockfish 17.

## Method

- **Genome** (`genome/`): the engine in Rust, owned by the agent. It is a separate git repository, public as [darwin-chess-genome](https://github.com/essedev/darwin-chess-genome): every accepted commit is a generation.
- **Sandbox**: the agent's commands run in a Docker container with the Rust toolchain, a few vendored crates and PyTorch CPU, with no network, no Stockfish and no referee code.
- **Referee**: trusted code outside the sandbox. A candidate goes through the gates in order of cost: clean build, perft on random positions (standard counts are known and could be hardcoded), smoke games, then the match. Against the champion the match is a pentanomial SPRT (elo0 0, elo1 10, alpha and beta 0.05) at 8+0.08, played in batches; the referee re-reads every PGN with python-chess and computes the SPRT itself. Every engine process runs in its own container (no network, 1 CPU, read-only binary).
- **Anchors**: every new champion plays a ladder of Stockfish 17 at `UCI_Elo` 1320, 1600, 2000, 2400 and 2800, starting from the rungs around its expected Elo. The absolute Elo with its 95% margin is one maximum-likelihood fit over all the evidence: every rung played by every champion and the match in which each champion beat the one before.
- **Orchestrator**: wakes the agent on events (a verdict, a finished job, a batch of Lichess losses). Every iteration starts from a fresh context, on a workbench that persists: the genome as the last session left it, moved onto each new champion. A session has 40 minutes, 80 tool calls and 0.25 $, and the agent is told so; no session has to end with a submission, and work of many days stays on the workbench until the agent believes it wins. When the next step needs a job or a verdict, the agent ends the session with `wait`, and the next one starts when it arrives. Every 10 iterations the agent rereads the whole history and rewrites its own strategy.
- **Lichess**: a bot plays the reigning champion around the clock. Lichess never judges candidates; Stockfish analyses every loss and the agent receives it as a lesson. Every game has its own page on the site, with Stockfish's analysis move by move.
- Division of roles, by design: the LLM builds and optimizes the machine, and chess knowledge in the evaluation is meant to come from a network trained on the engine's self-play, not from the LLM's memory.

![A session page: every action of the agent phrased in words, its summarized reasoning in between, the real command one click away](docs/screenshots/session-en.png)

Details in [Architecture](docs/ARCHITECTURE.md), [Decisions](docs/DECISIONS.md), [Ledger schema](docs/DATABASE_SCHEMA.md), [Cycles](docs/CYCLES.md) and [Roadmap](docs/ROADMAP.md).

## Results

Absolute Elo is the joint estimate the site shows (DECISIONS #29), as of 2026-12-17; the gain is the match that promoted the champion over its parent.

| Date | Champion | Absolute Elo | Change | Gain over parent |
|---|---|---|---|---|
| 2026-11-25 | gen-3 to gen-7 | between 1,117 and 1,213, ± 52-56 | small evaluation tweaks | +17 to +42 each |
| 2026-11-25 | gen-8 | 1,488 ± 82 | iterative deepening with MVV-LVA ordering | +416 ± 149 |
| 2026-11-25 | gen-9 | 1,691 ± 64 | quiescence search | +470 ± 1,047 (near-whitewash match) |
| 2026-11-26 | gen-10 | 1,771 ± 52 | transposition table | +94 ± 36 |
| 2026-11-26 | gen-11 | 1,826 ± 48 | null-move pruning | +61 ± 28 |
| 2026-11-26 | gen-12 | 1,841 ± 47 | late move reductions | +16 ± 11 |
| 2026-11-26 | gen-13 | 1,892 ± 48 | history heuristic for move ordering | +51 ± 24 |
| 2026-11-26 | gen-14 | 2,024 ± 46 | tapered piece-square tables | +119 ± 37 |
| 2026-11-26 | gen-15 | 2,112 ± 40 | repetitions scored as draws in the search | +84 ± 34 |
| 2026-11-26 | gen-16 | 2,147 ± 36 | larger bonus for advanced passed pawns | +32 ± 19 |
| 2026-11-26 | gen-17 | 2,177 ± 33 | more time per move | +32 ± 19 |
| 2026-11-27 | gen-18 | 2,195 ± 32 | more selective search of late moves | +17 ± 12 |
| 2026-11-27 | gen-19 | 2,216 ± 32 | a faster engine that plays the same moves | +24 ± 15 |
| 2026-11-28 | gen-20 | 2,228 ± 32 | prefers the fastest mate | +19 ± 13 |
| 2026-11-29 | gen-21 | 2,252 ± 32 | deeper search of the best moves | +37 ± 20 |
| 2026-11-29 | gen-22 | 2,268 ± 32 | a faster search | +30 ± 18 |
| 2026-11-29 | gen-23 | 2,279 ± 32 | bonus for the bishop pair | +20 ± 13 |
| 2026-11-29 | gen-24 | 2,305 ± 32 | deeper search of checking moves | +62 ± 28 |
| 2026-12-01 | gen-25 | 2,320 ± 31 | a larger transposition table, kept across moves | +27 ± 17 |
| 2026-12-01 | gen-26 | 2,331 ± 31 | a higher depth cap when the clock allows | +17 ± 12 |
| 2026-12-01 | gen-27 | 2,343 ± 31 | a faster search that plays the same moves | +16 ± 12 |
| 2026-12-02 | gen-28 | 2,354 ± 32 | a stronger null-move reduction at depth | +16 ± 12 |
| 2026-12-03 | gen-29 | 2,393 ± 34 | a faster evaluation that makes the same decisions | +45 ± 22 |
| 2026-12-04 | gen-30 | 2,438 ± 35 | more time on uncertain positions | +82 ± 32 |
| 2026-12-05 | gen-31 | 2,452 ± 35 | a faster engine that plays the same moves | +22 ± 15 |
| 2026-12-06 | gen-32 | 2,463 ± 36 | a more efficient transposition table | +18 ± 13 |
| 2026-12-06 | gen-33 | 2,481 ± 39 | futility pruning: hopeless moves skipped near the leaves | +62 ± 27 |
| 2026-12-06 | gen-34 | 2,502 ± 41 | faster attack detection and move ordering | +56 ± 25 |
| 2026-12-07 | gen-35 | 2,511 ± 41 | a bonus for attacks on stronger pieces | +15 ± 11 |
| 2026-12-07 | gen-36 | 2,538 ± 39 | a small network trained on top of the hand-written evaluation | +63 ± 27 |
| 2026-12-07 | gen-37 | 2,568 ± 38 | attacks and hanging pieces in the evaluation | +49 ± 24 |
| 2026-12-07 | gen-38 | 2,601 ± 38 | losing captures skipped by static exchange evaluation | +54 ± 25 |
| 2026-12-09 | gen-39 | 2,617 ± 39 | a bundle of small search changes | +24 ± 15 |
| 2026-12-10 | gen-40 | 2,685 ± 43 | the network retrained on labels from a depth-8 search | +82 ± 33 |
| 2026-12-13 | gen-41 | 2,715 ± 45 | reverse futility pruning | +33 ± 19 |
| 2026-12-13 | gen-42 | 2,756 ± 53 | internal iterative reductions | +44 ± 22 |

The agent spent four generations on small evaluation tweaks. Two changes came just before the jump: reasoning effort raised to `high` (DECISIONS #25), and the periodic reflection counted from the ledger: its in-memory counter reset at every restart, so the agent had never reflected. The first real reflection (experiment 25) was followed by iterative deepening (experiment 26), which became gen-8; the next seven champions came overnight, one classic technique each.

From gen-8 to gen-15 the referee rejected no candidate it judged; the work lost was the work that went stale. 6 of those 17 iterations prepared their candidate while another was on trial, and their change no longer applied once that one became champion. After gen-15 the referee rejects again: of the next 20 iterations, 5 were accepted, 7 rejected, 5 ended without a submission, 1 went stale and 2 were still on trial on 2026-11-28.

Between gen-24 and gen-28 the joint estimate kept rising by about 15 Elo a champion, the gains of their matches, while the ladder alone stayed around 2,300: gen-24 scored 0.50 against the 2400 rung, gen-28 0.39. With 40 games per rung each of those measures is about ± 80 Elo, so the ladder cannot tell a small gain from none; nothing outside self-play shows one either.

From gen-29, on the long horizon (DECISIONS #32), the gains showed outside again: the ladder alone went from 2,282 ± 71 for gen-28 to 2,660 ± 86 for gen-40, and the Lichess performance from about 2,030 to about 2,220. The two largest steps were the network the agent trained on top of its own evaluation (gen-36) and the same network retrained on deeper search labels (gen-40). After gen-42 (13 December) nothing passed, and on 17 December the agent was paused (DECISIONS #36).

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

`make run-core` runs the experiment without a session limit; `make up` runs it in Docker Compose (`core` and `api`). `make deploy` updates a remote server over ssh without interrupting the agent's session or the Lichess game in progress: it reads `DEPLOY_HOST` and `DEPLOY_DIR` from an untracked `Makefile.local`. With `DARWIN_AGENT_ENABLED=false` in `.env`, `core` runs without the agent: only the Lichess bot, the game commentary and the backups. `make check` runs format, lint, typecheck and tests.

## Data

Everything the run produced is public:

- the engine, every generation and every attempt: [darwin-chess-genome](https://github.com/essedev/darwin-chess-genome);
- the ledger (SQLite, schema in [DATABASE_SCHEMA](docs/DATABASE_SCHEMA.md)) with every game the referee played, the agent's memory and session transcripts, the referee's match streams, and the jobs with the self-play training data: the files of the [`data-2026-12-24` release](https://github.com/essedev/darwin-chess/releases/tag/data-2026-12-24), described there.

## Limits

- One run, one model, one machine: the results are a single trajectory, not a distribution.
- The absolute Elo is measured against Stockfish at limited strength; it is not a FIDE or Lichess rating, and the site shows the Lichess performance beside it. On gen-40 (December 2026) the Stockfish scale gave about 2,700, full-strength engines with a known CCRL rating about 2,500-2,600 and Lichess about 2,100: limited Stockfish blunders on purpose, and bot ratings on Lichess sit lower than the engine rating lists (DECISIONS #35). Its margins of ± 40-80 come from a joint fit that takes a gain over the parent to be worth the same against Stockfish: self-play gains often shrink against other opponents, and an SPRT stopped early overstates its gain, so the margins leave that error out.
- Matches use a short time control (8+0.08): gains there may not carry over to slower games.
- Haiku knows engine techniques from its training: what the experiment measures is how well an agent applies known ideas under a strict referee, not discovery.
- The opening book is generated by the referee (random moves at equal material), not yet filtered by Stockfish.
- The fanless laptop and its mixed cores add noise to the games; the referee compensates with more games, not with a correction.

## License

[MIT](LICENSE), except the cburnett chess piece images in `frontend/public/pieces/cburnett/` and the favicon drawn from one of them, which keep their GPLv2+ license.
