# Roadmap

## Current state

The experiment has been running 24/7 on the server since 25 November: agent at high effort, referee, Lichess bot on the reigning champion and the public site on darwin.esse.dev. On 3 December the champion is gen-28, 2,368 ± 38 joint Elo, but the ladder alone has measured about 2,300 since gen-24: the self-play gains have stopped showing outside. From 3 December the agent works on a long horizon, on a workbench that persists (DECISIONS #32). On 10 December gen-40 stands at 2,698 ± 50 joint Elo, 2,660 from the ladder alone, and about 2,100 on Lichess: the two scales do not compare (DECISIONS #35). The history is in `CYCLES.md`, the open work nobody is about to do in `BACKLOG.md`.

## Milestones

- [ ] **The long horizon on trial** (per DECISIONS #32): the rewrite under the new setup is done (reflections #387 and before). Judge over the next reflections: whether the agent picks a piece of work of days and keeps its plan in `/memory`, whether its jobs grow past local matches, whether the workbench piles up rejected changes it never drops, and whether the ladder alone, not only the joint Elo, moves again.
- [ ] **Tuning the server**: a one-hour load test to tune cores and parallel games (the Air has no fan). The referee is the bottleneck, not the budget: 3 games in parallel keep about 3 of the 10 cores busy (engines think one at a time), about 420 games an hour, three verdicts a day. Candidate: 5 games in parallel, measured on games per hour and on each engine's nodes per second over time, now that a job may take 4 cores too.
- [ ] **M6 Opening book**: a book filtered by Stockfish instead of the random one the referee generates (per DECISIONS #10). The anchor ladder is already done.
