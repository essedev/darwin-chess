# Roadmap

## Current state

The experiment ran 24/7 on the server from 25 November to 17 December: agent at high effort, referee, Lichess bot on the reigning champion and the public site on darwin.esse.dev. From 3 December the agent worked on a long horizon, on a workbench that persists (DECISIONS #32), and gen-29 to gen-42 came in ten days, the largest steps from an evaluation it trained itself. After 13 December nothing passed the referee: the ideas left are worth less than the SPRT resolves with the server's games per day, so on 17 December the agent was paused (DECISIONS #36). The champion, gen-42, at 2,756 ± 53 joint Elo on the Stockfish scale and about 2,220 on Lichess (the two scales do not compare, DECISIONS #35), keeps playing on Lichess, and the site stays up. The history is in `CYCLES.md`, the open work nobody is about to do in `BACKLOG.md`.

## Milestones

- [ ] **Tuning the server**: a one-hour load test to tune cores and parallel games (the Air has no fan). The referee is the bottleneck, not the budget: 3 games in parallel keep about 3 of the 10 cores busy (engines think one at a time), about 420 games an hour, three verdicts a day. Candidate: 5 games in parallel, measured on games per hour and on each engine's nodes per second over time, with a job's 4 cores counted in. More games an hour is one of the things resuming the agent would need (DECISIONS #36).
- [ ] **M6 Opening book**: a book filtered by Stockfish instead of the random one the referee generates (per DECISIONS #10). The anchor ladder is already done.
