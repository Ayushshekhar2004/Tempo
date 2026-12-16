import { apiFetch } from "./session";
import { createContext, useEffect, useState } from "react";
import { CheckCircle2, Cpu, CloudDownload, ShieldCheck } from "lucide-react";
import { Artwork } from "./Artwork";

export type Device = {
  system: string;
  arch: string;
  ram: number;
  recommended: string;
  engine: boolean;
  supported: boolean;
  settings: { model: string; auto: boolean };
  managed: boolean;
  external: boolean;
  aiSupported: boolean;
  runtimeBytes: number;
  modelBytes: Record<string, number>;
};
type Install = {
  status: "idle" | "running" | "ready" | "error" | "cancelled";
  model: string | null;
  message?: string;
  completed?: number;
  total?: number;
};

export const DeviceContext = createContext<Device | null>(null);
export function Setup({
  device,
  done,
  first,
}: {
  device: Device;
  done: (d: Device) => void;
  first: boolean;
}) {
  const [engine, installed] = useState(device.engine);
  const [prefs, choose] = useState(device.settings);
  const [busy, working] = useState("");
  const [notice, notify] = useState("");
  const [confirm, confirmClear] = useState(false);
  const [job, setJob] = useState<Install>();
  const installing = job?.status === "running";
  const locked = !!busy || installing;
  const target = installing && job.model ? job.model :
    prefs.model === "off" ? device.recommended : prefs.model;
  const verified = job?.status === "ready" && job.model === target;
  const needsSetup = prefs.model !== "off" && prefs.model !== device.settings.model && !verified;

  useEffect(() => {
    if (busy === "ai" || (job && !installing)) return;
    let closed = false;
    const timer = window.setTimeout(async () => {
      try {
        const response = await apiFetch("/api/setup/ai");
        if (!response.ok) throw Error();
        const current: Install = await response.json();
        if (closed) return;
        setJob(current);
        if (current.model && installing && current.status === "ready") {
          const model = current.model;
          choose((old) => ({ ...old, model }));
        }
      } catch {
        if (!closed) setJob({ status: "error", model: null,
          message: "Lost contact with Tempo. Reopen settings to check progress." });
      }
    }, job ? 600 : 0);
    return () => { closed = true; window.clearTimeout(timer); };
  }, [job, installing, busy]);

  async function installAI(cancel = false) {
    working("ai");
    notify("");
    try {
      const r = await apiFetch("/api/setup/ai" + (cancel ? "" : "?model=" + encodeURIComponent(target)),
        { method: cancel ? "DELETE" : "POST" });
      const data = await r.json();
      if (!r.ok) throw Error(data.detail || "AI setup unavailable.");
      setJob(data);
      if (cancel) choose(device.settings);

    } catch (e) {
      notify(e instanceof Error ? e.message : "Please retry.");
    } finally {
      working("");
    }
  }

  async function update(action: string) {
    working(action);
    notify("");
    try {
      const r = await apiFetch(
        "/api/setup" + action,
        action
          ? { method: action === "/engine" ? "POST" : "DELETE" }
          : {
              method: "PUT",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(prefs),
            },
      );
      const data = await r.json();
      if (!r.ok) throw Error(data.detail || "Settings unavailable.");
      if (!action) done(data);
      else if (action === "/engine") {
        installed(data.engine);
        notify("Stockfish is ready.");
      } else {
        confirmClear(false);
        notify("Saved explanations cleared.");
      }
    } catch (e) {
      notify(e instanceof Error ? e.message : "Please retry.");
    } finally {
      working("");
    }
  }
  const names: Record<string, string> = {
    off: "Off",
    "qwen3:1.7b": "Qwen3 1.7B",
    "qwen3:4b-instruct": "Qwen3 4B",
    "qwen3:8b": "Qwen3 8B · experimental",
  };
  return (
    <main className="w-[92%] max-w-4xl mx-auto my-auto pb-10">
      <div className="bg-white rounded-3xl border border-black/5 shadow-md overflow-hidden grid md:grid-cols-[36%_1fr]">
        <div className="relative min-h-40">
          <Artwork />
        </div>
        <section className="p-6 sm:p-9 space-y-5">
          <h1 className="text-4xl">
            {first ? "Set up Tempo" : "Local settings"}
          </h1>
          <p className="flex items-center gap-2 text-sm">
            <Cpu size={18} />
            {device.system} · {device.arch} ·{" "}
            {device.ram ? device.ram + " GB RAM" : "Memory unknown"}
          </p>
          <div className="border-y border-stone-200 py-4 space-y-2">
            <b className="flex items-center gap-2">
              Stockfish {engine && <CheckCircle2 size={17} />}
            </b>
            <p className="text-sm">
              {engine
                ? "Installed · Ready for local reviews and puzzles."
                : "Install the engine to analyze games and generate puzzles. You can skip this and replay games offline."}
            </p>
            {!engine &&
              (device.supported ? (
                <button
                  className="bg-[#eff4ed] font-semibold text-sm rounded-lg p-3 flex items-center gap-2"
                  disabled={locked}
                  onClick={() => update("/engine")}
                >
                  <CloudDownload size={18} />
                  {busy === "/engine"
                    ? "Downloading and checking…"
                    : "Install Stockfish 19"}
                </button>
              ) : (
                <p>Set STOCKFISH_PATH to a trusted absolute path and restart.</p>
              ))}
          </div>
          <label className="block font-semibold">
            AI coach · optional
            <select
              className="block w-full mt-2 p-2 border rounded-lg font-normal"
              disabled={locked || !job}
              value={prefs.model}
              onChange={(e) => choose({ ...prefs, model: e.target.value })}
            >
              {Object.entries(names).map(([v, name]) => (
                <option key={v} value={v}>
                  {name}
                  {v === device.recommended
                    ? " · suggested for this device"
                    : ""}
                </option>
              ))}
            </select>
          </label>
          {target !== "off" ? (
            <div className="rounded-xl bg-[#eff4ed] p-4 space-y-3 text-sm">
              {installing ? (
                <>
                  <p role="status" className="font-semibold">{names[target]} · {job.message}</p>
                  <progress className="w-full accent-[#185741]"
                    aria-label="AI setup progress"
                    max={job.total || 1}
                    value={job.total ? job.completed ?? 0 : undefined} />
                  {!!job.total && <p>{Math.floor((job.completed ?? 0) / 1e6)} of {Math.ceil(job.total / 1e6)} MB</p>}
                  <button className="underline" disabled={!!busy} onClick={() => installAI(true)}>
                    {busy ? "Cancelling…" : "Cancel setup"}
                  </button>
                </>
              ) : verified && prefs.model !== "off" ? (
                <p role="status" className="flex gap-2 items-center text-[#185741]">
                  <CheckCircle2 size={18} /> {names[target]} is ready. Save to enable coaching.
                </p>
              ) : (
                <>
                  <p>
                    {target === device.recommended ? "Recommended for this computer" : "Selected model"} · {names[target]}
                  </p>
                  <p>
                    {device.external ? "Uses your external Ollama server." : device.managed ? "Uses Tempo’s local Ollama." : device.aiSupported
                      ? "Installs a private copy of Ollama for Tempo."
                      : "External Ollama requires explicit opt-in. See the setup guide."}{" "}
                    Existing models are reused. Allow about {((device.modelBytes[target] +
                      (device.managed || device.external || !device.aiSupported ? 0 : device.runtimeBytes)) / 1e9).toFixed(1)} GB
                    for a full download.
                  </p>
                  <button disabled={locked || !job}
                    onClick={() => installAI()}
                    className="flex items-center gap-2 px-4 py-3 rounded-xl bg-[#185741] text-white font-semibold disabled:opacity-60">
                    <CloudDownload size={18} />
                    {busy === "ai" ? "Checking…" : "Set up " + names[target]}
                  </button>
                </>
              )}
              {job?.status === "error" && <p role="alert" className="text-red-800">{job.message}</p>}
              {job?.status === "cancelled" && <p role="status">{job.message}</p>}
              {needsSetup && !installing && (
                <button className="underline" onClick={() => choose({model: "off", auto: false})}>
                  Continue without AI
                </button>
              )}
            </div>
          ) : <p className="text-sm">AI is optional. For this device we recommend leaving it off.</p>}
          {prefs.model !== "off" && (
            <div className="text-sm space-y-2">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={prefs.auto}
                  onChange={(e) => choose({ ...prefs, auto: e.target.checked })}
                />
                Automatically explain moves and save answers locally
              </label>
            </div>
          )}
          <div className="flex gap-2 text-sm">
            <ShieldCheck size={20} className="shrink-0" />
            <p>
              Games and analysis stay on this computer. Sync sends your username
              to Chess.com. Coaching uses local Ollama. No usage tracking.
            </p>
          </div>
          {!first && (
            <div className="text-sm">
              {confirm ? (
                <>
                  <p>
                    Remove cached explanations for every profile? This cannot be
                    undone.
                  </p>
                  <button
                    disabled={locked}
                    className="underline text-red-800 mr-4"
                    onClick={() => update("/explanations")}
                  >
                    Remove all
                  </button>
                  <button onClick={() => confirmClear(false)}>Cancel</button>
                </>
              ) : (
                <button
                  className="underline"
                  onClick={() => confirmClear(true)}
                >
                  Clear saved AI explanations
                </button>
              )}
            </div>
          )}
          <p className="text-xs text-[#526860]">Tempo 0.12 beta · GPL-3.0-or-later · No warranty</p>
          {notice && <p role="status">{notice}</p>}
          <button
            className="w-full bg-[#185741] text-white py-3 rounded-xl font-semibold"
            disabled={locked || needsSetup || !job}
            onClick={() => update("")}
          >
            {first ? "Continue to profile" : "Save and return"}
          </button>
        </section>
      </div>
    </main>
  );
}
