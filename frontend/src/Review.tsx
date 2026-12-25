import type { ComparisonData } from "./Comparison";
import { apiFetch } from "./session";
import { useState, useEffect } from "react";

type Position = {
  cp: number | null;
  mate: number | null;
  white: number;
  best: string | null;
  arrow: string | null;
  line: string;
};
export type Tactic = {
  kind: string;
  source: "Played" | "Reply" | "Alternative";
  text: string;
};
export type StructureNote = {
  kind: string;
  side: "white" | "black";
  text: string;
};
type Grade = {
  comparison: ComparisonData | null;
  strategy: StructureNote[];
  structure: StructureNote[];
  tactics: Tactic[];
  label: string;
  reason: string;
  ideas: string[];
  severity: string;
  loss: number;
  accuracy: number;
};
type Report = {
  positions: Position[];
  grades: Grade[];
  accuracy: { white: number | null; black: number | null };
  engine: string;
  depth: number;
};
type State = {
  status: "idle" | "waiting" | "running" | "ready" | "failed";
  done?: number;
  report?: Report;
};

export function useReview(url: string, auto: boolean) {
  const [state, set] = useState<State>();
  const [error, warn] = useState("");
  const [request, start] = useState(0);
  useEffect(() => {
    let closed = false,
      timer: number;
    async function check(post: boolean) {
      try {
        const response = await apiFetch(
          "/api/review?url=" + encodeURIComponent(url),
          { method: post ? "POST" : "GET" },
        );
        const data = await response.json();
        if (closed) return;
        if (post && response.status === 409) {
          set({ status: "waiting" });
          timer = window.setTimeout(() => check(true), 2500);
          return;
        }
        if (!response.ok) {
          warn(data.detail || "Review unavailable.");
          set({ status: "idle" });
          return;
        }
        set(data);
        if (data.status === "running")
          timer = window.setTimeout(() => check(false), 750);
        if (data.status === "failed")
          warn("Review failed. Check the engine and retry.");
      } catch {
        if (!closed) {
          warn("Cannot reach Tempo.");
          set({ status: "idle" });
        }
      }
    }
    check(request > 0);
    return () => {
      closed = true;
      clearTimeout(timer);
    };
  }, [url, request]);
  useEffect(() => {
    if (!auto || state?.status !== "idle" || error) return;
    const timer = window.setTimeout(() => {
      set({ status: "running" });
      start((n) => n + 1);
    }, 420);
    return () => clearTimeout(timer);
  }, [auto, state, error]);
  return {
    state,
    error,
    run: () => {
      warn("");
      set({ status: "running" });
      start((n) => n + 1);
    },
  };
}

function score(p: Position) {
  if (p.cp === null)
    return (p.white === 100 ? "+" : "−") + "M" + Math.abs(p.mate!);
  return (p.cp > 0 ? "+" : "") + (p.cp / 100).toFixed(2);
}
export function EvalBar({
  position,
  black,
}: {
  position: Position;
  black: boolean;
}) {
  return (
    <div
      className="relative rounded-md w-5 shrink-0 overflow-hidden bg-[#21342f] border border-black/15"
      role="img"
      aria-label={"White evaluation " + score(position)}
    >
      <div
        className="absolute w-full bg-white transition-[height]"
        style={{ height: position.white + "%", [black ? "top" : "bottom"]: 0 }}
      />
    </div>
  );
}
export function ReviewPanel({
  review,
  ply,
  total,
  san,
  compare,
  retry,
  go,
}: {
  review: ReturnType<typeof useReview>;
  ply: number;
  total: number;
  san?: string;
  compare?: () => void;
  retry?: () => void;
  go: (n: number) => void;
}) {
  const { state, error, run } = review;
  const report = state?.report;
  if (!report)
    return (
      <div className="px-4 pb-3 text-sm">
        {error && (
          <p role="alert" className="text-red-800">
            {error}
          </p>
        )}
        <button
          disabled={
            !state || state.status === "running" || state.status === "waiting"
          }
          onClick={run}
          className="bg-[#185741] text-white py-2 rounded-lg w-full font-semibold"
        >
          {state?.status === "waiting"
            ? "Waiting for Stockfish…"
            : state?.status === "running"
              ? "Analyzing · " + (state.done ?? 0) + " / " + total
              : "Analyze with Stockfish"}
        </button>
      </div>
    );
  const p = report.positions[ply],
    grade = report.grades[ply - 1],
    before = report.positions[ply - 1];
  const blunders = report.grades.flatMap((m, i) =>
    m.severity === "Blunder" ? [i + 1] : [],
  );
  return (
    <div className="px-4 pb-3 text-sm space-y-1">
      <div className="flex justify-between items-center text-xs">
        <span>
          {report.engine} · White eval <b>{score(p)}</b>
        </span>
        <button
          className="text-red-800 font-semibold"
          title="Jump to next blunder"
          disabled={!blunders.length}
          onClick={() => go(blunders.find((n) => n > ply) ?? blunders[0])}
        >
          {blunders.length} blunder{blunders.length === 1 ? "" : "s"}{" "}
          {blunders.length ? "→" : ""}
        </button>
      </div>
      {grade && (
        <div>
          <b className={grade.label === "Blunder" ? "text-red-700" : ""}>
            {san} · {grade.label}
            {grade.label === "Miss" ? " (" + grade.severity + ")" : ""}
          </b>
          {before.best && before.best !== san && (
            <button
              className="underline ml-2"
              title="See the position before this move"
              onClick={() => go(ply - 1)}
            >
              Best was {before.best}
            </button>
          )}
          {retry && grade.comparison && (
            <button
              className="ml-2 rounded-md border border-[#185741] px-2 py-1 text-xs font-semibold"
              onClick={retry}
            >
              Retry move
            </button>
          )}
          {compare && grade.comparison && (
            <button
              className="ml-2 rounded-md bg-[#185741] text-white px-2 py-1 text-xs font-semibold"
              onClick={compare}
            >
              Compare
            </button>
          )}
        </div>
      )}
      <div className="rounded-lg bg-[#eef4ed] px-2 py-1.5 text-xs leading-5">
        {p.best ? (
          <>
            <b>Best now · </b>
            {p.line}
          </>
        ) : (
          "Game over"
        )}
      </div>
    </div>
  );
}

export function Badge({ mark }: { mark?: Grade }) {
  if (!mark) return null;
  const symbol: Record<string, string> = {
    Blunder: "??",
    Mistake: "?",
    Inaccuracy: "?!",
    Best: "★",
    Excellent: "✓✓",
    Good: "✓",
    Brilliant: "!!",
    Great: "!",
    Book: "▤",
    Miss: "×",
  };
  return (
    <span
      title={mark.label + " · " + mark.reason}
      aria-label={mark.label}
      className={"mark " + mark.label}
    >
      {symbol[mark.label]}
    </span>
  );
}
