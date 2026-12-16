import { apiFetch } from "./session";
import { DeviceContext } from "./Setup";
import { useContext, useEffect, useRef, useState } from "react";
import { MessagesSquare, Send, Square } from "lucide-react";

type Turn = { question: string; answer: string };
type Context = { url?: string; ply?: number; limit?: number; label: string };

class Busy extends Error {}
async function streamAnswer(
  body: object,
  signal: AbortSignal,
  onText: (value: string) => void,
) {
  const response = await apiFetch("/api/coach", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    const data = await response.json();
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Please try a shorter question.",
    );
  }
  if (!response.body) throw Error("No response from the coach.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let answer = "",
    buffer = "",
    complete = false;
  while (true) {
    const chunk = await reader.read();
    if (chunk.done) break;
    buffer += chunk.value;
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (!line) continue;
      const packet = JSON.parse(line);
      if (packet.busy) throw new Busy(packet.error);
      if (packet.error) throw Error(packet.error);
      if (packet.text) {
        answer += packet.text;
        onText(answer);
      }
      if (packet.done) complete = true;
    }
  }
  if (!answer || !complete) throw Error("Response interrupted. Try again.");

  return answer;
}

export function AutoExplanation({
  url,
  ply,
  reason,
}: {
  url: string;
  ply: number;
  reason: string;
}) {
  const auto = useContext(DeviceContext)?.settings.auto;
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [attempt, retry] = useState(0);
  useEffect(() => {
    if (!auto) return;
    const controller = new AbortController();
    let timer: number,
      retries = 0;
    async function load() {
      try {
        await streamAnswer(
          { url, ply, automatic: true, question: "Explain" },
          controller.signal,
          setAnswer,
        );
      } catch (e) {
        if (controller.signal.aborted) return;
        if (e instanceof Busy && retries++ < 45) {
          timer = window.setTimeout(load, 800);
          return;
        }
        setError(e instanceof Error ? e.message : "Coach unavailable.");
      }
    }
    timer = window.setTimeout(load, 420);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [url, ply, attempt, auto]);
  return (
    <div className="auto-note" aria-label="Move explanation" tabIndex={0}>
      <b>Tempo · </b>
      {reason}
      {auto && (
        <p className="mt-1">
          <b>Qwen · </b>
          {error ? (
            <>
              {error}{" "}
              <button
                className="underline"
                onClick={() => {
                  setError("");
                  setAnswer("");
                  retry((n) => n + 1);
                }}
              >
                Retry
              </button>
            </>
          ) : (
            answer || "Preparing explanation…"
          )}
        </p>
      )}
    </div>
  );
}

export function Coach({ label, ...context }: Context) {
  const model = useContext(DeviceContext)?.settings.model;
  const [text, write] = useState("");
  const [history, save] = useState<Turn[]>([]);
  const [pending, update] = useState<Turn>();
  const [error, warn] = useState("");
  const controller = useRef<AbortController | null>(null);
  const chat = useRef<HTMLDivElement>(null);
  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => {
    const box = chat.current;
    if (box) box.scrollTop = box.scrollHeight;
  }, [pending, history]);
  const prompts = context.url
    ? [
        context.ply
          ? "Explain the last move"
          : "How should I approach this position?",
        "What should I check next?",
      ]
    : [
        "What should I practice first?",
        "Compare my play by color",
        "Give me a 15-minute drill",
      ];
  async function ask(raw: string) {
    const question = raw.trim();
    if (!question || controller.current) return;
    const task = new AbortController();
    controller.current = task;
    write("");
    warn("");
    update({ question, answer: "" });
    try {
      const answer = await streamAnswer(
        { ...context, question, history: history.slice(-2) },
        task.signal,
        (answer) => update({ question, answer }),
      );
      save((old) => [...old, { question, answer: answer.slice(0, 1600) }]);
    } catch (e) {
      write(question);
      if (!task.signal.aborted)
        warn(e instanceof Error ? e.message : "Unable to reach Tempo.");
    } finally {
      controller.current = null;
      update(undefined);
    }
  }
  if (!model || model === "off") return null;
  return (
    <section
      className="rounded-2xl bg-white border border-[#dce6db] p-5 my-5"
      aria-label="AI coach"
    >
      <div className="flex items-center gap-2 flex-wrap">
        <MessagesSquare size={21} />
        <h2 className="text-lg font-semibold">Ask your coach</h2>
        <span className="text-xs bg-[#eef4ed] rounded-full px-3 py-1">
          Local · {model === "qwen3:1.7b" ? "Qwen3 1.7B" : model === "qwen3:8b" ? "Qwen3 8B" : "Qwen3 4B"}
        </span>
        {history.length > 0 && !pending && (
          <button
            className="ml-auto underline text-sm"
            onClick={() => {
              save([]);
              warn("");
            }}
          >
            Clear chat
          </button>
        )}
      </div>
      <p className="mt-1 text-sm">
        {label} · AI explanations can be wrong. Check lines against Stockfish.
      </p>
      <div ref={chat} className="max-h-80 overflow-y-auto">
        {[...history, ...(pending ? [pending] : [])].map((turn, i) => (
          <div key={i} className="text-sm mt-4 break-words">
            <p className="font-semibold">{turn.question}</p>
            <p className="mt-1 whitespace-pre-wrap leading-relaxed">
              {turn.answer || "Preparing your answer on this device…"}
            </p>
          </div>
        ))}
      </div>
      {error && (
        <p role="alert" className="text-red-800 mt-2">
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2 my-3">
        {prompts.map((q) => (
          <button
            key={q}
            disabled={!!pending}
            onClick={() => ask(q)}
            className="text-sm rounded-xl bg-[#eff4ed] hover:bg-emerald-100 py-2 px-3"
          >
            {q}
          </button>
        ))}
      </div>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          ask(text);
        }}
      >
        <input
          aria-label="Ask a chess question"
          placeholder="Ask a chess question…"
          disabled={!!pending}
          maxLength={400}
          value={text}
          onChange={(e) => write(e.target.value)}
          className="min-w-0 flex-1 border border-stone-300 rounded-xl py-2 px-3"
        />
        {pending ? (
          <button
            key="stop"
            type="button"
            aria-label="Stop answer"
            className="p-3 rounded-xl bg-stone-100"
            onClick={() => controller.current?.abort()}
          >
            <Square size={17} />
          </button>
        ) : (
          <button
            key="send"
            aria-label="Send question"
            className="p-3 rounded-xl bg-[#185741] text-white disabled:opacity-50"
            disabled={!text.trim()}
          >
            <Send size={17} />
          </button>
        )}
      </form>
    </section>
  );
}
