import { apiFetch } from "./session";
import { useState, useEffect, useMemo } from "react";
import { Chess, type Square } from "chess.js";
import { Chessboard } from "react-chessboard";
import { ArrowLeft, Lightbulb, ArrowRight } from "lucide-react";
import { Replay, type ReplayGame } from "./Replay";

type Puzzle = {
  hint: string;
  id: number;
  fen: string;
  opponent: string;
  move: number;
  review: boolean;
};
type Day = { day: string; count: number; focus: string | null; tip: string };
type Plan = {
  days: Day[];
  total: number;
  completed: number;
  solved: number;
  attempts: number;
  correct: number;
  remaining: number;
  puzzle: Puzzle | null;
  next_due: string | null;
  pending: number;
  busy: boolean;
  job: {
    active?: boolean;
    stop?: boolean;
    done: number;
    total: number;
    failed?: boolean;
  };
};
type Result = {
  severity: string;
  answer: string;
  san: string;
  original: string;
  line: string;
  game: ReplayGame;
  result: string;
  theme: string;
  tip: string;
  played: string | null;
  due: string;
};
const primary =
  "bg-[#185741] text-white rounded-xl px-5 py-3 font-semibold disabled:opacity-50 hover:bg-[#103f30]";
const outline =
  "border border-[#b8cbc2] rounded-xl px-4 py-3 font-semibold hover:bg-[#eff4ed]";
const dateLabel = (day: string) =>
  new Date(day + "T12:00:00").toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
async function request(path: string, body?: object) {
  const res = await apiFetch(
    "/api/training" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const data = await res.json();
  if (!res.ok)
    throw Error(
      typeof data.detail === "string" ? data.detail : "Cannot load training.",
    );
  return data;
}

export function Training({
  back,
  insights,
}: {
  back: () => void;
  insights: () => void;
}) {
  const [plan, set] = useState<Plan>();
  const [puzzle, open] = useState<Puzzle>();
  const [version, refresh] = useState(0);
  const [busy, wait] = useState(false);
  const [error, warn] = useState("");
  const [next, advance] = useState(false);
  function reload() {
    warn("");
    refresh((v) => v + 1);
  }
  useEffect(() => {
    let closed = false,
      timer: number;
    async function load() {
      try {
        const data: Plan = await request("");
        if (closed) return;
        set(data);
        if (data.busy) timer = window.setTimeout(load, 2000);
      } catch {
        if (!closed) warn("Could not load your plan.");
      }
    }
    load();
    return () => {
      closed = true;
      clearTimeout(timer);
    };
  }, [version]);
  async function action(path: string) {
    wait(true);
    warn("");
    try {
      await request(path, {});
      reload();
    } catch (e) {
      warn((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function finish(more: boolean) {
    advance(true);
    try {
      const data: Plan = await request("");
      set(data);
      open(more && data.puzzle ? data.puzzle : undefined);
      reload();
    } catch {
      open(undefined);
      warn("Refresh to load your updated plan.");
    } finally {
      advance(false);
    }
  }
  if (puzzle)
    return (
      <Exercise
        key={puzzle.id}
        puzzle={puzzle}
        finish={finish}
        loading={next}
        last={!!plan && (plan.completed === 4 || plan.remaining <= 1)}
      />
    );
  const today = plan?.days[0];
  return (
    <main className="mx-auto w-[92%] max-w-5xl pb-12">
      <button
        className="flex items-center gap-2 font-semibold text-sm"
        onClick={back}
      >
        <ArrowLeft size={16} />
        Game history
      </button>
      <div className="my-6 flex items-center flex-wrap gap-3 justify-between">
        <h1 className="text-5xl tracking-tight">Training</h1>
        {plan && (plan.pending > 0 || plan.job.active) && (
          <button
            className={outline}
            disabled={
              busy ||
              (!!plan.job.stop && !!plan.job.active) ||
              (plan.busy && !plan.job.active)
            }
            onClick={() => action(plan.job.active ? "/stop" : "/generate")}
          >
            {plan.job.active
              ? plan.job.stop
                ? "Stopping…"
                : "Stop after game"
              : plan.busy
                ? "Stockfish busy"
                : "Generate from " + plan.pending + " reviewed games"}
          </button>
        )}
      </div>
      {error && (
        <p role="alert">
          {error}{" "}
          <button className="underline" onClick={reload}>
            Retry
          </button>
        </p>
      )}
      {!plan && !error && <p>Loading your training plan…</p>}
      {plan && today && (
        <>
          {plan.job.active && (
            <p role="status" className="mb-4">
              Stockfish is checking your positions · {plan.job.done} /{" "}
              {plan.job.total} games
            </p>
          )}
          {plan.job.failed && (
            <p className="mb-4">
              Generation interrupted. Saved puzzles are ready. Retry to check
              the remaining games.
            </p>
          )}
          <section className="rounded-3xl bg-[#183e35] text-white p-7 sm:p-9">
            <div className="flex flex-wrap gap-6 justify-between items-center">
              <div className="max-w-lg">
                <p className="uppercase text-xs tracking-widest text-[#cae1d8] font-bold mb-3">
                  Today’s practice
                </p>
                <h2 className="text-3xl font-serif">
                  {!plan.total
                    ? "Build your puzzle set"
                    : plan.completed >= today.count
                      ? "Session complete"
                      : today.focus}
                </h2>
                <p className="text-[#e0eee6] mt-3">
                  {!plan.total
                    ? plan.pending
                      ? "Generate puzzles from your analyzed games."
                      : "Review more games in Insights to find positions with a clear best move."
                    : plan.completed >= today.count
                      ? plan.remaining
                        ? "Keep practicing with extra positions or return tomorrow."
                        : plan.next_due
                          ? "Next review · " + dateLabel(plan.next_due)
                          : "Review more games for fresh puzzles."
                      : today.tip}
                </p>
              </div>
              {plan.puzzle ? (
                <button
                  onClick={() => open(plan.puzzle!)}
                  className="bg-[#ffbe84] rounded-xl text-[#183e35] flex items-center gap-3 px-6 py-4 font-semibold hover:bg-[#ffad63]"
                >
                  {plan.completed >= today.count
                    ? "Extra practice"
                    : plan.completed
                      ? "Continue"
                      : "Start practice"}{" "}
                  <ArrowRight size={18} />
                </button>
              ) : (
                <button
                  className={outline + " hover:text-[#183e35]"}
                  onClick={insights}
                >
                  Open Insights
                </button>
              )}
            </div>
            {today.count > 0 && (
              <>
                <div className="flex gap-2 mt-7">
                  {Array.from({ length: today.count }, (_, i) => (
                    <div
                      key={i}
                      className={
                        "h-2 rounded grow " +
                        (i < plan.completed ? "bg-[#ffbe84]" : "bg-white/20")
                      }
                    />
                  ))}
                </div>
                <p className="mt-2 text-sm">
                  {Math.min(plan.completed, today.count)} / {today.count} daily
                  puzzles · {plan.solved} solved unaided today
                </p>
              </>
            )}
          </section>
          <div className="grid grid-cols-3 gap-2 sm:gap-4 my-5">
            {Object.entries({
              "Puzzle library": plan.total,
              "Available now": plan.remaining,
              "Unaided solves": plan.correct + " / " + plan.attempts,
            }).map(([title, value]) => (
              <div key={title} className="bg-white rounded-2xl p-4">
                <p className="text-xs sm:text-sm">{title}</p>
                <b className="text-xl sm:text-2xl">{value}</b>
              </div>
            ))}
          </div>
          <h2 className="text-3xl font-serif mt-7">Your next seven days</h2>
          <p className="text-sm my-3">
            Due reviews come first. Your plan adjusts after each attempt.
          </p>
          <div className="rounded-2xl bg-white divide-y divide-stone-100">
            {plan.days.map((day, i) => (
              <details key={day.day} className="p-4">
                <summary className="cursor-pointer">
                  <b className="inline-block w-32 text-sm">
                    {i ? dateLabel(day.day) : "Today"}
                  </b>
                  <span className="text-sm">
                    {day.focus ?? "Recovery day"} · {day.count} puzzles
                  </span>
                </summary>
                <p className="text-sm mt-2">{day.tip}</p>
              </details>
            ))}
          </div>
        </>
      )}
    </main>
  );
}

function Exercise({
  puzzle: p,
  finish,
  loading,
  last,
}: {
  puzzle: Puzzle;
  finish: (more: boolean) => void;
  loading: boolean;
  last: boolean;
}) {
  const board = useMemo(() => new Chess(p.fen), [p.fen]);
  const [selected, select] = useState("");
  const [hint, setHint] = useState(p.hint);
  const [result, setResult] = useState<Result>();
  const [promotion, promote] = useState("");
  const [message, say] = useState("");
  const [busy, wait] = useState(false);
  const [replay, view] = useState(false);
  const [step, seek] = useState(0);
  const line = useMemo(() => {
    const positions = [p.fen];
    if (result) {
      const trial = new Chess(p.fen);
      for (const move of result.line
        .replace(/\d+\.+/g, "")
        .trim()
        .split(/\s+/)) {
        trial.move(move);
        positions.push(trial.fen());
      }
    }
    return positions;
  }, [p.fen, result]);
  if (result && replay)
    return (
      <Replay game={result.game} origin="Training" back={() => view(false)} />
    );
  const locked = busy || !!result || !!promotion || loading;
  async function send(move: string) {
    if (busy || result || loading) return;
    wait(true);
    say("");
    select("");
    promote("");
    try {
      if (move === "hint")
        setHint((await request("/" + p.id + "/hint", {})).square);
      else {
        const data = await request("/" + p.id + "/answer", {
          move,
        });
        setResult(data);
        seek(1);
      }
    } catch (e) {
      say((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function attempt(from: string, to: string | null) {
    if (locked || !to) return false;
    const choices = board
      .moves({ square: from as Square, verbose: true })
      .filter((m) => m.to === to);
    if (!choices.length) {
      say("Choose a legal move.");
      return false;
    }
    if (choices[0].promotion) promote(from + to);
    else void send(from + to);
    return false;
  }
  const styles: Record<string, React.CSSProperties> = {};
  if (!result && hint) styles[hint] = { backgroundColor: "#ffbe84" };
  if (selected) {
    styles[selected] = { outline: "4px solid #e7a04c", outlineOffset: -4 };
    for (const m of board.moves({ square: selected as Square, verbose: true }))
      styles[m.to] = {
        backgroundImage: "radial-gradient(#15523da8 18%,transparent 20%)",
      };
  }
  return (
    <main className="mx-auto w-[92%] max-w-5xl pb-10">
      <button
        className="flex gap-2 items-center mb-5 text-sm font-semibold"
        disabled={busy || loading}
        onClick={() => finish(false)}
      >
        <ArrowLeft size={16} />
        Training plan
      </button>
      <div className="grid md:grid-cols-[1.5fr_1fr] gap-6">
        <div className="min-w-0">
          <Chessboard
            options={{
              id: "exercise",
              boardOrientation: board.turn() === "w" ? "white" : "black",
              position: line[step] ?? p.fen,
              allowDragging: !locked,
              squareStyles: styles,
              boardStyle: { borderRadius: "12px", overflow: "hidden" },
              lightSquareStyle: { backgroundColor: "#f5e9cd" },
              darkSquareStyle: { backgroundColor: "#64917b" },
              onPieceDrop: ({ sourceSquare, targetSquare }) =>
                attempt(sourceSquare, targetSquare),
              onSquareClick: ({ square }) => {
                if (locked) return;
                if (selected === square) {
                  select("");
                  return;
                }
                if (board.get(square as Square)?.color === board.turn()) {
                  select(square);
                  say("");
                } else if (selected) attempt(selected, square);
              },
            }}
          />
        </div>
        <section className="rounded-2xl bg-white p-6 self-start">
          <p className="text-sm mb-3">
            {p.review ? "Spaced review" : "From your games"} · Move {p.move} vs{" "}
            {p.opponent}
          </p>
          <h1 className="text-4xl">
            {result
              ? result.result
              : board.turn() === "w"
                ? "White to play"
                : "Black to play"}
          </h1>
          {message && (
            <p role="alert" className="mt-4 text-red-800">
              {message}
            </p>
          )}
          {result ? (
            <div className="space-y-4 mt-4">
              <p>
                <b>{result.theme}</b>
                <br />
                {result.tip}
              </p>
              <p className="text-sm">
                In the game you played <b>{result.original}</b> (
                {result.severity}).{" "}
                {result.played && (
                  <>
                    Your attempt was <b>{result.played}</b>.
                  </>
                )}
              </p>
              <div className="p-3 bg-[#eff4ed] rounded-xl">
                <b>Best move · {result.san}</b>
                <p className="my-2 text-sm">{result.line}</p>
                <div className="flex justify-between text-sm">
                  <button disabled={!step} onClick={() => seek(step - 1)}>
                    ← Back
                  </button>
                  {step} / {line.length - 1}
                  <button
                    disabled={step === line.length - 1}
                    onClick={() => seek(step + 1)}
                  >
                    Forward →
                  </button>
                </div>
              </div>
              <p className="text-sm">Review again · {dateLabel(result.due)}</p>
              <button
                className={primary + " w-full"}
                disabled={loading}
                onClick={() => finish(!last)}
              >
                {last ? "Finish session" : "Next puzzle"}
              </button>
              <button className="underline text-sm" onClick={() => view(true)}>
                Review original mistake
              </button>
            </div>
          ) : (
            <div className="space-y-4 mt-5">
              <p>
                Find the strongest move. Drag a piece or select its starting and
                ending squares.
              </p>
              <p className="text-sm">
                Your first legal move counts. Using a hint or revealing the
                answer schedules a review tomorrow.
              </p>
              {promotion ? (
                <>
                  <b>Promote to</b>
                  <div className="flex gap-2 flex-wrap">
                    {["Queen", "Rook", "Bishop", "Knight"].map((name, i) => (
                      <button
                        className={outline}
                        key={name}
                        onClick={() => send(promotion + "qrbn"[i])}
                      >
                        {name}
                      </button>
                    ))}
                  </div>
                  <button onClick={() => promote("")}>Cancel</button>
                </>
              ) : (
                <>
                  <button
                    className={outline + " flex gap-2 items-center"}
                    disabled={locked || !!hint}
                    onClick={() => send("hint")}
                  >
                    <Lightbulb size={18} />
                    {hint ? "Move the piece on " + hint : "Get a hint"}
                  </button>
                  <button
                    disabled={locked}
                    className="underline text-sm"
                    onClick={() => send("reveal")}
                  >
                    Reveal solution
                  </button>
                </>
              )}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
