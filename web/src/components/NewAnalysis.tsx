import { useEffect, useRef, useState } from "react";
import { LockKeyhole, Plus, X, ArrowRight } from "lucide-react";
import type { Analysis, CustomThread, Provider } from "../types";
import { analyzeCustom } from "../api";
import { Modal } from "./Shared";

const example: CustomThread = {
  brand: "Oriel",
  creator: "Iris Chen",
  as_of: "2026-12-17",
  turns: [
    {
      speaker: "brand",
      text: "We can offer $8,500 for one Reel on 2027-03-01. We need 60 days of skincare exclusivity starting on launch. We can accept at least 21 days.",
    },
  ],
  booking: {
    brand: "Petal",
    category: "skincare",
    launch: "2027-04-08",
    fee: 9000,
    exclusivity_days: 0,
  },
};

export function NewAnalysis({
  initial,
  provider,
  close,
  finish,
  checking,
}: {
  initial: CustomThread | null;
  provider: Provider | null;
  close: () => void;
  checking: (input: CustomThread) => void;
  finish: (input: CustomThread, analysis: Analysis) => void;
}) {
  const [input, update] = useState<CustomThread>(initial || example);
  const [busy, loading] = useState(false);
  const [error, report] = useState("");
  const [paste, write] = useState("");
  const [pasting, toggle] = useState(false);
  const [live, useProvider] = useState(false);
  const controller = useRef<AbortController>();
  useEffect(() => () => controller.current?.abort(), []);
  const { turns, booking } = input;
  function change(values: Partial<CustomThread>) {
    update({ ...input, ...values });
    report("");
  }
  function split() {
    const lines = paste.trim().split(/\r?\n[ \t]*(?=(?:brand|manager):)/i);
    const messages = lines.map((line) => ({
      speaker: /^manager:/i.test(line) ? ("manager" as const) : ("brand" as const),
      text: line.replace(/^(brand|manager):\s*/i, "").trim(),
    }));
    if (messages.length > 10 || messages.some((m) => !m.text || m.text.length > 4000)) {
      report("Paste up to ten non-empty messages, each under 4,001 characters.");
      return;
    }
    change({ turns: messages });
    toggle(false);
    write("");
    useProvider(false);
  }
  const local = provider === "ollama";
  const name =
    provider === "groq"
      ? "Groq"
      : local
        ? "Llama 2"
        : provider === "openai"
          ? "OpenAI"
          : "Anthropic";
  async function run(offline = false) {
    if (busy || pasting) return;
    checking(input);
    const request = new AbortController();
    controller.current = request;
    const timeout = setTimeout(() => request.abort("timeout"), 125000);
    loading(true);
    report("");
    try {
      const result = await analyzeCustom(input, live && !offline ? provider : null, request.signal);
      if (!request.signal.aborted) finish(input, result);
    } catch (e) {
      if (request.signal.reason === "timeout") report("Request timed out. Try again.");
      else if (!request.signal.aborted)
        report(e instanceof Error ? e.message : "Analysis unavailable.");
    } finally {
      clearTimeout(timeout);
      loading(false);
    }
  }
  return (
    <Modal title={initial ? "Edit thread" : "New analysis"} close={close}>
      <p>
        Use synthetic data only. Never enter private emails, contact details or credentials. Edit
        the sample or start fresh. This analysis lasts until you switch deals or reload.
      </p>
      <form
        className="intake"
        onSubmit={(e) => {
          e.preventDefault();
          void run();
        }}
      >
        <fieldset disabled={busy}>
          <div className="row spread">
            <button className="link" type="button" onClick={() => change(example)}>
              Load example
            </button>
            <button
              className="link"
              type="button"
              onClick={() =>
                change({
                  brand: "",
                  creator: "",
                  turns: [{ speaker: "brand", text: "" }],
                  booking: null,
                })
              }
            >
              Clear fields
            </button>
          </div>
          <div className="fields">
            <label>
              Brand
              <input
                required
                maxLength={50}
                value={input.brand}
                onChange={(e) => change({ brand: e.target.value })}
              />
            </label>
            <label>
              Creator
              <input
                required
                maxLength={50}
                value={input.creator}
                onChange={(e) => change({ creator: e.target.value })}
              />
            </label>
          </div>
          <label>
            Conversation date
            <input
              required
              type="date"
              min="2000-01-01"
              max="2100-12-31"
              value={input.as_of}
              onChange={(e) => change({ as_of: e.target.value })}
            />
          </label>
          <button type="button" className="link" onClick={() => toggle(!pasting)}>
            {pasting ? "Cancel paste" : "Paste email or thread"}
          </button>
          {pasting && (
            <div className="paste">
              <p>
                Start each message on a new line with Brand: or Manager: or paste one brand email.
                This replaces the messages below.
              </p>
              <textarea
                aria-label="Paste conversation"
                value={paste}
                onChange={(e) => write(e.target.value)}
                placeholder={"Brand: Can you share a quote?\nManager: Could you send the brief?"}
              />
              <button type="button" className="btn" disabled={!paste.trim()} onClick={split}>
                Use conversation
              </button>
            </div>
          )}
          {turns.map((turn, i) => {
            const edit = (patch: Partial<typeof turn>) =>
              change({ turns: turns.map((t, j) => (j === i ? { ...t, ...patch } : t)) });
            return (
              <div key={i}>
                <div className="row spread">
                  <select
                    aria-label={"Sender " + (i + 1)}
                    value={turn.speaker}
                    onChange={(e) => edit({ speaker: e.target.value as typeof turn.speaker })}
                  >
                    <option value="brand">Brand</option>
                    <option value="manager">Manager</option>
                  </select>
                  {turns.length > 1 && (
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label="Remove message"
                      onClick={() => change({ turns: turns.filter((_, j) => j !== i) })}
                    >
                      <X />
                    </button>
                  )}
                </div>
                <textarea
                  required
                  aria-label={"Message " + (i + 1)}
                  value={turn.text}
                  maxLength={4000}
                  onChange={(e) => edit({ text: e.target.value })}
                />
              </div>
            );
          })}
          {turns.length < 10 && (
            <button
              className="link"
              type="button"
              onClick={() => change({ turns: [...turns, { speaker: "brand", text: "" }] })}
            >
              <Plus />
              Add message
            </button>
          )}
          <label className="row">
            <input
              type="checkbox"
              checked={!!booking}
              onChange={(e) =>
                change({
                  booking: e.target.checked
                    ? { brand: "", category: "", launch: input.as_of, fee: 0, exclusivity_days: 0 }
                    : null,
                })
              }
            />
            <LockKeyhole />
            Include a signed booking
          </label>
          {booking && (
            <div className="fields private-fields">
              <label>
                Signed brand
                <input
                  required
                  maxLength={50}
                  value={booking.brand}
                  onChange={(e) => change({ booking: { ...booking, brand: e.target.value } })}
                />
              </label>
              <label>
                Category
                <input
                  required
                  maxLength={50}
                  value={booking.category}
                  onChange={(e) => change({ booking: { ...booking, category: e.target.value } })}
                />
              </label>
              <label>
                Post date
                <input
                  required
                  type="date"
                  min="2000-01-01"
                  max="2100-12-31"
                  value={booking.launch}
                  onChange={(e) => change({ booking: { ...booking, launch: e.target.value } })}
                />
              </label>
              <label>
                Signed fee ($)
                <input
                  required
                  type="number"
                  min="0"
                  max="999999999"
                  value={booking.fee}
                  onChange={(e) =>
                    change({ booking: { ...booking, fee: e.target.valueAsNumber || 0 } })
                  }
                />
              </label>
              <label>
                Exclusivity (days)
                <input
                  required
                  type="number"
                  min="0"
                  max="3660"
                  value={booking.exclusivity_days}
                  onChange={(e) =>
                    change({
                      booking: { ...booking, exclusivity_days: e.target.valueAsNumber || 0 },
                    })
                  }
                />
              </label>
            </div>
          )}
          {provider && (
            <label className="row consent">
              <input
                type="checkbox"
                checked={live}
                onChange={(e) => useProvider(e.target.checked)}
              />
              Use {name} for this analysis
            </label>
          )}
          <p>
            {live
              ? local
                ? "Llama 2 reads the external messages on this Mac. Local checks verify terms. The signed booking stays outside the model."
                : "Share external messages, sender labels and date with " +
                  name +
                  (provider === "groq"
                    ? " for this analysis. Up to two retries may follow a failed attempt. The signed booking and creator field stay local. Use synthetic data only."
                    : " once. The linked booking and creator field stay local. Provider charges may apply.")
              : "Local rules recognize explicit offers like the example and common blockers. Unclear wording goes to review. No model call."}
          </p>
          {error && (
            <div role="alert" className="error">
              {error}
              {live && (
                <button
                  className="link"
                  type="button"
                  onClick={() => {
                    useProvider(false);
                    void run(true);
                  }}
                >
                  Analyze offline instead
                </button>
              )}
            </div>
          )}
          <button type="submit" disabled={pasting} className="primary">
            {busy
              ? live
                ? "Waiting for " + name + "…"
                : "Checking terms…"
              : live
                ? "Approve & analyze with " + name
                : "Analyze locally"}{" "}
            <ArrowRight />
          </button>
        </fieldset>
      </form>
    </Modal>
  );
}
