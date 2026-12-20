import {
  CircleAlert,
  CircleCheck,
  ArrowRight,
  CornerDownRight,
  TextSearch,
  MoveUpRight,
} from "lucide-react";
import type { Analysis, Evidence } from "../types";
import { TimelineLanes } from "./TimelineLanes";
import { dateLabel, term, money } from "./Shared";

const BLOCKER_LABEL: Record<string, string> = {
  exclusivity_conflict: "Exclusivity conflict",
  terms_cannot_coexist: "Terms cannot coexist",
  missing_brief: "Missing brief",
  uncertain_budget: "Uncertain budget",
  missing_approval: "Pending approval",
  overdue_assets: "Overdue assets",
  overdue_reply: "Reply overdue",
  unanswered_question: "Unanswered question",
  awaiting_promised_reply: "Awaiting a promised reply",
  needs_clarification: "Needs clarification",
  no_conflict: "No booking conflict",
};

export function Diagnosis({
  analysis: a,
  onPickEvidence: pick,
  onAdjust,
  owner,
  tools,
  pending,
}: {
  analysis: Analysis;
  onPickEvidence: (ev: Evidence) => void;
  onAdjust: () => void;
  owner: string;
  tools: React.ReactNode;
  pending: boolean;
}) {
  const d = a.diagnosis,
    f = a.feasibility,
    co = f.selected;
  const signed = a.signed_booking;
  const timeline = !!(f.requested_days && term(a, "launch_date")?.value);
  const overlap = d.blocker === "exclusivity_conflict";
  const choice = co && f.requested_days !== co.exclusivity_days;
  const title = co
    ? choice
      ? `Counter with ${co.exclusivity_days} days`
      : "Keep the requested terms"
    : a.action || (timeline ? "Reopen terms or decline" : "Verify the open items");
  const booking = f.hard_limits[0]?.source;
  const exclusive = term(a, "exclusivity_days")?.evidence;
  const first =
    exclusive?.find((e) => e.quote.includes(String(f.requested_days))) || exclusive?.[0];
  const floor =
    exclusive?.find((e) => e.quote.includes(String(f.min_days))) ||
    exclusive?.[exclusive.length - 1];
  return (
    <section className="panel diagnosis">
      <div className="row spread">
        <h2>
          {d.blocker === "no_conflict" ? (
            <CircleCheck className="good" />
          ) : (
            <CircleAlert className="warn" />
          )}
          {BLOCKER_LABEL[d.blocker] || d.blocker}
        </h2>
        <span className="owner">
          {owner === "manager" ? "Your turn" : owner === "brand" ? "Brand’s turn" : owner}
        </span>
      </div>
      <p className="summary">
        {overlap && signed && booking && first && floor ? (
          <>
            The requested{" "}
            <button className="source" onClick={() => pick(first)}>
              {f.requested_days} days of {signed.category} exclusivity
            </button>{" "}
            overlap the{" "}
            <button className="source" onClick={() => pick(booking)}>
              signed {signed.brand} booking
            </button>{" "}
            on {dateLabel(signed.launch)}. The brand will consider{" "}
            <button className="source" onClick={() => pick(floor)}>
              at least {f.min_days} days
            </button>
            .
          </>
        ) : (
          d.summary
        )}
      </p>
      {d.unknowns.length > 0 && (
        <p className="unknowns">Check {d.unknowns.join(", ").replace(/_/g, " ")}.</p>
      )}
      {a.rejected_quotes > 0 && (
        <p className="unknowns">{a.rejected_quotes} unverified citations removed.</p>
      )}
      {timeline && <TimelineLanes analysis={a} pick={pick} />}
      {!timeline &&
        d.evidence.map((e, i) => (
          <button className="citation" key={i} onClick={() => pick(e)}>
            <TextSearch />“{e.quote}” <MoveUpRight />
          </button>
        ))}
      {pending ? (
        <p role="status" className="note">
          Rechecking terms…
        </p>
      ) : (
        <div className={"recommend " + (!co && timeline ? "blocked" : "")}>
          <span className="icon-tile">
            <CornerDownRight />
          </span>
          <div>
            <strong>{title}</strong>
            {co && (
              <p>
                {money(co.fee)} · Launch {dateLabel(co.launch)}
                {co.exclusivity_days > 0 && (
                  <> · Exclusive through {dateLabel(co.exclusivity_end_inclusive)}</>
                )}
              </p>
            )}
            {!co && timeline && (
              <p>
                {signed &&
                f.min_days > 0 &&
                term(a, "launch_date")?.value &&
                signed.launch >= term(a, "launch_date")!.value! ? (
                  <>
                    Only{" "}
                    {Math.round(
                      (Date.parse(signed.launch) - Date.parse(term(a, "launch_date")!.value!)) /
                        86400000,
                    )}{" "}
                    days are clear before {signed.brand}. The brand requires {f.min_days}.
                  </>
                ) : (
                  f.conflicting_facts[0]
                )}
              </p>
            )}
          </div>
          {co && a.backend === "fixture" && (
            <button className="link adjust" onClick={onAdjust}>
              Adjust <ArrowRight />
            </button>
          )}
        </div>
      )}
      {tools}
    </section>
  );
}
