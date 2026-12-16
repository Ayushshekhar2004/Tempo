import { apiFetch } from "./session";
import { useState, useEffect, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRight, UserRound, HardDrive } from "lucide-react";
import { Artwork } from "./Artwork";
import "./style.css";
import { Setup, DeviceContext, type Device } from "./Setup";
import { History } from "./History";

function App() {
  const [device, setDevice] = useState<Device>();
  const [setup, configure] = useState(false);
  const [name, setName] = useState("");
  const [saved, setSaved] = useState("");
  const [editing, edit] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  async function profile(value?: string) {
    setBusy(true);
    setError("");
    try {
      const res = await apiFetch(
        "/api/profile",
        value
          ? {
              method: "PUT",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ username: value }),
            }
          : {},
      );
      if (!res.ok) throw Error();
      const username = (await res.json())?.username ?? "";
      if (!value) {
        const response = await apiFetch("/api/setup");
        if (!response.ok) throw Error();
        setDevice(await response.json());
        configure(!username);
      }
      setSaved(username);
      setName(username);
      edit(!username);
    } catch {
      setError(
        "Could not reach the local database. Check the server and try again.",
      );
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    void profile();
  }, []);
  function submit(event: FormEvent) {
    event.preventDefault();
    void profile(name.trim());
  }
  const button =
    "flex items-center justify-center gap-3 rounded-xl bg-[#185741] hover:bg-[#103f30] w-full py-4 font-semibold text-white";
  return (
    <div className="min-h-dvh flex flex-col">
      {(setup || !saved || editing) && (
        <header className="mx-auto flex w-[90%] max-w-6xl items-center justify-between py-6">
          <strong className="flex items-center gap-2 text-3xl tracking-tight">
            <img src="/tempo.svg" alt="" width={44} />
            Tempo
          </strong>
          <span className="flex gap-2 text-sm items-center">
            <HardDrive size={17} />
            Local workspace
          </span>
        </header>
      )}
      {setup && device ? (
        <Setup
          device={device}
          first={!saved}
          done={(d) => {
            setDevice(d);
            configure(false);
          }}
        />
      ) : saved && !editing ? (
        <DeviceContext.Provider value={device ?? null}>
          <History
            username={saved}
            onEdit={() => edit(true)}
            settings={() => configure(true)}
          />
        </DeviceContext.Provider>
      ) : (
        <main className="grow grid place-items-center px-5 pb-14">
          <div className="grid md:grid-cols-[45%_55%] w-full max-w-[980px] rounded-3xl overflow-hidden bg-white shadow-[0_18px_60px_#17392a10] border border-black/5">
            <div className="relative min-h-56 md:min-h-[510px]">
              <Artwork />
            </div>
            <section className="flex flex-col justify-center p-7 sm:p-12 lg:p-16">
              <div className="text-xs uppercase tracking-[.18em] font-bold text-[#a14b1c] mb-4">
                Player profile
              </div>
              <h1 className="text-4xl lg:text-5xl tracking-tight break-all">
                {editing
                  ? saved
                    ? "Edit your profile"
                    : "Welcome to Tempo"
                  : saved || (error ? "Connection issue" : "Loading…")}
              </h1>
              {editing ? (
                <form onSubmit={submit}>
                  <p className="mt-4 mb-7 text-[#56665f]">
                    Save your username, then sync your public Chess.com games to
                    this device.
                  </p>
                  <label
                    className="block text-sm font-semibold mb-2"
                    htmlFor="username"
                  >
                    Chess.com username
                  </label>
                  <div className="flex gap-3 border border-[#bbc9c2] focus-within:ring-2 rounded-xl px-4 py-3.5 items-center mb-5">
                    <UserRound size={20} />
                    <input
                      id="username"
                      autoCapitalize="none"
                      autoComplete="off"
                      className="outline-none w-full min-w-0"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      required
                      maxLength={64}
                      pattern="[a-zA-Z0-9_\-]+"
                      title="Letters, numbers, hyphens and underscores only"
                      placeholder="Enter username"
                    />
                  </div>
                  <button className={button} disabled={busy}>
                    {busy ? "Saving…" : "Save profile"}
                    <ArrowRight size={18} />
                  </button>
                  {saved && (
                    <button
                      type="button"
                      className="w-full pt-4"
                      disabled={busy}
                      onClick={() => {
                        setName(saved);
                        edit(false);
                        setError("");
                      }}
                    >
                      Cancel
                    </button>
                  )}
                </form>
              ) : (
                error && (
                  <button
                    className={button + " mt-5"}
                    onClick={() => profile()}
                  >
                    Retry
                  </button>
                )
              )}
              {error && (
                <p className="mt-4 text-red-800" role="alert">
                  {error}
                </p>
              )}
            </section>
          </div>
        </main>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
