# Backlog

Open work nobody is about to do, by area, in no order. What is planned next is in `ROADMAP.md`.

## Resuming the agent

What the agent would need before it is turned back on (DECISIONS #36), from the analysis of 17 December.

- **The agent does not know the referee's conditions**: the prompts never state the clock (8+0.08), the SPRT bounds (0 and 10) or the cap (3,000 games). The agent guessed 15+0.25 and spent job 94, 22 hours, measuring a change at that clock "at the referee's clock", and job 93 calibrating it. State them in the system prompt, generated from `referee/gates.py` so they cannot drift, and ask a reflection.
- **A finer SPRT**: bounds 0 and 5 with a cap near 12,000 games would let true +5 changes pass, at about 28 hours a verdict at today's 420 games an hour. Only together with tuning the server.
- **A server for it**: the agent's numbers in this section were taken on the MacBook Air. Where the bot runs since 24 December gen-42 searches at 38% of that speed on 6 cores shared with other services: the referee and the jobs need another machine (DECISIONS #38), and its binaries rebuilt there.
- **Tuning the server**: a one-hour load test to tune cores and parallel games (the Air has no fan). 3 games in parallel keep about 3 of the 10 cores busy (engines think one at a time), about 420 games an hour. Candidate: 5 games in parallel, measured on games per hour and on each engine's nodes per second over time, with a job's 4 cores counted in.
- **Idle cores**: one job at a time (`MAX_RUNNING`) with 4 CPUs, while the referee ran about 18% of the time from 14 to 17 December. A second job needs more memory than Docker Desktop's 5.85 GB.
- **Another server**: on 17 December gen-42 searched 3.17 M nodes/s on one core of the M4 and 2.95 M on marte (Xeon E-2286G, AVX2 build; 2.47 M without), 19 M at most over 9 engines there: about the same compute. Only a machine with many more cores changes the games per day.

## Site

- **Why the agent stopped, on Evolution**: variant A3 of concept E (`docs/concepts/concept-e-pausa.html`) plotted the attempts after gen-42 against the referee's +10 bound. It explains the pause better than the balance the Live page shows, and was set aside for the Live page only because it belongs on Evolution (DECISIONS #37).

## Opening book

- **M6 Opening book**: a book filtered by Stockfish instead of the random one the referee generates (per DECISIONS #10). The anchor ladder is already done.

## Referee

- **Stale candidates**: from gen-8 to gen-15, 6 of 17 iterations ended `stale`: the agent prepared its candidate while another was on trial, and the change no longer applied on top of the new champion. In the 19 iterations after experiment 42 none did, while 7 were rejected. To resume if it comes back: read the conflicts of experiments 27, 30, 32, 35, 38 and 42 (real overlaps on the same code, or a reapplication stricter than it needs to be) before choosing a remedy.
- **Joint Elo fit** (per DECISIONS #29): the evidence fits the logistic model with more spread than it assumes (chi-square 33 over 19 degrees of freedom on 26 November). Recheck as the chain grows; if the misfit grows, consider discounting the self-play gains or weighing the matches by their pentanomial variance.
- **The match cap truncates small gains**: an SPRT with bounds 0 and 10 Elo stops at 3,000 games; #143 ended at +10.7 with LLR 2.16 of 2.94, #116 at +9.6, both rejected as inconclusive, while recent champions were promoted at about +16. Raise the cap once the referee plays more games an hour (see "Resuming the agent", tuning the server), not before: today a match of 3,000 games takes about seven hours. The same limit paused the agent once its ideas fell to +2 to +5 Elo (DECISIONS #36).
- **The ladder alone has 40 games a rung** (about ±80 Elo a rung): too few to tell whether gen-24 to gen-28 gained anything outside self-play. More games per rung for new champions, on the cores the referee leaves idle.

## Agent

- **Unsubmitted sessions were the agent's own filter** (called `abandoned` until DECISIONS #32): by 30 November 25 of 92 iterations ended without a submission, none at a limit; the agent dropped changes below a +25-30 Elo bar it set itself on 320-game local matches (about ±20 Elo of error), while recent champions were promoted at +16 to +37. Under #32 a session without a submission is the normal state of work in progress, so the count no longer measures the filter. To resume if small changes dominate again: send the flat `refs/darwin/wip-<id>` through the referee against the champion they were built on, and change the filter only if some pass.
- **Repeated experiments**: the agent submits ideas the referee already judged. #145 (time per move wtime/20 to wtime/15) repeats #136, rejected at -3.5 over 2,856 games, while its strategy calls it "never judged"; delta pruning went through the referee twice (#138, #143). Each repeat costs up to seven hours of referee. To resume if it continues under #32: show the agent, at submission, the past experiments whose diff or hypothesis is close to its own.

