import { createContext, useState } from "react";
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
  async function update(action: string) {
    working(action);
    notify("");
    try {
      const r = await fetch(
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
                  disabled={!!busy}
                  onClick={() => update("/engine")}
                >
                  <CloudDownload size={18} />
                  {busy === "/engine"
                    ? "Downloading and checking…"
                    : "Install Stockfish 19"}
                </button>
              ) : (
                <p>Install Stockfish on your PATH, then restart Tempo.</p>
              ))}
          </div>
          <label className="block font-semibold">
            AI coach · optional
            <select
              className="block w-full mt-2 p-2 border rounded-lg font-normal"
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
          {prefs.model !== "off" && (
            <div className="text-sm space-y-2">
              {!device.managed ? (
                <p>
                  Install{" "}
                  <a
                    className="underline"
                    href="https://ollama.com/download"
                    target="_blank"
                    rel="noreferrer"
                  >
                    Ollama
                  </a>
                  , start it and run{" "}
                  <code className="block bg-stone-100 p-2 mt-2">
                    ollama pull {prefs.model}
                  </code>
                </p>
              ) : (
                <p>Use a model installed in this workspace.</p>
              )}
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
                    disabled={!!busy}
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
          <p className="text-xs text-[#526860]">Tempo 0.10 beta · GPL-3.0-or-later · No warranty</p>
          {notice && <p role="status">{notice}</p>}
          <button
            className="w-full bg-[#185741] text-white py-3 rounded-xl font-semibold"
            disabled={!!busy}
            onClick={() => update("")}
          >
            {first ? "Continue to profile" : "Save and return"}
          </button>
        </section>
      </div>
    </main>
  );
}
