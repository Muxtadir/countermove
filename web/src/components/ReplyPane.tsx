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
import { Modal } from "./Shared";

export function ReplyPane({
  analysis: a,
  brand,
  pending,
  historic,
}: {
  analysis: Analysis;
  brand: string;
  pending: boolean;
  historic: boolean;
}) {
  const d = a.draft;
  const [review, open] = useState(false);
  const [approved, approve] = useState(false);
  const [clipboard, set] = useState<"idle" | "copied" | "failed">("idle");
  const ready = !pending && d.status === "ready_for_review" && d.input_version === a.input_version;
  const offer = a.feasibility.requested_days > 0;
  async function copy() {
    if (!approved || !ready || historic) return;
    try {
      await navigator.clipboard.writeText(d.brand_facing_text);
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
          <p className="draft">{d.brand_facing_text}</p>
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
              <div className="review-text">{d.brand_facing_text}</div>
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
                      checked={approved}
                      onChange={(e) => {
                        approve(e.target.checked);
                        set("idle");
                      }}
                    />
                    I’ve reviewed the message and approve this version for copying.
                  </label>
                  <div className="row spread">
                    <span className="muted">Nothing will be sent.</span>
                    <button className="primary" disabled={!approved} onClick={copy}>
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
