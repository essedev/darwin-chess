# Backlog

Open work nobody is about to do, by area, in no order. What is planned next is in `ROADMAP.md`.

## Referee

- **Stale candidates**: from gen-8 to gen-15, 6 of 17 iterations ended `stale`: the agent prepared its candidate while another was on trial, and the change no longer applied on top of the new champion. In the 19 iterations after experiment 42 none did, while 7 were rejected. To resume if it comes back: read the conflicts of experiments 27, 30, 32, 35, 38 and 42 (real overlaps on the same code, or a reapplication stricter than it needs to be) before choosing a remedy.
- **Joint Elo fit** (per DECISIONS #29): the evidence fits the logistic model with more spread than it assumes (chi-square 33 over 19 degrees of freedom on 26 November). Recheck as the chain grows; if the misfit grows, consider discounting the self-play gains or weighing the matches by their pentanomial variance.

## Agent

- **Abandoned sessions are the agent's own filter**: by 30 November 25 of 92 iterations ended without a submission, and none hit a limit (longest 33 of 40 minutes, at most 25 of 80 tool calls). Almost all end the same way: the agent plays its own local match with `/memory/match.py` (110-320 games, about ±20 Elo of error) and drops the change below a +30 Elo bar it set itself. The filter cannot promote anything, so it does not touch trust in the verdicts, and it saves referee CPU, the bottleneck: many of the drops were clear losses (the 100-ply draw rule at about -50, king danger, the Texel eval). The open question is the flat ones (#88 at +9, #95 at +8, mobility at +1) while recent champions were promoted at +17 to +37: with that error a true +10 change clears +30 about one time in six. To resume: send the flat `refs/darwin/wip-<id>` through the referee against the champion they were built on, and change the filter only if some of them pass. If they do, the likely remedy is a cheap first stage inside the referee (few games, wide SPRT bounds) and a prompt that asks to submit anything not clearly losing; lowering the bar in the prompt alone would send flat candidates to full matches of 3,000 games.
