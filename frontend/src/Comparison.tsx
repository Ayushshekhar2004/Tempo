import { useEffect, useMemo, useRef, useState } from "react";
import { Chess } from "chess.js";
import { Chessboard } from "react-chessboard";
import {
  ArrowLeft,
  ArrowDownUp,
  ChevronLeft,
  ChevronRight,
  SkipBack,
  SkipForward,
} from "lucide-react";
import { type Diagram, Caption, overlay, pathDiagram } from "./Diagram";
import { apiFetch } from "./session";

type Step = { uci: string; san: string; effect: string; material: number };
type Line = {
  diagram: Diagram;
  steps: Step[];
  cp: number | null;
  mate: number | null;
  consequence: string | null;
  idea: string | null;
  depth?: number;
  rank?: number | null;
};
export type ComparisonData = {
  lines: Line[];
  mover: string;
  contrast: string | null;
};

function evaluation(line: Line) {
  if (line.mate === 0) return "Mate";
  if (line.mate != null)
    return (line.mate < 0 ? "−M" : "+M") + Math.abs(line.mate);
  if (line.cp == null) return "—";
  return (line.cp > 0 ? "+" : "") + (line.cp / 100).toFixed(2);
}

export function Comparison({
  cached,
  fen,
  url,
  ply,
  black,
  flip,
  close,
}: {
  cached: ComparisonData;
  fen: string;
  url: string;
  ply: number;
  black: boolean;
  flip: () => void;
  close: () => void;
}) {
  const [fresh, setFresh] = useState<ComparisonData>();
  const [busy, setBusy] = useState(false);
  const [error, warn] = useState("");
  const [choice, choose] = useState(0);
  const [step, go] = useState(1);
  const request = useRef<AbortController | null>(null);
  const data = fresh ?? cached;
  const line = data.lines[choice];
  const total = line.steps.length;
  const current = line.steps[step - 1];
  const next = line.steps[step];
  const positions = useMemo(() => {
    const board = new Chess(fen);
    return [
      fen,
      ...line.steps.map(({ uci }) => {
        board.move({
          from: uci.slice(0, 2),
          to: uci.slice(2, 4),
          promotion: uci[4],
        });
        return board.fen();
      }),
    ];
  }, [line, fen]);
  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      const actions: Record<string, () => void> = {
        ArrowLeft: () => go(Math.max(0, step - 1)),
        ArrowRight: () => go(Math.min(total, step + 1)),
        Home: () => go(0),
        End: () => go(total),
        Escape: close,
      };
      if (actions[e.key]) {
        e.preventDefault();
        actions[e.key]();
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [step, total, close]);
  async function search() {
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    warn("");
    try {
      const res = await apiFetch(
        "/api/review/compare?" + new URLSearchParams({ url, ply: String(ply) }),
        { method: "POST", signal: controller.signal },
      );
      const body = await res.json();
      if (!res.ok) throw Error(body.detail || "Search unavailable.");
      choose(0);
      go(1);
      setFresh(body);
    } catch (err) {
      if (!controller.signal.aborted)
        warn(err instanceof Error ? err.message : "Search interrupted.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  const highlight = { boxShadow: "inset 0 0 0 100px #ffdf4899" };
  const [ideas, toggleIdeas] = useState(true);
  const diagram =
    step === 1 && ideas
      ? line.diagram
      : next
        ? pathDiagram(next.uci, "Next in line · " + next.san)
        : undefined;
  const drawing = overlay(diagram);
  const count = current?.material ?? 0;
  const label = (i: number, l: Line) => {
    if (!i)
      return l.rank === 1 || data.lines.length === 1
        ? "Played · Best"
        : l.rank
          ? "Played · #" + l.rank
          : "Played";
    return l.rank && l.rank > 1 ? "Option #" + l.rank : "Best";
  };
  return (
    <div className="replay compare-view">
      <section className="min-w-0">
        <div className="flex items-center justify-between h-11 text-sm">
          <button
            autoFocus
            className="flex items-center gap-1 font-semibold"
            onClick={close}
          >
            <ArrowLeft size={16} /> Return to game
          </button>
          <button aria-label="Flip board" onClick={flip}>
            <ArrowDownUp size={18} />
          </button>
        </div>
        <Chessboard
          options={{
            id: "comparison",
            position: positions[step],
            allowDragging: false,
            boardOrientation: black ? "black" : "white",
            lightSquareStyle: { backgroundColor: "#f5e9cd" },
            darkSquareStyle: { backgroundColor: "#64917b" },
            boardStyle: { borderRadius: "10px", overflow: "hidden" },
            animationDurationInMs: 140,
            squareStyles: current
              ? {
                  [current.uci.slice(0, 2)]: highlight,
                  [current.uci.slice(2, 4)]: highlight,
                  ...drawing.styles,
                }
              : drawing.styles,
            arrows: drawing.arrows,
          }}
        />
        <div className="flex gap-2 items-center justify-between min-h-9">
          {diagram && <Caption diagram={diagram} />}
          {step === 1 && next && (
            <button
              className="shrink-0 text-xs underline"
              onClick={() => toggleIdeas(!ideas)}
            >
              {ideas ? "Show reply" : "Show idea"}
            </button>
          )}
        </div>
        <div className="flex items-center justify-between py-2 text-sm">
          <button
            className="p-2"
            disabled={!step}
            aria-label="Before the move"
            onClick={() => go(0)}
          >
            <SkipBack size={18} />
          </button>
          <button
            className="p-2"
            disabled={!step}
            aria-label="Previous line move"
            onClick={() => go(step - 1)}
          >
            <ChevronLeft />
          </button>
          <span aria-live="polite" className="font-semibold">
            {step
              ? current.san + " · " + step + " / " + total
              : "Starting position"}
          </span>
          <button
            className="p-2"
            disabled={step === total}
            aria-label="Next line move"
            onClick={() => go(step + 1)}
          >
            <ChevronRight />
          </button>
          <button
            className="p-2"
            disabled={step === total}
            aria-label="End of line"
            onClick={() => go(total)}
          >
            <SkipForward size={18} />
          </button>
        </div>
      </section>
      <section className="rounded-2xl bg-white overflow-y-auto text-sm p-4 space-y-3 border border-black/5">
        <h1 className="text-2xl">Compare moves</h1>
        <p className="text-xs">
          {data.mover} to move · {fresh ? "New search" : "Saved review"} ·
          Scores from White’s perspective
        </p>
        <div className="grid grid-cols-2 gap-2">
          {data.lines.map((l, i) => (
            <button
              key={l.steps[0].uci}
              aria-pressed={choice === i}
              className={
                "rounded-xl border p-3 text-left " +
                (choice === i
                  ? "bg-[#185741] text-white"
                  : "border-[#dce6dd] bg-[#f5f8f3]")
              }
              onClick={() => {
                choose(i);
                go(1);
              }}
            >
              <span className="block text-xs">
                {label(i, l)}
                {l.depth ? " · d" + l.depth : ""}
              </span>
              <span className="flex justify-between items-baseline flex-wrap gap-1">
                <b className="text-lg">{l.steps[0].san}</b>
                <span>{evaluation(l)}</span>
              </span>
              {l.consequence && (
                <span className="mt-1 block text-xs leading-4">
                  {l.consequence}
                </span>
              )}
            </button>
          ))}
        </div>
        {data.contrast && (!choice || line.rank == null || line.rank === 1) && (
          <p className="font-semibold">{data.contrast}</p>
        )}
        <div className="flex flex-wrap gap-1">
          {line.steps.map((s, i) => (
            <button
              key={i}
              onClick={() => go(i + 1)}
              aria-current={step === i + 1 ? "step" : undefined}
              className={
                "px-2 py-1.5 font-semibold rounded-md " +
                (step === i + 1 ? "bg-[#185741] text-white" : "bg-[#eef4ed]")
              }
            >
              {s.san}
            </button>
          ))}
        </div>
        <div
          className="rounded-lg bg-[#fff7e8] p-3 space-y-1"
          aria-live="polite"
        >
          <b>
            {!step
              ? "Before the move"
              : step === 1 && !choice
                ? "Played"
                : "Stockfish line"}
          </b>
          {current && (
            <p>
              {(positions[step - 1].split(" ")[1] === "w" ? "White" : "Black") +
                " · " +
                current.san}
              {current.effect && " · " + current.effect}
            </p>
          )}
          {step === 1 && line.idea && line.mate == null && <p>{line.idea}</p>}
          <p className="text-xs">
            Material change for {data.mover} so far{" "}
            <b>
              {count > 0 ? "+" : ""}
              {count}
            </b>
          </p>
        </div>
        <p className="text-xs">
          Scores estimate the first move. Continuations are hypothetical and may
          stop before a recapture.
        </p>
        {fresh ? (
          <button
            className="underline"
            onClick={() => {
              choose(0);
              go(1);
              setFresh(undefined);
            }}
          >
            Restore saved comparison
          </button>
        ) : (
          <button
            className="rounded-lg border w-full p-2 font-semibold"
            disabled={busy}
            onClick={search}
          >
            {busy ? "Searching with Stockfish…" : "Search up to 3 options"}
          </button>
        )}
        {error && (
          <p role="alert" className="text-red-800">
            {error}
          </p>
        )}
      </section>
    </div>
  );
}
