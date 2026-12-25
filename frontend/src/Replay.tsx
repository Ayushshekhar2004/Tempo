import { apiFetch } from "./session";
import { Caption, overlay, pathDiagram } from "./Diagram";
import { Retry } from "./Retry";
import { Comparison } from "./Comparison";
import { Coach, AutoExplanation } from "./Coach";
import { useState, useEffect, useRef } from "react";
import { Chessboard } from "react-chessboard";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  SkipBack,
  SkipForward,
  Play,
  Pause,
  ArrowDownUp,
} from "lucide-react";
import type { Game } from "./History";
import { parseGame } from "./parseGame";

import { useReview, ReviewPanel, EvalBar, Badge } from "./Review";
export type ReplayGame = Pick<
  Game,
  "url" | "side" | "mode" | "ended" | "rules" | "result"
> & { ply?: number };
type Line = ReturnType<typeof parseGame>;
export function Replay({
  game,
  back,
  origin,
}: {
  game: ReplayGame;
  back: () => void;
  origin?: string;
}) {
  const [line, setLine] = useState<Line>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    if (game.rules !== "chess") {
      setError("Only standard chess games support replay.");
      return;
    }
    apiFetch("/api/replay?url=" + encodeURIComponent(game.url), {
      signal: controller.signal,
    })
      .then(async (r) => {
        if (!r.ok) throw Error();
        const data = await r.json();
        setLine(parseGame(data.pgn, data.fen));
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError(
            "Could not replay this saved game. Check the original on Chess.com.",
          );
      });
    return () => controller.abort();
  }, [game]);
  return (
    <main className="mx-auto w-[94%] max-w-[1060px] pb-6">
      <div className="flex items-center justify-between mb-3 text-sm">
        <button
          className="flex gap-2 items-center font-semibold"
          onClick={back}
        >
          <ArrowLeft size={17} />
          {origin ?? (game.ply ? "Insights" : "Game history")}
        </button>
        <a
          className="hover:underline"
          href={game.url}
          rel="noreferrer"
          target="_blank"
        >
          Open on Chess.com ↗
        </a>
      </div>
      {line ? (
        <Player game={game} line={line} />
      ) : (
        <p role="status">{error || "Loading game…"}</p>
      )}
    </main>
  );
}

function Player({ game, line }: { game: ReplayGame; line: Line }) {
  const { moves, headers, start, clocks } = line;
  const total = moves.length;
  const [ply, setPly] = useState(game.ply ?? 0);
  const [mode, setMode] = useState<"replay" | "retry" | "compare">("replay");
  const [visual, setVisual] = useState<"idea" | "engine" | "off">("idea");
  const [playing, play] = useState(false);
  const review = useReview(game.url, !!ply && !playing);
  const report = review.state?.report;
  const position = report?.positions[ply];
  const arrow = position?.arrow;
  const [ms, speed] = useState(1200);
  const [black, flip] = useState(game.side === "black");
  const [selected, select] = useState("");
  const [hint, setHint] = useState("");
  const list = useRef<HTMLDivElement>(null);
  const last = moves[ply - 1],
    next = moves[ply];
  function go(n: number) {
    play(false);
    select("");
    setHint("");
    setPly(Math.max(0, Math.min(n, total)));
  }
  function toggle() {
    if (!total) return;
    if (ply === total) go(0);
    setHint("");
    select("");
    play(!playing);
  }
  useEffect(() => {
    if (!playing) return;
    if (ply === total) {
      play(false);
      return;
    }
    const timer = setTimeout(() => setPly(ply + 1), ms);
    return () => clearTimeout(timer);
  }, [playing, ply, ms, total]);
  useEffect(() => {
    const el = list.current;
    if (!el) return;
    const active = el.querySelector<HTMLElement>('[aria-current="step"]');
    el.scrollTop = active
      ? active.offsetTop - el.clientHeight / 2 + active.offsetHeight / 2
      : 0;
  }, [ply, report, playing, mode]);
  useEffect(() => {
    if (mode !== "replay") return;
    function key(e: KeyboardEvent) {
      if (
        e.ctrlKey ||
        e.altKey ||
        e.metaKey ||
        e.target instanceof HTMLInputElement ||
        e.target instanceof HTMLSelectElement
      )
        return;
      const actions: Record<string, () => void> = {
        ArrowLeft: () => go(ply - 1),
        ArrowRight: () => go(ply + 1),
        Home: () => go(0),
        End: () => go(total),
      };
      if (actions[e.key]) {
        e.preventDefault();
        actions[e.key]();
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  function attempt(from: string, to: string | null) {
    if (next && next.from === from && next.to === to) {
      go(ply + 1);
      return true;
    }
    select("");
    setHint(next ? "Follow the recorded move · " + next.san : "Game complete");
    return false;
  }
  const styles: Record<string, React.CSSProperties> = {};
  if (last)
    for (const square of [last.from, last.to])
      styles[square] = { boxShadow: "inset 0 0 0 100px #ffdf4899" };
  if (selected)
    styles[selected] = { outline: "4px solid #ffad61", outlineOffset: -4 };
  function player(dark: boolean) {
    const side = dark ? "Black" : "White";
    const accuracy = report?.accuracy[dark ? "black" : "white"];
    const clock = clocks[ply]?.[dark ? "b" : "w"];
    return (
      <div className="flex gap-2 h-11 items-center text-sm">
        <span
          className={
            "size-4 shrink-0 rounded border " +
            (dark ? "bg-[#183e35]" : "bg-white")
          }
        />
        <b className="truncate">{headers[side]}</b>
        <span>{headers[side + "Elo"]}</span>
        {accuracy != null && (
          <span
            title="Tempo accuracy · custom move score"
            className="text-xs font-semibold text-emerald-800 whitespace-nowrap"
          >
            Acc. {accuracy}%
          </span>
        )}
        {clock && (
          <span className="ml-auto tabular-nums bg-white rounded px-2 py-1 font-semibold">
            {clock}
          </span>
        )}
      </div>
    );
  }
  const comparison = report?.grades[ply - 1]?.comparison;
  function openMode(value: typeof mode) {
    play(false);
    select("");
    setHint("");
    setMode(value);
  }
  if (mode === "retry" && comparison && last) {
    return (
      <Retry
        cached={comparison}
        fen={last.before}
        ply={ply}
        url={game.url}
        close={() => openMode("replay")}
        compare={() => openMode("compare")}
      />
    );
  }
  if (mode === "compare" && comparison && last) {
    return (
      <Comparison
        cached={comparison}
        url={game.url}
        ply={ply}
        fen={last.before}
        black={black}
        flip={() => flip(!black)}
        close={() => openMode("replay")}
      />
    );
  }
  const engine = arrow
    ? pathDiagram(arrow, "Best now · " + position?.best)
    : undefined;
  const idea = comparison?.lines[0].diagram;
  const views = { idea, engine, off: undefined };
  const active =
    visual === "off" || views[visual]
      ? visual
      : idea
        ? "idea"
        : engine
          ? "engine"
          : "off";
  const diagram = playing || selected ? undefined : views[active];
  const drawing = overlay(diagram);
  return (
    <>
      <div className="replay">
        <section className="min-w-0">
          {player(!black)}
          <div className="flex gap-2">
            {position && <EvalBar position={position} black={black} />}
            <div className="min-w-0 flex-1">
              <Chessboard
                options={{
                  id: "replay",
                  arrows: drawing.arrows,
                  position: last?.after ?? start,
                  boardOrientation: black ? "black" : "white",
                  boardStyle: { borderRadius: "10px", overflow: "hidden" },
                  lightSquareStyle: { backgroundColor: "#f5e9cd" },
                  darkSquareStyle: { backgroundColor: "#64917b" },
                  squareStyles: { ...styles, ...drawing.styles },
                  allowDragging: !!next && !playing,
                  animationDurationInMs: 140,
                  onPieceDrop: ({ sourceSquare, targetSquare }) =>
                    attempt(sourceSquare, targetSquare),
                  onSquareClick: ({ square, piece }) => {
                    if (playing || !next) return;
                    if (square === selected) {
                      select("");
                      return;
                    }
                    if (selected) {
                      attempt(selected, square);
                      return;
                    }
                    if (piece) {
                      select(square);
                      setHint("");
                    }
                  },
                }}
              />
            </div>
          </div>
          {player(black)}
          {report && !playing && (
            <div className="space-y-1">
              <div
                className="flex gap-1 text-xs"
                role="group"
                aria-label="Board annotations"
              >
                {(["idea", "engine", "off"] as const).map((value) => (
                  <button
                    key={value}
                    aria-pressed={active === value}
                    disabled={value !== "off" && !views[value]}
                    className={
                      "rounded-lg px-3 py-1.5 font-semibold " +
                      (active === value
                        ? "bg-[#185741] text-white"
                        : "bg-white")
                    }
                    onClick={() => {
                      select("");
                      setVisual(value);
                    }}
                  >
                    {
                      { idea: "Move idea", engine: "Best now", off: "Off" }[
                        value
                      ]
                    }
                  </button>
                ))}
              </div>
              <div className="min-h-10">
                {diagram && <Caption diagram={diagram} />}
              </div>
            </div>
          )}
        </section>
        <section className="rounded-2xl bg-white flex flex-col min-w-0 overflow-hidden border border-black/5">
          <div className="p-5 pb-3">
            <div className="flex items-center justify-between">
              <h1 className="text-3xl">Game replay</h1>
              <button
                title="Flip board"
                aria-label="Flip board"
                onClick={() => flip(!black)}
                className="p-2 bg-stone-100 rounded-lg"
              >
                <ArrowDownUp size={18} />
              </button>
            </div>
            <p className="mt-1 text-sm capitalize">
              {game.result} · {game.mode} ·{" "}
              {new Date(game.ended * 1000).toLocaleDateString()}
            </p>
          </div>
          <ReviewPanel
            review={review}
            ply={ply}
            total={total}
            san={last?.san}
            compare={playing ? undefined : () => openMode("compare")}
            retry={playing ? undefined : () => openMode("retry")}
            go={go}
          />
          {report && ply > 0 && !playing && (
            <AutoExplanation
              key={ply}
              ply={ply}
              url={game.url}
              reason={report.grades[ply - 1].reason}
              ideas={report.grades[ply - 1].ideas}
              tactics={report.grades[ply - 1].tactics}
              strategy={report.grades[ply - 1].strategy}
              structure={report.grades[ply - 1].structure}
            />
          )}
          <div className="moves bg-[#f3f6f1] py-2 text-xs font-semibold">
            <span>#</span>
            <span>White</span>
            <span>Black</span>
          </div>
          <div
            ref={list}
            className="moves relative overflow-y-auto grow min-h-0 py-1"
          >
            {moves.map((m, i) => (
              <div key={i} className="contents">
                {m.color === "w" || i === 0 ? (
                  <span className="text-xs opacity-60">
                    {m.before.split(" ")[5]}
                  </span>
                ) : null}
                <button
                  style={{ gridColumn: m.color === "w" ? 2 : 3 }}
                  aria-current={ply === i + 1 ? "step" : undefined}
                  onClick={() => go(i + 1)}
                >
                  {m.san}
                  <Badge mark={report?.grades[i]} />
                </button>
              </div>
            ))}
          </div>
          <div className="p-4 border-t border-black/10">
            <p className="text-sm min-h-6 mb-2" aria-live="polite">
              {hint ||
                (ply === total
                  ? headers.Termination || "Game complete"
                  : ply
                    ? "Last move · " + last.san
                    : "Starting position")}
            </p>
            <div className="flex items-center gap-3 text-xs">
              <input
                className="w-full min-w-0 accent-[#185741]"
                type="range"
                min={0}
                max={total}
                value={ply}
                aria-label="Game position"
                onChange={(e) => go(+e.target.value)}
              />
              <span className="whitespace-nowrap tabular-nums">
                {ply} / {total}
              </span>
              <select
                aria-label="Playback speed"
                value={ms}
                onChange={(e) => speed(+e.target.value)}
              >
                <option value="2400">0.5×</option>
                <option value="1200">1×</option>
                <option value="600">2×</option>
              </select>
            </div>
            <div className="controls">
              <button
                disabled={!ply}
                aria-label="First position"
                onClick={() => go(0)}
              >
                <SkipBack />
              </button>
              <button
                disabled={!ply}
                aria-label="Previous move"
                onClick={() => go(ply - 1)}
              >
                <ChevronLeft />
              </button>
              <button
                disabled={!total}
                aria-label={playing ? "Pause" : "Play"}
                onClick={toggle}
              >
                {playing ? <Pause /> : <Play />}
              </button>
              <button
                disabled={!next}
                aria-label="Next move"
                onClick={() => go(ply + 1)}
              >
                <ChevronRight />
              </button>
              <button
                disabled={!next}
                aria-label="Final position"
                onClick={() => go(total)}
              >
                <SkipForward />
              </button>
            </div>
          </div>
        </section>
      </div>
      {report && !playing && (
        <Coach
          key={ply}
          url={game.url}
          ply={ply}
          label={
            last
              ? "Move " +
                last.before.split(" ")[5] +
                (last.color === "w" ? ". " : "... ") +
                last.san
              : "Starting position"
          }
        />
      )}
    </>
  );
}
