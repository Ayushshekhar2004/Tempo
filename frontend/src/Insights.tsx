import { apiFetch } from "./session";
import { Coach } from "./Coach";
import { useEffect, useState } from "react";
import { ArrowLeft, ArrowUpRight } from "lucide-react";
import { Replay, type ReplayGame } from "./Replay";

type Job = {
  active: boolean;
  busy: boolean;
  stopping: boolean;
  done: number;
  failed: number;
  total: number;
  limit: number;
  interrupted?: boolean;
  current?: { done: number; total?: number };
};
type Finding = {
  title: string;
  tip: string;
  games: number;
  count: number;
  examples: {
    game: ReplayGame;
    san: string;
    opponent: string;
    best: string;
    label: string;
  }[];
};
type Stats = {
  reviewed: number;
  total: number;
  accuracy: number | null;
  blunders: number;
  phases: { name: string; errors: number; moves: number }[];
  sides: Record<string, { count: number; accuracy: number | null }>;
  findings: Finding[];
};

async function api(path: string, post = false) {
  const response = await apiFetch("/api/" + path, {
    method: post ? "POST" : "GET",
  });
  const data = await response.json();
  if (!response.ok) throw Error(data.detail || "Could not load analysis.");
  return data;
}
function pct(n: number | null) {
  return n === null ? "—" : n + "%";
}
export function Insights({ back }: { back: () => void }) {
  const [limit, change] = useState<number>();
  const [job, setJob] = useState<Job>();
  const [stats, setStats] = useState<Stats>();
  const [error, warn] = useState("");
  const [pending, wait] = useState(false);
  const [example, open] = useState<ReplayGame>();
  const [revision, refresh] = useState(0);
  useEffect(() => {
    let closed = false,
      timer: number,
      previous = "";
    async function poll() {
      try {
        if (limit === undefined) {
          const saved: number = await api("insights/range");
          if (!closed) change(saved);
          return;
        }
        const state: Job = await api("batch");
        if (closed) return;
        setJob(state);
        const signature = [state.active, state.done, state.busy].join("/");
        if (signature !== previous) {
          const report = await api("insights?limit=" + limit);
          if (closed) return;
          setStats(report);
          previous = signature;
        }
        if (state.busy) timer = window.setTimeout(poll, 1300);
      } catch {
        if (!closed) warn("Could not load local insights.");
      }
    }
    poll();
    return () => {
      closed = true;
      clearTimeout(timer);
    };
  }, [limit, revision]);
  async function selectRange(next: number) {
    wait(true);
    warn("");
    try {
      await api("insights/range?limit=" + next, true);
      setStats(undefined);
      change(next);
    } catch {
      warn("Could not save the game range. Please try again.");
    } finally {
      wait(false);
    }
  }
  async function control() {
    wait(true);
    warn("");
    try {
      setJob(
        await api(job?.active ? "batch/stop" : "batch?limit=" + limit, true),
      );
      refresh((n) => n + 1);
    } catch (e) {
      warn(e instanceof Error ? e.message : "Please retry.");
    } finally {
      wait(false);
    }
  }
  if (example) return <Replay game={example} back={() => open(undefined)} />;
  const remaining = stats ? stats.total - stats.reviewed : 0;
  return (
    <main className="mx-auto w-[92%] max-w-5xl pb-16">
      <button
        onClick={back}
        className="flex gap-2 items-center text-sm font-semibold"
      >
        <ArrowLeft size={16} />
        Game history
      </button>
      <div className="flex flex-wrap gap-4 justify-between items-center my-6">
        <h1 className="text-5xl tracking-tight">Insights</h1>
        <div className="flex flex-wrap gap-2">
          <select
            aria-label="Game range"
            className="bg-white p-3 rounded-xl"
            value={limit ?? ""}
            disabled={pending || limit === undefined}
            onChange={(e) => selectRange(Number(e.target.value))}
          >
            {limit === undefined && <option value="">Loading…</option>}
            {[10, 25, 50, 0].map((n) => (
              <option key={n} value={n}>
                {n ? "Last " + n + " games" : "All games"}
              </option>
            ))}
          </select>
          <button
            onClick={control}
            disabled={
              pending ||
              !job ||
              (job.active ? job.stopping : job.busy || !remaining)
            }
            className="bg-[#185741] text-white rounded-xl px-4 py-3 font-semibold disabled:opacity-60"
          >
            {job?.active
              ? job.stopping
                ? "Stopping…"
                : "Stop after game"
              : job?.busy
                ? "Engine busy"
                : remaining
                  ? "Analyze " + remaining + " more"
                  : stats?.total
                    ? "All reviewed"
                    : "Analyze games"}
          </button>
        </div>
      </div>
      {error && (
        <p role="alert">
          {error}{" "}
          <button
            className="underline"
            onClick={() => {
              warn("");
              refresh((n) => n + 1);
            }}
          >
            Retry
          </button>
        </p>
      )}
      {job?.active && (
        <div role="status" className="bg-white p-4 mb-4 rounded-xl">
          Stockfish · {job.limit ? "Last " + job.limit : "All games"} ·{" "}
          {job.done} of {job.total} new reviews saved{" "}
          {job.current?.total
            ? " · Move " + job.current.done + " / " + job.current.total
            : ""}
          <progress
            className="block w-full accent-[#185741] mt-2"
            value={job.done + job.failed}
            max={job.total}
          />
        </div>
      )}
      {job && (job.failed > 0 || job.interrupted) && (
        <p className="mb-3 text-orange-900">
          Some reviews failed. Completed games are saved. Run analysis again to
          retry.
        </p>
      )}
      {stats && (
        <>
          <div className="grid grid-cols-3 rounded-2xl px-4 py-6 bg-[#183e35] text-white divide-x divide-white/20">
            {Object.entries({
              Reviewed: stats.reviewed + " / " + stats.total,
              "Avg. accuracy": pct(stats.accuracy),
              "Your blunders": stats.blunders,
            }).map(([label, value]) => (
              <div key={label} className="px-2 sm:px-6">
                <div className="text-xs text-[#cae1d8]">{label}</div>
                <div className="text-2xl sm:text-4xl mt-2">{value}</div>
              </div>
            ))}
          </div>
          {!stats.reviewed ? (
            <p className="my-8">
              {stats.total
                ? "Analyze your saved games to see your patterns."
                : "Sync standard chess games to get started."}
            </p>
          ) : (
            <>
              <p className="text-sm my-5">
                Based on your moves in {stats.reviewed} reviewed games.{" "}
                {remaining > 0 ? "Unreviewed games are excluded. " : ""}Small
                samples can change quickly.
              </p>
              <Coach
                key={limit}
                limit={limit}
                label={stats.reviewed + " reviewed games"}
              />
              <div className="grid md:grid-cols-[1.5fr_1fr] gap-4">
                <section className="rounded-2xl bg-white p-5">
                  <h2 className="font-semibold">
                    Mistakes and blunders by phase
                  </h2>
                  {stats.phases.map((p) => {
                    const rate = p.moves
                      ? Math.round((1000 * p.errors) / p.moves) / 10
                      : 0;
                    return (
                      <div className="mt-4 text-sm" key={p.name}>
                        <div className="flex justify-between">
                          <span>{p.name}</span>
                          <span>
                            {p.errors} / {p.moves} moves ·{" "}
                            <b>{p.moves ? rate + "%" : "—"}</b>
                          </span>
                        </div>
                        <div className="mt-1 rounded h-2 bg-stone-100">
                          <div
                            className="rounded bg-[#c97744] h-full"
                            style={{ width: rate + "%" }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </section>
                <section className="rounded-2xl bg-white p-5">
                  <h2 className="font-semibold">Average accuracy by color</h2>
                  {Object.entries(stats.sides).map(([side, v]) => (
                    <div key={side} className="flex items-center gap-3 mt-5">
                      <span
                        className={
                          "rounded size-5 border " +
                          (side === "black" ? "bg-[#183e35]" : "bg-white")
                        }
                      />
                      <div className="capitalize">
                        {side}
                        <div className="normal-case text-xs">
                          {v.count} games
                        </div>
                      </div>
                      <b className="ml-auto text-2xl">{pct(v.accuracy)}</b>
                    </div>
                  ))}
                </section>
              </div>
              <h2 className="text-3xl font-serif mt-8">What to practice</h2>
              <p className="my-3 text-sm">
                Patterns appear in at least two games. A move can fit several
                patterns. Select an example to review it.
              </p>
              {!stats.findings.length && <p>No recurring patterns yet.</p>}
              {stats.findings.map((f) => (
                <article
                  className="rounded-2xl bg-white p-5 mb-3"
                  key={f.title}
                >
                  <div className="flex gap-2 justify-between flex-wrap">
                    <h3 className="font-semibold text-lg">{f.title}</h3>
                    <span className="text-sm">
                      {f.count} moves in {f.games} games
                    </span>
                  </div>
                  <p className="text-sm my-2">{f.tip}</p>
                  <div className="flex flex-wrap gap-2 mt-4">
                    {f.examples.map((e) => (
                      <button
                        key={e.game.url}
                        className="rounded-xl bg-[#eff4ed] p-3 text-left grow hover:bg-emerald-100"
                        onClick={() => {
                          open(e.game);
                          window.scrollTo(0, 0);
                        }}
                      >
                        <span className="text-xs flex justify-between gap-2">
                          {e.opponent} · {e.label}
                          <ArrowUpRight size={14} />
                        </span>
                        <b>{e.san}</b> · Best {e.best}
                      </button>
                    ))}
                  </div>
                </article>
              ))}
            </>
          )}
        </>
      )}
    </main>
  );
}
