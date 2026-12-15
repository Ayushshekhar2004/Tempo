# Replay, analysis and training

To follow the recorded line on the board, drag the piece or select its start and end squares. Other moves are rejected. Promotions follow the saved choice. Clocks show recorded times when the PGN contains a timestamp for every move. This viewer supports standard chess only.

Run `cd frontend && node verify.mjs` using Node 24 to check local standard games against their archived final positions. The verifier opens SQLite read-only.

## Local game review

Open Replay and select **Analyze with Stockfish**. Review one completed standard game at a time. Leave the server running until the review finishes. You can return to History during analysis. Reopen the game to see progress or the cached SQLite result. Unfinished work restarts on request after a server restart.

Install Stockfish 19 from setup. For a manual installation, download [Stockfish](https://stockfishchess.org/download/) for your platform. Put the executable at `engines/stockfish` on macOS or `engines/stockfish.exe` on Windows. Alternatively set STOCKFISH_PATH to the executable or put it on PATH. Keep the engine folder and SQLite files out of Git. Run `python -m unittest discover -v` with the project virtual environment activated.

- The evaluation is from White's perspective. Positive favors White. M denotes mate. The white portion of the bar tracks White's advantage and flips with the board.
- The blue arrow and line show the best continuation from the displayed position, including after resignation when legal moves remain. Select **Best was** to return to the position before a move. Select the blunder count to cycle through both players' blunders.
- Stockfish uses one thread, 64 MiB hash and a target depth of 14 with a one-second limit per position. Deeper searches may change the result.
- Tempo uses a custom advantage scale, not calibrated human win odds. For White it is 100 / (1 + exp(-centipawns / 250)). Black gets the complement. Forced wins by mate score 100 for the winner and 0 for the loser. Board draws score 50.
- Loss is the decrease in the mover's advantage, floored at zero. Matching the top engine move scores Best with no loss. Otherwise losses of 20 or more points are blunders (??), 10 to under 20 mistakes (?), 5 to under 10 inaccuracies (?!), and smaller losses Good. Each side's accuracy is the mean of 100 × exp(-loss / 25) across its moves. This is independent of Chess.com's proprietary scoring.

## Insights

From Game history choose **Insights**. Select the latest 10, 25, 50 or all saved standard games. **Analyze** processes only missing reviews in the selected range, newest first, sharing the single Stockfish worker with individual reviews. Keep the server running. You can navigate away. **Stop after game** saves the current review before stopping. After a restart, select the range and run analysis again to pick up remaining games. Completed reviews stay in SQLite.

Only the active player's decisions in reviewed games count. Accuracy averages that player's per-game scores, weighted equally per game. Phase rates count mistakes plus blunders divided by the player's moves. Endgame means at most 20 combined points of non-pawn material, counting knights and bishops as 3, rooks as 5 and queens as 9. Otherwise, moves 1–10 are early and later moves are middle-game.

Patterns require mistakes or blunders in at least two distinct games. The app lists tactical and clock patterns before phase summaries. Examples show up to three distinct games with the largest evaluation losses. Click one to see the position after the error. Select **Best was** in replay to see the alternative.

Treat these as practice suggestions. A missed capture means Stockfish preferred a capture to a non-capture. A fork means the best reply moves a knight to attack at least two kings, queens or rooks. An undefended piece means the best reply captures a minor or major piece with no geometric defender. These replies may differ from what the opponent played. Mate flags use the engine's reported mating lines. Time flags use the player's previous recorded clock under 30 seconds. Patterns can overlap and don't establish the cause of a loss.

## Local coaching

In **Insights**, select a range with at least one reviewed game. Ask for a drill, a comparison by color or a training priority. In **Replay**, finish a Stockfish review, pause at a move and scroll below the board to ask about that decision. The starting position is also supported. Answers stream as the model generates them. The first answer may take longer while Qwen loads.

The Insights coach receives aggregate statistics, recurring patterns and phase priorities. The Replay coach receives the move, colors, calculated attacks and captures, evaluation, alternatives and best lines. Usernames, links and PGNs are excluded from the automatic prompt. Questions and the last two exchanges are sent to local Ollama. Chat stays in the current view, outside SQLite. Switching positions or ranges, playing the replay or leaving the view clears that conversation. Use **Clear chat** to start over in place. The model can misinterpret positions. Verify suggestions on the Stockfish board.

### Runtime

For legacy portable installations with a managed runtime, Tempo uses the project copy of the Ollama CLI in `engines/ollama/` and models in `models/`. These folders are ignored by Git. Tempo starts its loopback server on demand on a private local port. If model loading fails, Tempo retries once using CPU inference. Cloud features are disabled on this instance. It uses Qwen3 4B Instruct, a 4096-token context, one answer at a time and a two-minute model idle timeout. Stop the Tempo launcher with Control+C to close its managed Ollama server.

On a fresh Mac or Windows checkout without the bundled CLI, install [Ollama](https://ollama.com/download), start it on its default local port 11434 and run the following once.

```sh
ollama pull qwen3:4b-instruct
```

Tempo can use that server without taking over its lifecycle. Stockfish analysis, history and replay remain available if Ollama is offline.

## Automatic move explanations

Choose a move from the list or navigate to it with the controls or keyboard. For an unreviewed game, selecting a move starts a whole-game Stockfish review. If another review is active, keep the replay open while Tempo waits. On reviewed games the grade and reason appear immediately. With automatic explanations enabled, pause on the move for about half a second to start Qwen. Explanations pause during autoplay. Scroll inside the explanation for longer answers.

Automatic explanations are saved in the local SQLite database by player, game and move. Returning to a position reuses the answer when the model tag, prompt and evidence match. Manual chat is still temporary. Use Retry if local inference fails. Stockfish and the grade remain usable without Qwen.

These labels are Tempo heuristics. They use the existing review and preserve accuracy, mistake counts and blunder navigation.

| Label | Condition |
|---|---|
| Miss × | An error drops a forced mate to below 80 advantage points without a remaining mate, or drops a score of at least 80 to 40–60. Original severity is displayed alongside it. |
| Brilliant !! | Stockfish’s first choice sacrifices a piece. Its suggested reply takes the moved piece, the side remains down at least two material points relative to the initial balance after its next engine move, and its advantage score stays at 45 or above. |
| Book ▤ | A non-error follows an exact opening sequence or prefix in the local [Lichess opening database](https://github.com/lichess-org/chess-openings), distributed under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Move-order transpositions can be missed. |
| Great ! | Outside the book, the first engine choice gives check or captures after the opponent loses at least ten advantage points and the mover retains at least 45. |
| Excellent ✓✓ | A non-top choice outside the book loses at most two points. |

Best, Good, Inaccuracy, Mistake and Blunder retain the meanings described above when no special label applies. The scale estimates position quality and does not measure how difficult a move was to find.

## Training

Open **Training** from Game history. Use **Generate** when more reviewed games are available. Only your own mistakes and blunders from completed standard games are considered. Generation saves each checked game separately and skips positions already in the library. Stopping finishes the current game. Stockfish handles one review or generation job at a time.

Each exercise asks for one best move. Stockfish compares two candidate lines at a target depth of 16, with a 1.5 second budget per position. The original review and second search must agree on the top move. Its advantage must reach 40 on Tempo’s 100-point scale and exceed the runner-up by at least 10. This filters ambiguous positions but cannot guarantee a unique winning move at every search depth.

Click or drag to solve. The first legal move counts. A hint identifies the starting square. After answering, step through the engine line, compare your original choice or reopen the full replay. A solution line is a suggested continuation. Your recorded game remains unchanged.

The rolling seven-day plan assigns up to five positions per day, prioritizing due reviews and frequent themes while mixing in other themes. It changes as attempts are recorded. Extra practice is available when more positions are ready. A miss, reveal or assisted solve resets the interval to one day. Consecutive unaided solves return after 2, 4, 7, 14 and then 30 days. Review dates use the computer’s calendar. Attempts and puzzle data stay in SQLite and are scoped to the active player.
