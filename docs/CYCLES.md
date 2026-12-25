# Cycles

One cycle per closed unit of work, most recent first. It keeps the last ~15 cycles; older ones move to `docs/archive/`.

## Cycle 12: a bot that notices a dead connection (2026-12-25)

**Goal**: find why the API used a tenth of a core with nobody on the site; it turned up that the bot had stopped again.

**Done**:
- Bot: on 24 December at 15:34 UTC the server's network link went down for 13 seconds. The event stream had no read timeout, so its dead connection never failed: for 17 hours the bot sent 66 challenges and heard no answer, and the game in progress was lost on time. Lichess's client now gives up on any read after 30 seconds without even a keep-alive, and both streams reconnect.
- API: the live poller looked at the event stream of every match ever played, 8,128 folders, once a second (102 ms of CPU each time). It now follows only the folders written lately.

**Decisions**: none.

**Next step**: the week of the bot under the check starts again (see `ROADMAP.md`).

## Cycle 11: the bot on a Linux box, the data in public (2026-12-24)

**Goal**: move what is left running off the MacBook Air, and put everything the experiment produced where others can read it.

**Done**:
- Server (#38): `core`, `api` and the tunnel run on a ThinkCentre M920q with Ubuntu. On Linux both services run as the user that owns the data, and the engines are built for the CPU (`DARWIN_ENGINE_TARGET_CPU`). gen-42 searches at 38% of its speed on the M4.
- The bot had not played from 21 December at 01:09 UTC to the 24th at 04:20, and nobody noticed. Lichess had opened a game it then lost track of (the opponent never moved, the stream carried only keep-alives, and at the end the game answered 404), and the bot waited for it, declining every challenge. A game silent past what its clocks allow is now left after one reconnection, and `/api/health/bot` answers 503 after six hours without a game.
- Data (#39): the genome is the public repository `darwin-chess-genome`; the ledger, the agent's memory and transcripts, the match streams and the jobs are the files of the release `data-2026-12-24`.

**Decisions**: #38 (the bot and the site move, the agent does not), #39 (the data is public).

**Next step**: a week of the bot under the new check (see `ROADMAP.md`).

## Cycle 10: the agent paused, the champion keeps playing (2026-12-15 to 2026-12-17)

**Goal**: stop spending the server on an agent whose ideas the referee can no longer resolve, while the champion keeps playing on Lichess and the site stays up.

**Done**:
- Pause (#36): from 13 December nothing passed the referee, three submissions (-9.7, +2.8 inconclusive at 3,000 games, -8.2) and about forty local screens near zero. With `DARWIN_AGENT_ENABLED=false` `core` runs no sessions and kills a job left running at startup, keeping its output and log tail; the Lichess bot, its game review and commentary, the daily ledger copy and the verdicts already queued go on. The overview reports the agent as `frozen` and the site says the experiment is paused; Compose passes the variable to `api` too, which has no `env_file`.
- Site: a session stopped by any limit is named as such; the three `budget_stop` sessions had all hit the 40 minutes, under two cents each, and the site called them stopped by the spending cap.
- Live page of a paused experiment (#37): after the pause it still looked like a running experiment with a notice on top (session #500 waiting for a job that would never end, "spent today" at $0.00 of $2.00, undated verdicts). Concept E weighed four variants; A2, "Epilogo", keeps the three columns and makes every still part say it is still: the page opens on the bot's Lichess game, the referee tab is a closing card (why it stopped, generations, sessions, spend and Lichess games, links to Evolution, the last session and Mind), the right column shows the referee's balance and the experiment's total spend, the top bar says since when it is paused, and the agent's last thought is gone. A long result word ("Annullata", "Aborted") no longer overlaps the opponent in the recent Lichess games. Site changelog 0.8.0.
- Development: the secrets come from Infisical (environment `dev`) through the Makefile, a `.env` at the root still wins and CI skips it; `make secrets-check env=<env>` compares the example with Infisical.
- Outcome: gen-29 to gen-42 came between 3 and 13 December on the long horizon of #32, the largest steps from an evaluation the agent trained instead of writing it (a small network on top of its hand-written evaluation, +63 Elo over the parent, then on labels from a depth-8 search, +82), beside a clock that spends more time on uncertain positions (+82). On 17 December gen-42 stands at 2,756 ± 53 joint Elo and about 2,220 on Lichess (265 rated games). Of 456 iterations 43 accepted, 50 rejected, 337 unsubmitted, 17 stale, 6 failed, 3 stopped by a limit; 500 sessions for 5.47 $; of 94 jobs most were local matches, the rest self-play labels and training. README results in both languages.

**Decisions**: #36 (the agent can be paused while the champion keeps playing), #37 (the Live page of a paused experiment reads as an epilogue).

**Next step**: the agent stays paused; resuming needs a referee that resolves gains of +2 to +5 Elo (more games an hour, a finer SPRT, see `ROADMAP.md` and `BACKLOG.md`).

## Cycle 9: what the Elo measures, a live board that does not lie (2026-12-08 to 2026-12-10)

**Goal**: explain why the site gave gen-40 about 2,700 while the bot performed about 2,100 on Lichess, and stop the Live page from showing an old match as live.

**Done**:
- Live page: `/api/live` returned the newest match's last position forever, so the board showed gen-38's rating game as live for eleven hours. A stream still for ten minutes is now over; with no referee game the middle shows the bot's Lichess game if one is on, else the agent's session and, after a session ended with `wait`, what it waits for and until when (a `waiting` status event the tool records, read by the overview).
- Elo (#35): gen-40 measured off the server against full-strength engines with a known CCRL rating (GNU Chess 6.2.9, Glaurung 2.2) at 8+0.08 and 120+1. Neither the server's load nor the short clock explains the gap: strength-limited Stockfish rates it about 200 above those engines, and Lichess bot ratings sit about 500 lower still. The anchors stay Stockfish alone; the Elo panel shows the Lichess performance beside it with the same weight and says the scales do not compare. README limits updated in both languages.
- Build: check-prose v2, which exempts itself.

**Decisions**: #35 (the Elo stays on the Stockfish scale, the Lichess performance beside it).

**Next step**: keep judging the long horizon of #32 (see `ROADMAP.md`).

## Cycle 8: an agent that waits, and sees its jobs while they run (2026-12-03 to 2026-12-08)

**Goal**: stop the empty sessions the long horizon produced while the agent waited on a long job, and let it read and end the jobs it waits on.

**Done**:
- Reflection: one asked with `make reflect` is told the rules changed, and asked to reread the system prompt and rewrite its memory for the rules as they are (#32).
- Waiting (#33): on 7 December the agent started job 33, a 20-hour match, and from 18:20 ended a session every two minutes (#313 to #379 and on), about sixty in three hours with seven reflections, each one checking the job and stopping. The `wait` tool now ends the session and holds the next one until a job ends, a verdict arrives, a reflection is asked or the hours the agent gave pass.
- Bare sessions (#34): two or more in a row without a submission, a lesson or a job are one entry on Evolution, in the session prompt and in the `experiments` tool; the ledger keeps every row.
- Jobs: `run_job` status gives a running job's clock against its limit and the lines it printed so far, and the session prompt carries the clock and the last line; the system prompt asks to size jobs to their limit and write results as they come. Job 33 had asked for 2,400 games in 20 hours and played about 55 an hour, so its limit would stop it around game 1,100. `run_job stop` ends a job that no longer pays: it keeps the output and the log tail, frees the slot, and no `job_done` follows.
- Site changelog 0.7.1.

**Decisions**: #33 (the agent ends a session with `wait`), #34 (a run of bare sessions is one entry, the ledger keeps every row); #32 updated for the asked reflection.

**Next step**: see whether waits replace the idle sessions and whether the agent sizes and stops its jobs on its own; keep judging #32 (see `ROADMAP.md`).

## Cycle 7: a long horizon, on a workbench that persists (2026-11-28 to 2026-12-03)

**Goal**: show what the jobs feed into, count the site's visits, and take the agent out of the one small accepted step per session once the champions stopped moving the strength measured outside self-play.

**Done**:
- Jobs on the site: which later sessions read a job's files is derived from the `/jobs/<id>/` paths in their tool calls, never stored; a session's page lists the jobs it started and those it read, its header says what woke it, Evolution marks the experiments tied to a job. The pages outside the tabs open with a link back to where the visitor came from, filters included.
- Site: visits counted with the self-hosted Umami, pageviews sent by hand because the site moves through the hash; a privacy notice, `#/privacy`, linked from the Lab; raster icons beside the SVG favicon. Unsubmitted sessions get their own filter instead of sitting among the rejected. Site changelog 0.7.0.
- Referee: a match resumes from its last saved batch after a restart of `core` (#31), after a deploy on 3 December threw away about five hours of games of experiment 144.
- Jobs: 4 CPUs and up to 24 hours by default; their containers carry the job id, survive a restart of `core` and are adopted by the next start.
- Agent (#32): the genome persists between iterations as a workbench (`refs/darwin/workbench` in the mirror), rebased onto each new champion and left in place on a conflict; a submission is the whole workbench. The prompts no longer ask for one experiment per session and welcome work whose first versions lose; `abandoned` becomes `unsubmitted` with a data migration; the reflection asks where the road leads; `make reflect` asks for one out of turn.
- Outcome: by 30 November gen-24 at 2,364 ± 47 joint Elo; of 92 iterations 25 accepted, 25 rejected, 25 unsubmitted, 10 stale, 5 failed, 2 under judgement, 99 sessions for 1.09 $. Job 3 played self-play games that later sessions read, and the agent fitted Texel-style evaluation weights on them (experiments 75 and 76), which lost locally; no job has trained a network. By 3 December gen-28 at 2,368 ± 38, but the ladder alone has measured about 2,300 since gen-24 and the bot holds about 2,000 on Lichess: the self-play gains stopped showing outside, which led to #32.

**Decisions**: #31 (a match resumes after a restart), #32 (a long horizon on a workbench that persists); #22 consolidated with #31, #26 and #27 with #32.

**Next step**: deploy and `make reflect`, then judge #32 over the next reflections (see `ROADMAP.md`); the referee's measured limits (the match cap that truncates small gains, 40 games a rung on the ladder, repeated experiments) are in `BACKLOG.md`.

## Cycle 6: the bot's games on the site, jobs that run, the record kept (2026-11-27 to 2026-11-28)

**Goal**: give the Lichess games the analysis Lichess does not show for them, make the agent's jobs work and readable, and stop losing what the experiment produces.

**Done**:
- Lichess games on the site (#30): `#/partite`, every finished game grouped by day, paged and filtered by generation, result, rated, opponent's name, bot or human and speed, with filters and page in the address; `#/partita?id=…`, the board to step through, the evaluation curve, moves judged on the winning chances they gave away with Lichess's thresholds, the turning point and the commentary. The last games on the Live page open them.
- Jobs: the agent's first two self-play jobs (28 November, sessions 62 and 63) failed right after the build because jobs built into `/tmp/target` and the binary was never at the contract's path; the job's snapshot now links `target` there, and the prompt says the path holds inside a job. `run_job` requires a one-sentence purpose, shown under the agent's thought on the Live page and, with how the job ended and why it failed, on the page of the session that started it. Jobs 1 and 2 predate the field: their purpose was filled in by hand on 28 November from the agent's own notes ("self-play data for a later Texel-style tuning of eval weights").
- Lichess bot: challenges and bot games follow hourly shares with at most an hour in reserve (the day's 150 challenges ran out in five hours); an opponent with 10 games in 24 hours is declined; the performance per generation counts rated games only, after a casual opponent lost 43 of 45 games to gen-17 (#6).
- The record: pi saves every session as a JSONL transcript, the memory folder is committed after every session to a bare repository only the orchestrator writes (#15), history before 27 November rebuilt from the tool calls; `core` copies the ledger every day with SQLite's online backup.
- Site: no horizontal scroll on phones (the side column caps its track, the help opens in a popover kept on screen, the Elo chart thins its labels); screenshots of the live site in both READMEs. Site changelog 0.6.0.
- Outcome: five more champions, gen-16 to gen-20 (passed pawns, time per move, more selective late move reductions, a faster engine with the same moves, the fastest mate); gen-20 at 2,265 ± 41 joint Elo on 28 November, gen-15 refitted at 2,132 ± 43. The referee rejects again: of the 20 iterations after gen-15, 5 accepted, 7 rejected, 5 abandoned, 1 stale, 2 under judgement. 63 sessions for 0.62 $ since the start.

**Decisions**: #30 (the bot's games reviewed on the site, derived from the stored evaluations); #6 and #15 consolidated (rated games only, the memory's history).

**Next step**: see whether the next jobs finish now that the build path works, and whether one ever trains the network of #1; look at the five abandoned sessions (no submission, work kept as `wip`), now more frequent than stale candidates (BACKLOG).

## Cycle 5: an agent that knows its limits, the session on the site, one Elo for all (2026-11-26)

**Goal**: free the agent from the habit of one small change per session, let visitors see what it does between thoughts, and give the champions an Elo the games support.

**Done**:
- Agent: the system prompt invites it to work on what it thinks matters most, with no hint about where, and lets a session end without a submission (#26); the session prompt states the start time and the three limits, the system prompt explains what a job sees and that its end wakes a session, and unsubmitted work is kept as `refs/darwin/wip-<id>` (#27). It followed session 30, which slept 15 minutes inside the session waiting for its own test match.
- Session page (#28): the orchestrator stores the model's summarized reasoning, tool arguments as JSON and pi's call id; `/api/sessions/{id}` and `#/sessione?id=N`, one line per tool call phrased by fixed rules, linked from Live, Evolution, Code and Mind. Site changelog 0.5.0.
- Live page: every session counted (reflections included) and the running one's current action, a whole commentary readable in place, the spend card with model, effort, today's tokens and cost per session. The ledger records the tokens written to the prompt cache, recovered from the cost for past calls: the cache share drops from a false 100% to 90%. The logo's knight as favicon, excluded from MIT with the pieces.
- Lichess: the bot stays under the daily caps (200 challenges sent, 100 bot games): challenges recorded in the ledger, stop at 150 and 90 over 24 hours, three attempts per round. Games resumed: gen-15 has won its first 11.
- Elo (#29): one maximum-likelihood fit over every anchor rung and every promotion match replaces the per-generation rating; the ladder starts at the rungs around the expected Elo instead of climbing from 1320.
- Outcome: seven champions overnight, gen-9 to gen-15, each a textbook technique (quiescence, transposition table, null move, late move reductions, history heuristic, tapered piece-square tables, repetition draws). gen-15 at 2,079 ± 75 joint Elo (1,919 ± 166 against the anchors alone), gen-8 at 1,487 ± 81. Since gen-8, of 17 iterations: 7 accepted, 6 stale, 1 error, 1 abandoned, 2 under judgement, none rejected. 44 sessions for 0.35 $ since the start; at `high` an iteration costs 1-3 cents. No job has run yet: the evaluation is still hand-written.

**Decisions**: #26-#29 (curiosity with no hints, limits in the prompt and work kept in `wip`, a page per session as a log, joint Elo and a ladder from the expected rung).

**Next step**: judge #25-#27 on the next reflections (jobs, tools, variety of changes; whether the network of #1 ever starts); look at the stale rate, now the main source of lost work; check the joint fit as the chain grows (#29).

## Cycle 4: visual identity, updates without interruptions, an agent that thinks harder (2026-11-25)

**Goal**: make the site readable and recognizable, update the server without losing work, and get the agent out of the small tweaks it had been stuck on for four generations.

**Done**:
- Updates: `make deploy` drains `core` before recreating it (no new sessions or Lichess games, the ones in progress finish), and `core` handles SIGTERM; `make deploy only=api` restarts only the site and leaves `core` working.
- Translations: the agent's live thought, strategy, notes and instructions in Italian too, with refused translations avoided and retried. Commentary that tells human opponents from bots, move ordinals in Italian.
- Live page: follows one game to its end instead of jumping among the three running in parallel, our engine always at the bottom, the match wins next to the names.
- Visual identity: concept C in five rounds, variant E chosen (one colour per subject, loading, error and empty states animated in ASCII); loading centred on the page. Site changelog 0.3.0 and 0.4.0.
- Agent: knows where to find past attempts; reasons at effort `high` instead of `low`. Reflection is counted from the ledger: the in-memory counter reset at every restart of `core`, so the agent had never reflected; now it rereads the whole history (experiments, code of past attempts, Lichess losses).
- Outcome: the first real reflection (experiment 25) was followed by iterative deepening with MVV-LVA ordering (experiment 26), which became gen-8 with +416 ± 149 Elo over the champion and 1,488 ± 115 absolute Elo, up from gen-7's 1,259. At high effort a session costs 0.007-0.018 $, against about 0.002 $ at `low`; since the start of the experiment, 29 sessions for 0.14 $ in all.
- Lichess: after a 429 the bot waits as long as Lichess asks (response body or `Retry-After`), doubles the pause up to 4 hours when Lichess does not say, and logs the response. In production: at 22:44 Lichess still refuses challenges without saying how long to wait, pause up to 16 minutes; last game played at 19:59.

**Decisions**: #22-#25 (drain `core` before restarting, everything translated except the code, visual identity, high effort without subagents); #20 partly superseded by #23.

**Next step**: check that Lichess challenges resume and, if the limit holds, find out which limit it is; measure the cost and yield of high effort over a day (#25). Queued for the referee: quiescence (experiment 29), behind mate scores by distance (28).

## Cycle 3: running on the server, Lichess and the public site (2026-11-25)

**Goal**: the first paid sessions, then the experiment running 24/7 on the server with the Lichess bot and a dashboard that can be watched from outside.

**Done**:
- First paid sessions: `submit` accepts work the agent has already committed, in genesis and first steps the next session waits for the verdict (work on the old base ended up `stale`), the prompt explains every verdict.
- Lichess bot written by us, always on the reigning champion: losses analysed by Stockfish and handed to the agent as lessons, weak opponents while the rating is provisional, another challenge right away when one is declined, trials limited to N games.
- The agent's lab: vendored Rust crates, PyTorch CPU for training, disk quotas for jobs.
- The server: ledger in a Docker volume after rows went unseen between SQLite connections, containers labelled per instance and cleaned up at startup, fixes from the first hours (opening generator, submissions identical to the base, ratings interrupted by a restart). A single `data/` and a single `.env` at the root.
- Site: Evolution, Code, Mind and Lab pages, a bilingual site with commentary on games and verdicts written by Haiku, public on darwin.esse.dev through a Cloudflare Tunnel. Redesign of the Live and Evolution pages with concept B (balanced columns, Elo with its 95% margin, short experiment titles, live SPRT progress), changelog 0.1.0 and 0.2.0.
- Outcome: five generations in the afternoon; from gen-3 on the champion has an absolute Elo against Stockfish, between 1,130 and 1,190 with margins of ± 120-140.

**Decisions**: #17-#21 (Anthropic provider by default, libraries and no GPU, ledger in a volume and instances, public bilingual site with commentary kept apart from the agent, Live page with balanced columns and Elo with its margin).

**Next step**: update the server without interrupting the session and the game, translate the rest too, the site's visual identity.

## Cycle 2: the complete pipeline, locally (2026-11-25)

**Goal**: build every piece of the experiment (M1-M4) and start on deploy and anchors (M5, M6), so that only the paid trials and going live remain.

**Done**:
- M1 Referee: clean build from a commit, perft on random positions with a per-move breakdown, smoke, games played by fastchess in the `arena` container with one container per engine, PGNs re-read with python-chess, pentanomial SPRT in batches computed by us, the random player as the first anchor, gates per phase. Tested with real UCI engines, including deliberately faulty ones; a shim removes the containers of engines that ignore `quit`.
- M2 Ledger: tables, initial migration and store; SQLite in WAL mode, `core` writes and the API reads.
- M3 Orchestrator: pi in RPC mode from an empty folder with automatic loading off, an extension that brings `read`/`write`/`edit`/`bash` into the sandbox and forwards `perft_check`, `submit`, `experiments`, `run_job` to the local tools API; trusted mirror the referee builds from, agent memory outside the genome, event-driven wake-ups, periodic reflection, spend in hourly shares. A complete session tested end to end with a fake model.
- M4 Dashboard: read-only API (overview, game in progress from fastchess's events, SSE) and direction D of the concept, with the cburnett pieces and their license.
- M5, partly: a single `darwin-backend` image for the `core` and `api` services in Compose (`make up`), data mounted at the same path as on the host. Tested locally.
- M6, partly: a ladder of Stockfish 17 anchors at limited strength (`UCI_Elo` from 1320 to 2800); every new champion is measured after its promotion and the dashboard shows the absolute Elo, or the Elo relative to the random player below the ladder.

**Decisions**: #9-#16 (lessons from Lichess, fastchess plays and the referee judges, pi as the harness, tools, rhythms, deploy in Compose, trusted mirror, tests with a fake model); #5 partly superseded by #11.

**Next step**: the 3 paid trial iterations with measured cost, which are also the first acceptance of a real Rust genome. Then deploy on the server, the Lichess bot, a book filtered by Stockfish (see `ROADMAP.md`).

## Cycle 1: scaffold and design (2026-11-24)

**Goal**: settle the vision, the trust boundaries and the stack, and choose the dashboard's direction before writing code.

**Done**: scaffold of backend, dashboard and Docker sandbox, genome `gen-0` created and built offline in the sandbox. Dashboard concept with four directions, D chosen, with the move list and the piece set.

**Decisions**: #1-#8 (division between LLM and network, immutable referee, SQLite, append-only ledger, Haiku through OpenRouter, Lichess as an external measure, dashboard D, cburnett pieces and Lucide icons).

**Next step**: referee, ledger, orchestrator.
