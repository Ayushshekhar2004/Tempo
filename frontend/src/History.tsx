import { apiFetch } from "./session";
import { useEffect, useState, useRef } from "react";
import {
  RefreshCw,
  Search,
  ChartNoAxesColumn,
  Puzzle,
  LibraryBig,
  CircleCheck,
  Pencil,
  Settings,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import { Training } from "./Training";
import { Insights } from "./Insights";
import { Replay } from "./Replay";
export type Game = {
  url: string;
  reviewed: boolean;
  accuracy: number | null;
  ended: number;
  side: string;
  opponent: string;
  rating: number | null;
  playerRating: number | null;
  result: "Win" | "Loss" | "Draw";
  mode: string;
  control: string;
  rules: string;
};
type Library = {
  games: Game[];
  matched: number;
  counts: Partial<Record<Game["result"], number>>;
  total: number;
  last: number | null;
};
const tone = {
  Win: "text-emerald-800 bg-emerald-50",
  Loss: "text-orange-900 bg-orange-50",
  Draw: "text-slate-700 bg-slate-100",
};
function clock(raw: string) {
  if (!/^\d+(\+\d+)?$/.test(raw)) return raw;
  const [seconds, extra] = raw.split("+");
  return Number(seconds) / 60 + (extra ? " + " + extra : " min");
}

export function History({
  username,
  onEdit,
  settings,
}: {
  username: string;
  onEdit: () => void;
  settings: () => void;
}) {
  const [training, train] = useState(false);
  const [insights, show] = useState(false);
  const [selected, select] = useState<Game>();
  const [library, setLibrary] = useState<Library>();
  const [page, setPage] = useState(1);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const empty = { opponent: "", mode: "", result: "", reviewed: "" };
  const [filters, filter] = useState(empty);
  const [syncing, setSync] = useState(false);
  const seq = useRef(0);
  const query = new URLSearchParams(
    Object.entries(filters).filter(([, v]) => v),
  ).toString();
  async function load(n: number) {
    const id = ++seq.current;
    const response = await apiFetch("/api/games?page=" + n + "&" + query);
    if (!response.ok) throw Error();
    const data = await response.json();
    if (id !== seq.current) return;
    setLibrary(data);
    setPage(n);
  }
  async function browse(n: number) {
    setBusy(true);
    setError("");
    try {
      await load(n);
    } catch {
      setError("Could not load local games. Reopen Tempo and try again.");
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    const timer = window.setTimeout(() => void browse(1), query ? 190 : 0);
    return () => {
      window.clearTimeout(timer);
      seq.current++;
    };
  }, [query]);
  async function sync() {
    setSync(true);
    setBusy(true);
    setError("");
    setMessage("Syncing games from Chess.com…");
    try {
      const response = await apiFetch("/api/sync", { method: "POST" });
      const data = await response.json();
      if (!response.ok)
        setError(data.detail || "Sync interrupted. Please retry.");
      setMessage(
        response.ok
          ? data.added
            ? `Added ${data.added} new game${data.added === 1 ? "" : "s"}.`
            : "No new games found."
          : "",
      );
    } catch {
      setMessage("");
      setError("Sync interrupted. Please retry.");
    }
    try {
      await load(1);
    } catch {
      setError("Could not refresh the library. Reopen Tempo.");
    } finally {
      setBusy(false);
      setSync(false);
    }
  }
  function navigate(tab: string) {
    train(tab === "Training");
    show(tab === "Insights");
    select(undefined);
    if (tab === "Games" && !syncing) void browse(page);
    window.scrollTo({ top: 0 });
  }
  const pages = Math.ceil((library?.matched ?? 0) / 20);
  const active = training ? "Training" : insights ? "Insights" : "Games";
  return (
    <>
      <header className="mast">
        <div className="mx-auto flex w-[92%] max-w-6xl items-center justify-between gap-3 flex-wrap">
          <strong className="flex items-center gap-2 text-3xl tracking-tight">
            <img src="/tempo.svg" width="44" alt="" />
            Tempo
          </strong>
          <nav aria-label="Workspace">
            {[
              ["Games", LibraryBig],
              ["Insights", ChartNoAxesColumn],
              ["Training", Puzzle],
            ].map(([name, Icon]) => (
              <button
                key={String(name)}
                aria-current={active === name ? "page" : undefined}
                onClick={() => navigate(String(name))}
              >
                <Icon size={17} />
                {String(name)}
              </button>
            ))}
          </nav>
          <div className="flex items-center gap-3">
            <button
              className="flex gap-2 items-center text-sm font-medium"
              title="Edit profile"
              disabled={syncing}
              onClick={onEdit}
            >
              <span className="truncate max-w-[16ch] sm:max-w-[24ch]">
                @{username}
              </span>
              <Pencil size={14} />
            </button>
            <button
              aria-label="Settings"
              title="Settings"
              disabled={syncing}
              onClick={settings}
            >
              <Settings size={20} />
            </button>
          </div>
        </div>
      </header>
      {training ? (
        <Training
          back={() => navigate("Games")}
          insights={() => navigate("Insights")}
        />
      ) : insights ? (
        <Insights back={() => navigate("Games")} />
      ) : selected ? (
        <Replay game={selected} back={() => navigate("Games")} />
      ) : (
        <main className="mx-auto w-[92%] max-w-6xl pb-12">
          <div className="flex flex-wrap justify-between items-center gap-4 my-6">
            <h1 className="text-4xl sm:text-5xl tracking-tight">
              Game history
            </h1>
            <div>
              <button
                disabled={busy}
                onClick={sync}
                className="flex items-center justify-center gap-2 rounded-xl bg-[#185741] hover:bg-[#103f30] px-6 py-3 font-semibold text-white sm:ml-auto"
              >
                <RefreshCw
                  size={17}
                  className={syncing ? "animate-spin" : ""}
                />
                Sync games
              </button>
              {library?.last && (
                <p className="text-xs mt-2 opacity-75">
                  Last archive check ·{" "}
                  {new Date(library.last * 1000).toLocaleString()}
                </p>
              )}
            </div>
          </div>
          {message && (
            <p role="status" className="mb-4">
              {message}
            </p>
          )}
          {error && (
            <p role="alert" className="mb-4 text-red-800">
              {error}{" "}
              <button className="underline" onClick={() => browse(1)}>
                Reload local games
              </button>
            </p>
          )}
          {library && (
            <>
              <section className="bg-[#183e35] text-white rounded-2xl grid grid-cols-4 py-6 mb-6 divide-x divide-white/20">
                {Object.entries({
                  Games: library.total,
                  Wins: library.counts.Win ?? 0,
                  Losses: library.counts.Loss ?? 0,
                  Draws: library.counts.Draw ?? 0,
                }).map(([label, value]) => (
                  <div className="px-3 sm:px-8" key={label}>
                    <div className="text-xs sm:text-sm text-[#cae1d8]">
                      {label}
                    </div>
                    <div className="text-2xl sm:text-4xl mt-1 font-medium">
                      {value}
                    </div>
                  </div>
                ))}
              </section>
              <div className="filters">
                <label className="flex gap-2 items-center grow">
                  <Search size={17} />
                  <input
                    className="flex-1 w-24 outline-none"
                    type="search"
                    placeholder="Find an opponent"
                    aria-label="Find an opponent"
                    maxLength={80}
                    disabled={syncing}
                    value={filters.opponent}
                    onChange={(e) =>
                      filter({ ...filters, opponent: e.target.value })
                    }
                  />
                </label>
                {(["mode", "result", "reviewed"] as const).map((key) => (
                  <select
                    key={key}
                    aria-label={key}
                    disabled={syncing}
                    value={filters[key]}
                    onChange={(e) =>
                      filter({ ...filters, [key]: e.target.value })
                    }
                  >
                    <option value="">
                      {key === "mode"
                        ? "All formats"
                        : key === "result"
                          ? "All results"
                          : "All reviews"}
                    </option>
                    {(key === "mode"
                      ? ["rapid", "blitz", "bullet", "daily"]
                      : key === "result"
                        ? ["Win", "Loss", "Draw"]
                        : ["true", "false"]
                    ).map((v) => (
                      <option key={v} value={v}>
                        {v === "true"
                          ? "Reviewed"
                          : v === "false"
                            ? "Unreviewed"
                            : v[0].toUpperCase() + v.slice(1)}
                      </option>
                    ))}
                  </select>
                ))}
                {query && (
                  <button
                    className="text-sm underline"
                    disabled={syncing}
                    onClick={() => filter(empty)}
                  >
                    Clear
                  </button>
                )}
              </div>
              {!library.matched && library.total > 0 ? (
                <p className="py-10 bg-white rounded-2xl text-center">
                  No games match these filters.
                </p>
              ) : !library.total ? (
                <div className="bg-white p-10 rounded-xl text-center">
                  Choose <b>Sync games</b> to import your finished Chess.com
                  matches.
                </div>
              ) : (
                <div className="bg-white rounded-2xl border border-black/5 overflow-hidden">
                  <table className="w-full text-left text-sm">
                    <thead className="text-[#596e65]">
                      <tr>
                        <th>Opponent</th>
                        <th>Result</th>
                        <th className="hidden sm:table-cell">Your side</th>
                        <th className="hidden sm:table-cell">Format</th>
                        <th>Date</th>
                        <th className="hidden lg:table-cell">Your accuracy</th>
                        <th>Replay</th>
                        <th aria-label="Open on Chess.com" />
                      </tr>
                    </thead>
                    <tbody>
                      {library.games.map((g) => (
                        <tr
                          key={g.url}
                          className="border-t border-black/5 hover:bg-stone-50 cursor-pointer"
                          onClick={() => {
                            if (!busy) select(g);
                          }}
                        >
                          <td>
                            <b className="break-all">{g.opponent}</b>{" "}
                            <span className="opacity-70">{g.rating}</span>
                            <div className="sm:hidden text-xs capitalize">
                              {g.side} · {g.mode}
                            </div>
                          </td>
                          <td>
                            <span
                              className={
                                "rounded-full px-2.5 py-1 text-xs font-semibold " +
                                tone[g.result]
                              }
                            >
                              {g.result}
                            </span>
                          </td>
                          <td className="hidden sm:table-cell capitalize">
                            <span
                              className={
                                "inline-block size-3 mr-2 border rounded-sm " +
                                (g.side === "black"
                                  ? "bg-[#183e35]"
                                  : "bg-white")
                              }
                            />
                            {g.side} · {g.playerRating}
                          </td>
                          <td className="hidden sm:table-cell capitalize">
                            {g.rules === "chess" ? g.mode : g.rules} ·{" "}
                            {clock(g.control)}
                          </td>
                          <td className="text-xs sm:text-sm">
                            {new Date(g.ended * 1000).toLocaleDateString(
                              undefined,
                              {
                                day: "numeric",
                                month: "short",
                                year: "numeric",
                              },
                            )}
                          </td>
                          <td className="hidden lg:table-cell">
                            {g.reviewed ? (
                              <span className="inline-flex items-center gap-1 font-semibold text-emerald-800">
                                <CircleCheck size={15} />
                                {g.accuracy == null
                                  ? "Reviewed"
                                  : g.accuracy + "%"}
                              </span>
                            ) : (
                              <span className="text-stone-500">Unreviewed</span>
                            )}
                          </td>
                          <td>
                            <button
                              disabled={busy}
                              aria-label={"Replay against " + g.opponent}
                              className="rounded-lg px-2 py-1.5 bg-emerald-50 text-sm font-semibold hover:bg-emerald-100"
                            >
                              Replay
                            </button>
                          </td>
                          <td>
                            <a
                              onClick={(e) => e.stopPropagation()}
                              href={g.url}
                              target="_blank"
                              rel="noreferrer"
                              aria-label={
                                "View game against " +
                                g.opponent +
                                " on Chess.com"
                              }
                            >
                              <ArrowUpRight size={18} />
                            </a>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <footer className="flex justify-end items-center gap-4 border-t border-black/5 p-4 text-sm">
                    <button
                      aria-label="Previous page"
                      disabled={busy || page === 1}
                      onClick={() => browse(page - 1)}
                    >
                      <ChevronLeft />
                    </button>
                    <span className="mr-auto">{library.matched} games</span>Page{" "}
                    {page} of {pages}
                    <button
                      aria-label="Next page"
                      disabled={busy || page === pages}
                      onClick={() => browse(page + 1)}
                    >
                      <ChevronRight />
                    </button>
                  </footer>
                </div>
              )}
            </>
          )}
        </main>
      )}{" "}
    </>
  );
}
