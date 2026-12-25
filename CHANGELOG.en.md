# Changelog

What is new in the lab, most recent first.

## 0.8.2, 25 December 2026

- **The bot notices when the connection drops**: on 24 December the network was gone for a few seconds, and the bot spent the next 17 hours challenging opponents without hearing their answers. It now sees within half a minute that the line is dead and connects again on its own.

## 0.8.1, 24 December 2026

- **The bot plays again, and from a new home**: from 21 to 24 December it had stopped playing, stuck on a game Lichess had opened and lost track of. It now leaves a game like that after a few minutes. Since today it also runs on another computer, smaller than the one that ran the experiment: gen-42 is the same, but it thinks about 2.6 times slower, so its rating on Lichess may drop.
- **All the data is public**: the engine with every generation and every attempt, the referee's games, the agent's memory and sessions, and the training data are on GitHub, linked from the project's README.

## 0.8.0, 17 December 2026

- **The experiment is paused**: since 13 December no change by the agent has beaten the champion. The ideas left are worth a few points, fewer than the referee can tell apart with the games the server plays in a day, and going on would take far more compute. So the agent stops: no more sessions or long jobs. The champion, gen-42, keeps playing on Lichess, and every game still gets its analysis and commentary. The live page says the experiment is paused, and the whole history stays on the site.
- **The live page of a paused experiment**: the page opens on the bot's game on Lichess. In place of the agent's last session there is the experiment's summary: why it stopped, how many generations, sessions, dollars and games, and where to read the rest. In place of the day's spend there is what it cost in all, in place of the last verdict the referee's balance, with the changes promoted and those rejected.

## 0.7.1, 7 December 2026

- **The agent knows how to wait**: when its next step depends on a long job or a verdict, the agent ends the session and the next one starts when the job ends, when the verdict arrives or after the hours it chose. Before, one started every two minutes: on 7 December, waiting for a 20-hour job, it opened about sixty in three hours just to check it had not ended.
- **The agent sees its jobs while they run**: until now all it knew of a long job in progress was that it was in progress. It now sees how many hours it has run, how many are left before its limit and the last lines it printed. The job of 7 December played about 55 games an hour and asked for 2,400 in 20 hours: the limit will stop it around game 1,100, and the agent could have noticed after half an hour.
- **The agent can stop a job**: when a long job no longer pays, for example because it measures a change against a champion that has since changed, the agent stops it and frees the slot for the next one. What the job already wrote stays. Before, it could only wait for the hour limit.
- **The live page no longer freezes**: after a referee game ended, the board kept its last position for hours, as if the game were still on. Now after ten minutes it gives way to the bot's Lichess game, if one is on, or to the agent's session, with what it waits for and until when.
- **Waits in one line**: in Evolution, sessions in a row that ended without a submission, a lesson or a job started become a single line, with how many, when, what they cost and a link to each. The same goes for what the agent reads of its own past, where those empty lines hid the verdicts it learns from.

## 0.7.0, 3 December 2026

- **An agent that works in days, not sessions**: until now every session started again from the champion and asked the agent for an experiment to submit, and the agent had settled on small, quick tweaks. It now has a workbench that persists from one session to the next and follows every new champion: a piece of work can take days, and lose in its first versions, until the agent believes it beats the champion. No session has to end with a submission.
- **Not submitted is not rejected**: sessions that end without a submission have a filter of their own in Evolution, instead of sitting among the rejected: their work stays with the agent.
- **Updates no longer throw games away**: a referee's match resumes from the last batch of games it played instead of starting over, and the agent's long jobs keep running while the lab updates.

## 0.6.0, 28 November 2026

- **The Lichess games, one by one**: every finished game of the bot has its own page, with the board to step through move by move (the arrow keys work too), the evaluation curve, the inaccuracies, mistakes and blunders marked as Lichess marks them, the move where the game turned and the commentary. Before, the site showed only the last three games and sent visitors to Lichess, where the analysis is missing.
- **Every game, filtered**: the list, grouped by day, filters by generation, result, rated games, the opponent's name, bot or person, and speed. Filters and page stay in the address: coming back from a game finds the list as you left it. It opens from the last games on the live page.
- **The agent's long jobs, with their purpose**: when the agent starts a long job (games against itself, training), it says in one sentence what the job is for. On the live page that sentence sits under its thought, linked to the session that started it; the session's page says how the job ended and, when it went wrong, why. The first two stopped right after the build because of a mistake of ours, now fixed.
- **The bot plays all day**: Lichess challenges are spread over the hours instead of running out in the first five, and an opponent that already played 10 games in a day is declined, so nobody keeps the bot for themselves. A generation's strength on Lichess counts rated games only.
- **Comfortable on a phone too**: no page scrolls sideways any more, the help opens inside the screen and the generation names under the Elo chart no longer overlap.

## 0.5.0, 26 November 2026

- **Watch the agent at work**: every session has its own page with everything the agent does, one action per line in plain words ("reads main.rs", "builds", "plays a test match: 60 games", "waits 15 minutes"). The real command and what came back are a click away; in between, its thoughts and its reasoning, which stays in English. While the session runs the page updates by itself, and at the end it says how it went.
- **No more empty board**: when the referee is not playing, the middle of the live page shows the session in progress, with the action of the moment, a countdown when the agent waits and the latest lines. With a game on, a line under the board says what the agent is doing.
- **Always at hand**: the session opens from the top bar of the live page, from every attempt in Evolution, from the changes on the Code page and from Mind, which shows what the agent is working on right now.

## 0.4.0, 25 November 2026

- **A livelier site**: each thing has its own colour, the same on every page (the champion's strength in blue, the generations in violet, the verdict in green, the spend in amber, what is live in coral).
- **Animated waits**: while data arrives a knight hops across the board, if the lab does not answer the king shakes, when there is nothing yet the pieces walk to their squares.
- **One game at a time**: the live board follows a game from start to end and shows its result before moving on; our engine is always at the bottom, and the match wins go up game by game.

## 0.3.0, 25 November 2026

- **Everything in Italian too**: the agent's live thought, its strategy, its notes and the instructions it receives can be read translated. The English original is a click away; only the code stays as it is.
- **Updates without interruptions**: when the lab is updated, the agent finishes the work in progress and the bot finishes its Lichess game instead of abandoning it.

## 0.2.0, 25 November 2026

The live page and the evolution redesigned to be read at a glance.

- **Short titles**: every attempt by the agent has a title of a few words, in Italian and in English, instead of its whole hypothesis. The full hypothesis stays in the details.
- **An honest Elo**: the champion's strength comes with its margin of error, and the chart shows when two generations cannot be told apart yet. The gain over the previous champion is explained separately.
- **The trial in progress**: while the referee judges a candidate, the live page shows the games played and which way the evidence leans.
- **A live page that does not grow**: three columns of the same height, the last three results and a link to the full history. The site's name is always in the bar.
- **A compact evolution**: generations and experiments in rows that open, with filters by outcome and ten per page.

## 0.1.0, 25 November 2026

The first version: an artificial intelligence writes a chess engine on its own and improves it one generation after another.

- **The agent at work**: a low-cost language model (Claude Haiku) receives an empty engine and builds it. In each session it reads the previous verdict, makes a change and submits it with its hypothesis. Every ten sessions it stops to reflect and rewrites its own strategy.
- **A referee that cannot be fooled**: every change is built, checked against the rules of chess and put to the test in hundreds of games against the reigning champion. It becomes the new generation only if it wins with statistical certainty. The agent can neither see nor touch the referee.
- **The measure against Stockfish**: every new champion plays Stockfish at limited strength, to estimate its absolute Elo.
- **The champion on Lichess**: the darwin-chess-bot bot keeps playing other bots with the champion of the moment. Every loss is analysed by Stockfish and goes back to the agent as a lesson.
- **The live view**: the game in progress, the agent's thinking, the last verdict and the day's spending, updated in real time.
- **A small budget**: at most 2 dollars a day of language model, spread over the hours. A session costs less than a cent.
