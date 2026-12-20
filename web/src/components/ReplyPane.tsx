import { useState } from "react";
import {
  ArrowUpRight,
  Check,
  Copy,
  LockKeyhole,
  PenLine,
  ShieldCheck,
  ShieldAlert,
} from "lucide-react";
import type { Analysis } from "../types";
import { Modal, money, dateLabel } from "./Shared";

export function ReplyPane({
  analysis: a,
  brand,
  pending,
  historic,
  log,
}: {
  analysis: Analysis;
  brand: string;
  pending: boolean;
  historic: boolean;
  log: (s: string) => void;
}) {
  const d = a.draft;
  const [review, open] = useState(false);
  const [approved, approve] = useState(false);
  const [clipboard, set] = useState<"idle" | "copied" | "failed">("idle");
  const [tone, choose] = useState("Original");
  const [intro, greet] = useState("");
  const [closing, sign] = useState("");
  const co = a.feasibility.selected;
  const examples: Record<string, [string, string]> = {
    Original: ["", ""],
    Warm: ["Hi team,", "Thanks again for your time!"],
    Formal: ["Dear team,", "Kind regards,"],
    Direct: ["Hello,", "Thank you."],
  };
  const text = [intro.trim(), d.brand_facing_text, closing.trim()].filter(Boolean).join("\n\n");
  // Personalization stays outside the server-validated commercial clause.
  const safe = (s: string) =>
    /^[a-z ,.‘’'!\n-]*$/i.test(s) &&
    s
      .split(/[^a-z]+/i)
      .every(
        (word) =>
          !word ||
          /^(hello|hi|hey|dear|good|morning|afternoon|evening|team|all|everyone|thank|thanks|you|for|the|your|time|again|so|much|very|best|kind|regards|warm|warmly|cheers|sincerely|many|with|we|appreciate|sharing|consideration|looking|forward|to|hearing|from|soon|opportunity|flexibility|feedback|this|us|and|have|a|great|day|week|collaboration|proposal|details|campaign)$/i.test(
            word,
          ),
      );
  const valid =
    safe(intro) &&
    safe(closing) &&
    (!a.signed_booking ||
      !(intro + " " + closing).toLowerCase().includes(a.signed_booking.brand.toLowerCase()));
  function edit(start: string, end: string, name = "Custom") {
    greet(start);
    sign(end);
    choose(name);
    approve(false);
    set("idle");
  }
  const ready = !pending && d.status === "ready_for_review" && d.input_version === a.input_version;
  const offer = a.feasibility.requested_days > 0;
  async function copy() {
    if (!approved || !valid || !ready || historic) return;
    try {
      await navigator.clipboard.writeText(text);
      log("Approved reply copied");
      set("copied");
    } catch {
      set("failed");
    }
  }
  return (
    <section className="panel reply" aria-live="polite">
      <div className="row spread">
        <h2>
          <PenLine />
          {ready
            ? "Suggested reply"
            : pending
              ? "Updating reply"
              : offer
                ? "Draft withdrawn"
                : "Reply on hold"}
        </h2>
        {ready && (
          <span className="muted row">
            <LockKeyhole />
            Private details excluded
          </span>
        )}
      </div>
      {!ready ? (
        <p className="note">
          {pending ? "Waiting for the current scenario." : d.internal_explanation}
        </p>
      ) : (
        <>
          <p className="draft">{valid ? text : d.brand_facing_text}</p>
          <div className="row spread actions">
            <span className="row muted">
              <ShieldCheck />
              {historic ? "Simulation only" : approved ? "Approved locally" : "Approval required"}
            </span>
            <button className="primary" onClick={() => open(true)}>
              {historic ? "Preview draft" : approved ? "View approval" : "Review draft"}
              <ArrowUpRight />
            </button>
          </div>
          {review && (
            <Modal title={historic ? "Preview only" : "Review reply"} close={() => open(false)}>
              <p>
                To <b>{brand}</b> · {historic ? "Simulated terms" : "Brand-facing text"}
              </p>
              {co && (
                <div className="compare">
                  <span>
                    Requested <b>{a.feasibility.requested_days} days</b>
                  </span>
                  <span>
                    Proposed <b>{co.exclusivity_days} days</b>
                  </span>
                  <span>
                    Unchanged{" "}
                    <b>
                      {money(co.fee)} · {dateLabel(co.launch)}
                    </b>
                  </span>
                </div>
              )}
              {!historic && (
                <div className="row tones">
                  {Object.keys(examples).map((name) => (
                    <button
                      key={name}
                      className="btn"
                      aria-pressed={tone === name}
                      onClick={() => edit(...examples[name], name)}
                    >
                      {name}
                    </button>
                  ))}
                </div>
              )}
              <div className="review-text">
                {!historic && (
                  <input
                    className="edit-line"
                    aria-label="Edit greeting"
                    placeholder="Add greeting…"
                    maxLength={90}
                    value={intro}
                    onChange={(e) => edit(e.target.value, closing)}
                  />
                )}
                <div>{d.brand_facing_text}</div>
                {!historic && (
                  <input
                    className="edit-line"
                    aria-label="Edit closing"
                    placeholder="Add closing…"
                    maxLength={90}
                    value={closing}
                    onChange={(e) => edit(intro, e.target.value)}
                  />
                )}
              </div>
              {!valid && (
                <p role="alert" className="error">
                  Use a simple greeting or closing such as “Hi team” or “Many thanks”. Names, new
                  terms and unsupported wording are blocked.
                </p>
              )}
              <details className="proof">
                <summary>Review evidence and locked terms</summary>
                <p>
                  The checked message is locked. Adjust commercial terms in the workspace. Personal
                  edits are local.
                </p>
                {a.thread
                  .filter((m) => m.deal_id === a.deal_id && m.visibility === "external")
                  .map((m) => (
                    <p key={m.id}>
                      <b>{m.speaker}</b> · {m.text}
                    </p>
                  ))}
              </details>
              <div className="review-note">
                <h3>
                  <LockKeyhole />
                  Internal reasoning
                </h3>
                <p>{d.internal_explanation}</p>
              </div>
              {historic ? (
                <p>Return to the original booking and current messages to approve a draft.</p>
              ) : (
                <>
                  <label className="confirm">
                    <input
                      type="checkbox"
                      disabled={!valid}
                      checked={approved}
                      onChange={(e) => {
                        approve(e.target.checked);
                        log(e.target.checked ? "Reply approved locally" : "Approval removed");
                        set("idle");
                      }}
                    />
                    I’ve reviewed the message and approve this version for copying.
                  </label>
                  <div className="row spread">
                    <span className="muted">Nothing will be sent.</span>
                    <button className="primary" disabled={!approved || !valid} onClick={copy}>
                      {clipboard === "copied" ? (
                        <>
                          <Check />
                          Copied
                        </>
                      ) : (
                        <>
                          <Copy />
                          Copy reply
                        </>
                      )}
                    </button>
                  </div>
                  {clipboard === "failed" && (
                    <p className="error">
                      <ShieldAlert />
                      Clipboard unavailable. Select the approved text above to copy it manually.
                    </p>
                  )}
                </>
              )}
            </Modal>
          )}
        </>
      )}
    </section>
  );
}
