# Replay, analysis and training

To follow the recorded line on the board, drag the piece or select its start and end squares. Other moves are rejected. Promotions follow the saved choice. Clocks show recorded times when the PGN contains a timestamp for every move. This viewer supports standard chess only.

Run `cd frontend && node verify.mjs` using Node 24 to check local standard games against their archived final positions. The verifier opens SQLite read-only.

## Local game review

Open Replay and select **Analyze with Stockfish**. Review one completed standard game at a time. Leave the server running until the review finishes. You can return to History during analysis. Reopen the game to see progress or the cached SQLite result. Unfinished work restarts on request after a server restart.

Install Stockfish 19 from setup. For a manual installation, download [Stockfish](https://stockfishchess.org/download/) for your platform. Put the executable at `engines/stockfish` on macOS or `engines/stockfish.exe` on Windows. Alternatively set STOCKFISH_PATH to the trusted executable’s absolute path. Keep the engine folder and SQLite files out of Git. Run `python -m unittest discover -v` with the project virtual environment activated.

- The evaluation is from White's perspective. Positive favors White. M denotes mate. The white portion of the bar tracks White's advantage and flips with the board.
- The blue arrow and line show the best continuation from the displayed position, including after resignation when legal moves remain. Select **Best was** to return to the position before a move. Select the blunder count to cycle through both players' blunders.
- Stockfish uses one thread, 64 MiB hash and a target depth of 14 with a one-second limit per position. Deeper searches may change the result.
- Tempo uses a custom advantage scale, not calibrated human win odds. For White it is 100 / (1 + exp(-centipawns / 250)). Black gets the complement. Forced wins by mate score 100 for the winner and 0 for the loser. Board draws score 50.
- Loss is the decrease in the mover's advantage, floored at zero. Matching the top engine move scores Best with no loss. Otherwise losses of 20 or more points are blunders (??), 10 to under 20 mistakes (?), 5 to under 10 inaccuracies (?!), and smaller losses Good. Each side's accuracy is the mean of 100 × exp(-loss / 25) across its moves. This is independent of Chess.com's proprietary scoring.

### Visual cues and retries

Pause on a reviewed move. **Move idea** highlights one feature of the position. Red arrows show attacks, green shows support and purple shows central control. Amber marks a square to inspect or traces the move when no specific motif is detected. **Best now** shows Stockfish’s next move in blue. **Off** clears the annotations.

Choose **Retry move** to rewind one move and hide the solution. Drag a piece, select two squares or type a move such as Nf3 or g1f3. A hint reveals the starting square. The target is the saved Stockfish choice. For a different legal move, **Check my move** runs a fresh local search that may rank moves differently. Returning to the game restores the original position and leaves scores and training progress unchanged.

### Compare moves

Pause on a reviewed move and choose **Compare**. Both lines start before the selected move. The saved comparison uses Stockfish’s evaluation before the move for its first choice, and the position after the game move for the played score. These are independent searches and can disagree. When the moves match, Tempo shows one line. Scores are from White’s perspective. A positive score favors White.

Select a move card, then step through the continuation with the arrows, Home, End or a move in the line. After the first move, switch between **Show idea** and **Show reply** when available. Later positions show the next move when the line continues. Only the first move in the Played line is taken from the game. The material count shows how much the original mover has gained or lost since the starting position. It can change again at the next capture. **Return to game** or Escape restores the original move.

**Search up to 3 options** runs a separate local Stockfish MultiPV search with one thread and 64 MiB hash. It targets depth 17 within three seconds. If the played move falls outside those results, a separate search evaluates it for up to 1.5 seconds. New results show up to seven half-moves and apply only to the comparison view. They do not change stored grades, accuracy, or coaching. The saved comparison works without running Stockfish again.

### Why a move matters

Pause on a reviewed move to see up to two observations from the board. Tempo checks the first ten moves for opening habits such as development and repeated moves. It also compares square coverage, defenders, bishop diagonals, rook files, knight outposts and castling paths. Clearing the path does not guarantee that castling is legal. A change in reach counts squares along unobstructed lines and does not imply that every destination is safe.

These observations explain what changed. They cannot prove which factor determined the engine score. Expand **Why this grade?** for the grading rule. When no observation applies, Tempo shows the grade explanation directly. These notes work with AI off and are computed when opening a review, including previously analyzed games.

### Tactical explanations

Replay labels the move you made **Played**. After an inaccuracy, mistake or blunder, **Possible reply** shows what the opponent could play next, and **Alternative** shows what Stockfish preferred before the move. Expand **More about this move** for secondary tactics and positional observations.

Tempo checks for forks, pins, skewers, x-rays, discovered attacks, double checks, exposed targets, restricted escapes and mating patterns. A piece with no safe direct escape may still be saved by blocking or counterattacking. Short lines for removing a defender, overload, deflection, decoy and intermediate checks are examples from the saved engine analysis. They do not guarantee a forced win. A sacrifice is shown for moves already graded Brilliant.

### Pawn structure and king safety

Tempo compares both sides before and after a move. It highlights new passed pawns, changes to pawn islands, doubled or isolated pawns, pawn breaks, chains and flank majorities. A backward pawn candidate trails its neighbors and has an empty advance square controlled by an opposing pawn. A connected pair of passers must be on adjacent files and no more than one rank apart. A passed pawn can still be stopped by pieces.

King safety notes cover castling rights, the original pawn shield, open files, enemy pressure and safe empty escape squares near the home rank. An escape square must be clear of enemy attacks after the king vacates its current square. Shield changes and open files are observations, not verdicts. Expand **More about this move** to see secondary effects. Insights counts recurring changes that coincide with mistakes or blunders.

### Strategy and endgames

Replay shows how a proposed exchange changes material, what counterplay remains and when a piece becomes more active. A proposed recapture comes from the stored Stockfish line. Material counts use 1 for a pawn, 3 for a knight or bishop, 5 for a rook and 9 for a queen. An equal trade can still change the game’s outcome.

In endgames, look for king activity, opposition, triangulation, blockades, rooks behind passed pawns and promotion races. Push counts assume neither player interferes. A wrong-colored bishop cannot cover its rook pawn’s promotion corner. Tempo only calls that ending drawn when the defending king is already in the corner and no other pieces remain.

With just two kings and one pawn, Tempo solves the position locally for best play. It can identify a change from win to draw, a lost draw or a position where having to move hurts. These theoretical results ignore repetition and move-count claims. They supplement the original Stockfish score and never change accuracy. Other endings use board observations and engine lines.

## Insights

From Game history choose **Insights**. Select the latest 10, 25, 50 or all saved standard games. **Analyze** processes only missing reviews in the selected range, newest first, sharing the single Stockfish worker with individual reviews. Keep the server running. You can navigate away. **Stop after game** saves the current review before stopping. After a restart, select the range and run analysis again to pick up remaining games. Completed reviews stay in SQLite.

Only the active player's decisions in reviewed games count. Accuracy averages that player's per-game scores, weighted equally per game. Phase rates count mistakes plus blunders divided by the player's moves. Endgame means at most 20 combined points of non-pawn material, counting knights and bishops as 3, rooks as 5 and queens as 9. Otherwise, moves 1–10 are early and later moves are middle-game.

Patterns require mistakes or blunders in at least two distinct games. The app lists tactical and clock patterns before phase summaries. Examples show up to three distinct games with the largest evaluation losses. Click one to see the position after the error. Select **Best was** in replay to see the alternative.

Treat these as practice suggestions. A missed capture means Stockfish preferred a capture to a non-capture. A fork means one piece attacks two or more opposing non-pawns. Insights checks both suggested alternatives and possible replies, including pins, skewers and discovered attacks. An undefended piece means the best reply captures a minor or major piece with no geometric defender. These replies may differ from what the opponent played. Mate flags use the engine's reported mating lines. Time flags use the player's previous recorded clock under 30 seconds. Patterns can overlap and don't establish the cause of a loss.

## Local coaching

In **Insights**, select a range with at least one reviewed game. Ask for a drill, a comparison by color or a training priority. In **Replay**, finish a Stockfish review, pause at a move and scroll below the board to ask about that decision. The starting position is also supported. Answers stream as the model generates them. The first answer may take longer while Qwen loads.

The Insights coach receives aggregate statistics, recurring patterns and phase priorities. The Replay coach receives the move, colors, calculated attacks and captures, evaluation, alternatives and best lines. Usernames, links and PGNs are excluded from the automatic prompt. Questions and the last two exchanges are sent to local Ollama. Chat stays in the current view, outside SQLite. Switching positions or ranges, playing the replay or leaving the view clears that conversation. Use **Clear chat** to start over in place. The model can misinterpret positions. Verify suggestions on the Stockfish board.

### Runtime

In Tempo 0.12, choose **Set up Qwen3** from the setup screen or settings. Tempo recommends 4B Instruct with at least 8 GB of system RAM, 1.7B with 6–7 GB and Off for smaller or unknown memory sizes. These estimates use total RAM. Close other apps or try the smaller model if memory is tight. Ollama selects the inference device.

On Apple silicon, Windows x64 and Linux x64, setup can download a private Ollama runtime and the selected model. The runtime archive is verified against a pinned SHA-256 digest before installation. The source version also offers Qwen3 8B as a manual choice. Allow about 1.4–2.7 GB for the smaller models or 5.2 GB for 8B plus up to 1.8 GB for the runtime download and additional space for extraction. Progress for the model is shown per layer. Cancellation may leave verified software and partial model files for reuse.

Wait for the ready message, then select **Save and return** or **Continue to profile**. Automatic move explanations are a separate choice. Only one setup or coaching request runs at a time. No AI download starts on login.

Tempo uses its private runtime by default. On a machine without a private copy, set TEMPO_EXTERNAL_OLLAMA=1 before launch only if you trust the existing server on 127.0.0.1 port 11434. Keep that service running while coaching. A private runtime starts on demand with cloud features disabled and stops when Tempo quits.

For the older 0.10 beta only, install [Ollama](https://ollama.com/download) separately and run `ollama pull qwen3:4b-instruct` or `ollama pull qwen3:1.7b` before selecting the matching model.

## Automatic move explanations

Choose a move from the list or navigate to it with the controls or keyboard. For an unreviewed game, selecting a move starts a whole-game Stockfish review. If another review is active, keep the replay open while Tempo waits. On reviewed games the grade and reason appear immediately. With automatic explanations enabled, pause on the move for about half a second to start Qwen. Explanations pause during autoplay. Scroll inside the explanation for longer answers.

Tempo immediately shows board observations. Qwen selects one of up to three evidence items and writes a short coaching tip. Open **Evidence** below the tip to see its source. For a possible reply or an alternative, use **Compare** to play through the line. The local checks screen the complete tip for unsupported notation, squares, pieces, tactical terms and numbers. They cannot prove every statement. If a check fails, only Tempo’s evidence is shown. Manual chat streams separately and is not subject to these checks.

Accepted automatic explanations are saved in the local SQLite database by player, game and move. Returning to a position reuses the answer when the model tag, prompt and evidence match. Manual chat is still temporary. Use Retry if local inference fails. Stockfish and the grade remain usable without Qwen.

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
