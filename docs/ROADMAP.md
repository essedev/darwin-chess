# Roadmap

## Current state

The experiment ran 24/7 on the server from 25 November to 17 December: agent at high effort, referee, Lichess bot on the reigning champion and the public site on darwin.esse.dev. From 3 December the agent worked on a long horizon, on a workbench that persists (DECISIONS #32), and gen-29 to gen-42 came in ten days, the largest steps from an evaluation it trained itself. After 13 December nothing passed the referee: the ideas left are worth less than the SPRT resolves with the server's games per day, so on 17 December the agent was paused (DECISIONS #36). The champion, gen-42, at 2,756 ± 53 joint Elo on the Stockfish scale and about 2,220 on Lichess (the two scales do not compare, DECISIONS #35), keeps playing on Lichess, since 24 December from a smaller Linux box (DECISIONS #38), and the site stays up, its Live page read as the experiment's epilogue (DECISIONS #37). The history is in `CYCLES.md`, the open work nobody is about to do in `BACKLOG.md`.

## Milestones

- [ ] **The pause holds** (per DECISIONS #36): over a week from 25 December, the bot keeps playing gen-42 within Lichess's caps with `/api/health/bot` green (it had failed before: a game Lichess lost track of held the bot from the 21st to the 24th, and an unplugged cable from the evening of the 24th to the 25th), every game gets its review and commentary, the daily ledger copy runs, and `core` stays near one core of load. What resuming the agent would take is in `BACKLOG.md`, under "Resuming the agent".
