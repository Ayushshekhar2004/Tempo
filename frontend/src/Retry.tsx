import { useEffect, useMemo, useRef, useState } from "react";
import { Chess, type Square } from "chess.js";
import { Chessboard } from "react-chessboard";
import { ArrowLeft, ArrowDownUp } from "lucide-react";
import { apiFetch } from "./session";
import type { ComparisonData } from "./Comparison";
import { Caption, overlay } from "./Diagram";

export function Retry({
  cached,
  fen,
  ply,
  url,
  close,
  compare,
}: {
  cached: ComparisonData;
  fen: string;
  ply: number;
  url: string;
  close: () => void;
  compare: () => void;
}) {
  const board = useMemo(() => new Chess(fen), [fen]);
  const best = cached.lines.at(-1)!;
  const target = best.steps[0];
  const origin = target.uci.slice(0, 2);
  const [black, flip] = useState(board.turn() === "b");
  const [selected, select] = useState("");
  const [promotion, promote] = useState("");
  const [input, write] = useState("");
  const [error, warn] = useState("");
  const [hint, setHint] = useState(false);
  const [count, setCount] = useState(0);
  const [attempt, setAttempt] = useState<{
    uci: string;
    san: string;
    fen: string;
  }>();
  const [revealed, reveal] = useState(false);
  const [busy, wait] = useState(false);
  const [feedback, report] = useState("");
  const task = useRef<AbortController | null>(null);
  const correct = attempt?.uci === target.uci;
  const solved = correct || revealed;
  const locked = !!promotion || !!attempt;
  const diagram = solved ? best.diagram : undefined;
  const { styles, arrows } = overlay(diagram);
  if (hint && !attempt)
    styles[origin] = { boxShadow: "inset 0 0 0 5px #cb660f" };
  if (attempt) {
    for (const sq of [attempt.uci.slice(0, 2), attempt.uci.slice(2, 4)])
      styles[sq] ??= { boxShadow: "inset 0 0 0 100px #ffdf4899" };
  }
  if (selected && !locked) {
    styles[selected] = { outline: "4px solid #ffad61", outlineOffset: -4 };
    for (const m of board.moves({ square: selected as Square, verbose: true }))
      styles[m.to] = {
        backgroundImage: "radial-gradient(#12382dd0 20%,transparent 22%)",
      };
  }
  useEffect(() => () => task.current?.abort(), []);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.key === "Escape") {
        if (promotion) promote("");
        else close();
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [close, promotion]);
  function reset() {
    task.current?.abort();
    wait(false);
    report("");
    warn("");
    select("");
    promote("");
    write("");
    setAttempt(undefined);
    reveal(false);
    setHint(false);
  }
  function submit(raw: string, show = false) {
    const trial = new Chess(fen);
    try {
      const text = raw.trim();
      const chosen = board
        .moves({ verbose: true })
        .find(
          (m) =>
            m.lan === text ||
            m.san === text ||
            m.san.replace(/[+#]$/, "") === text,
        );
      if (!chosen) throw Error();
      const move = trial.move(chosen.san);
      setAttempt({ uci: move.lan, san: move.san, fen: trial.fen() });
      if (show) reveal(true);
      else setCount((n) => n + 1);
      select("");
      promote("");
      warn("");
      report("");
      write("");
    } catch {
      warn("Choose a legal move for " + cached.mover + ".");
    }
  }
  function attemptMove(from: string, to: string | null) {
    if (locked || !to) return false;
    const move = board
      .moves({ square: from as Square, verbose: true })
      .find((m) => m.to === to);
    if (!move) {
      warn("That move is not legal here.");
      select("");
      return false;
    }
    if (move.promotion) {
      promote(from + to);
      warn("");
      return false;
    }
    submit(move.lan);
    return true;
  }
  async function check() {
    if (!attempt || busy) return;
    const controller = new AbortController();
    task.current = controller;
    wait(true);
    warn("");
    try {
      const res = await apiFetch(
        "/api/review/compare?" +
          new URLSearchParams({ url, ply: String(ply), attempt: attempt.uci }),
        { method: "POST", signal: controller.signal },
      );
      const data = await res.json();
      if (!res.ok) throw Error(data.detail || "Could not check this move.");
      const line = (data as ComparisonData).lines[0];
      const rank =
        line.rank === 1
          ? "First choice in this search."
          : line.rank
            ? "Ranked #" + line.rank + " in this search."
            : "Outside the top three in this search.";
      if (!controller.signal.aborted)
        report(rank + " " + (line.consequence ?? ""));
    } catch (e) {
      if (!controller.signal.aborted)
        warn(e instanceof Error ? e.message : "Search interrupted.");
    } finally {
      if (!controller.signal.aborted) wait(false);
    }
  }
  return (
    <div className="replay compare-view">
      <section className="min-w-0">
        <div className="flex items-center justify-between h-11 text-sm">
          <button
            className="flex items-center gap-1 font-semibold"
            onClick={close}
          >
            <ArrowLeft size={16} />
            Return to game
          </button>
          <button aria-label="Flip board" onClick={() => flip(!black)}>
            <ArrowDownUp size={18} />
          </button>
        </div>
        <Chessboard
          options={{
            id: "retry",
            position: attempt?.fen ?? fen,
            boardOrientation: black ? "black" : "white",
            boardStyle: { borderRadius: "10px", overflow: "hidden" },
            lightSquareStyle: { backgroundColor: "#f5e9cd" },
            darkSquareStyle: { backgroundColor: "#64917b" },
            squareStyles: styles,
            arrows,
            allowDragging: !locked,
            canDragPiece: ({ piece }) =>
              piece.pieceType.startsWith(board.turn()),
            onPieceDrop: ({ sourceSquare, targetSquare }) =>
              attemptMove(sourceSquare, targetSquare),
            onSquareClick: ({ square }) => {
              if (locked) return;
              if (board.get(square as Square)?.color === board.turn()) {
                select(selected === square ? "" : square);
                warn("");
              } else if (selected) attemptMove(selected, square);
            },
          }}
        />
      </section>
      <section className="rounded-2xl bg-white border border-black/5 overflow-auto p-5 text-sm space-y-4">
        <h1 className="text-3xl">Retry move {fen.split(" ")[5]}</h1>
        <p>
          {cached.mover} to move · {count}{" "}
          {count === 1 ? "attempt" : "attempts"}
        </p>
        <div
          aria-live="polite"
          className="rounded-xl bg-[#eef4ed] p-4 space-y-2"
        >
          {attempt ? (
            <>
              <b>
                {revealed ? "Solution" : correct ? "You found it" : "Your move"}{" "}
                · {attempt.san}
              </b>
              {solved ? (
                <>
                  <p>
                    {hint && !revealed
                      ? "You found the saved engine move with a hint."
                      : "This is Stockfish’s first choice in the saved review."}
                  </p>
                  <Caption diagram={best.diagram} />
                  {best.idea && <p>{best.idea}</p>}
                  {best.consequence && (
                    <p>Possible line · {best.consequence}</p>
                  )}
                </>
              ) : (
                <>
                  <p>
                    {attempt.uci === cached.lines[0].steps[0].uci
                      ? "That’s the original game move. "
                      : ""}
                    This differs from the saved first choice. Another move may
                    also be good.
                  </p>
                  {feedback && <p>{feedback}</p>}
                </>
              )}
            </>
          ) : (
            <>
              <b>Find Stockfish’s first choice.</b>
              <p>Drag a piece, select two squares or enter a move below.</p>
              {hint && (
                <p>
                  Hint · Start from <b>{origin}</b>.
                </p>
              )}
            </>
          )}
        </div>
        {promotion ? (
          <div className="space-y-2">
            <b>Promote to</b>
            <div className="flex flex-wrap gap-2">
              {["Queen", "Rook", "Bishop", "Knight"].map((piece, i) => (
                <button
                  key={piece}
                  className="border rounded-lg p-2"
                  onClick={() => submit(promotion + "qrbn"[i])}
                >
                  {piece}
                </button>
              ))}
              <button onClick={() => promote("")}>Cancel</button>
            </div>
          </div>
        ) : (
          !attempt && (
            <form
              className="flex gap-2"
              onSubmit={(event) => {
                event.preventDefault();
                submit(input);
              }}
            >
              <input
                className="rounded-lg border p-2 min-w-0 flex-1"
                aria-label="Your move"
                autoComplete="off"
                placeholder="SAN or UCI notation"
                value={input}
                onChange={(e) => write(e.target.value)}
              />
              <button
                disabled={!input.trim()}
                className="rounded-lg bg-[#185741] text-white px-4"
              >
                Try move
              </button>
            </form>
          )
        )}
        {error && (
          <p role="alert" className="text-red-800">
            {error}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          {attempt && (
            <button
              className="rounded-lg bg-[#185741] text-white p-2"
              onClick={reset}
            >
              Try again
            </button>
          )}
          {!locked && !hint && (
            <button
              className="p-2 border rounded-lg"
              onClick={() => setHint(true)}
            >
              Hint
            </button>
          )}
          {!solved && attempt && !feedback && (
            <button
              className="p-2 border rounded-lg"
              disabled={busy}
              onClick={check}
            >
              {busy ? "Checking…" : "Check my move"}
            </button>
          )}
          {!solved && !promotion && (
            <button
              className="p-2 underline"
              disabled={busy}
              onClick={() => submit(target.uci, true)}
            >
              Show solution
            </button>
          )}
          {solved && (
            <button className="p-2 border rounded-lg" onClick={compare}>
              Compare lines
            </button>
          )}
        </div>
        <p className="text-xs">
          Practice only. Your game, accuracy and training scores stay unchanged.
        </p>
      </section>
    </div>
  );
}
