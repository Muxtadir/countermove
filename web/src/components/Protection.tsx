import { useState } from "react";
import {
  GitFork,
  ArrowDown,
  ArrowUpRight,
  ShieldCheck,
  LockKeyhole,
  Waypoints,
} from "lucide-react";
import type { Analysis, Evidence, QueueDeal } from "../types";
import { Avatar, BrandIcon, Modal, dateLabel, money, term } from "./Shared";

export function Protection({
  a,
  deal,
  pick,
  choose,
  lab,
}: {
  a: Analysis;
  deal: QueueDeal;
  pick: (e: Evidence) => void;
  choose?: (days: number) => void;
  lab: () => void;
}) {
  const [panel, open] = useState<"map" | "options" | null>(null);
  const [node, focus] = useState<"request" | "booking" | "conflict">("conflict");
  const f = a.feasibility,
    b = a.signed_booking,
    launch = term(a, "launch_date")?.value;
  const e = term(a, "exclusivity_days")?.evidence;
  if (!launch || !f.requested_days || !e?.length) return null;
  const linked = f.hard_limits[0]?.source;
  const conflict = !!f.conflicting_facts.length;
  const best = f.best,
    min = f.feasible_days[0];
  const fee = term(a, "fee")?.value;
  const show = (ev: Evidence) => {
    open(null);
    pick(ev);
  };
  const options = [
    ...new Set([best?.exclusivity_days, min].filter((n): n is number => n !== undefined)),
  ];
  const quote = node === "booking" ? linked : node === "request" ? e[0] : null;
  const candidateEnd = new Date(Date.parse(launch) + (f.requested_days - 1) * 86400000)
    .toISOString()
    .slice(0, 10);
  return (
    <>
      <div className="protection row">
        {b && linked && (
          <button
            className="link"
            onClick={() => {
              focus("conflict");
              open("map");
            }}
          >
            <Waypoints />
            Conflict map
          </button>
        )}
        <button className="link" onClick={() => open("options")}>
          <GitFork />
          {options.length > 1 ? "Compare alternatives" : "Review constraints"}
        </button>
      </div>
      {panel && (
        <Modal
          title={panel === "map" ? "Cross-deal conflict map" : "Negotiation alternatives"}
          close={() => open(null)}
        >
          {panel === "map" && b && linked && (
            <>
              <div className="map">
                <div className="row">
                  <Avatar name={deal.creator} />
                  <b>{deal.creator}</b>
                </div>
                <ArrowDown />
                <div className="nodes">
                  <button aria-pressed={node === "request"} onClick={() => focus("request")}>
                    <BrandIcon brand={deal.brand} />
                    <b>{deal.brand}</b>
                    <span>
                      {deal.campaign} · {fee && money(+fee)} proposed
                    </span>
                    <span>
                      {dateLabel(launch)} – {dateLabel(candidateEnd, true)}
                    </span>
                  </button>
                  <button aria-pressed={node === "booking"} onClick={() => focus("booking")}>
                    <BrandIcon brand={b.brand} />
                    <b>{b.brand}</b>
                    <span>
                      {b.category} · {money(b.fee)} signed
                    </span>
                    <span>{dateLabel(b.launch, true)}</span>
                  </button>
                </div>
                <button
                  className={"edge " + (conflict ? "risk" : "")}
                  aria-pressed={node === "conflict"}
                  onClick={() => focus("conflict")}
                >
                  {conflict ? "Overlapping obligations" : "No overlap"} · {b.category}
                </button>
              </div>
              {quote ? (
                <button className="citation" onClick={() => show(quote)}>
                  “{quote.quote}” <ArrowUpRight />
                </button>
              ) : (
                <>
                  {f.conflicting_facts.map((text) => (
                    <p key={text}>{text}</p>
                  ))}
                  <h3>
                    <ShieldCheck />
                    Deal protection
                  </h3>
                  <p>
                    {conflict
                      ? "The requested term puts the " +
                        money(b.fee) +
                        " signed booking in conflict. This is contract value, not a loss estimate."
                      : "The signed booking is clear of this request."}{" "}
                    {best
                      ? "A " +
                        best.exclusivity_days +
                        "-day term preserves the " +
                        money(best.fee) +
                        " opportunity."
                      : "Reopen terms or decline. No permitted term fits."}
                  </p>
                  <button className="link" onClick={() => show(linked)}>
                    <LockKeyhole />
                    Verify signed record <ArrowUpRight />
                  </button>
                  <button className="btn" onClick={() => open("options")}>
                    Compare constraints
                  </button>
                </>
              )}
            </>
          )}
          {panel === "options" && (
            <>
              <p>
                Requested {f.requested_days} days · {f.feasible_days.length} feasible durations. Fee
                and launch stay fixed. No change of date has been authorized.
              </p>
              {options.map((days, i) => (
                <div key={days} className="option">
                  <h3>
                    {days} days · {i === 0 ? "Closest to request" : "Shortest permitted"}
                  </h3>
                  <p>
                    {money(best!.fee)} · {dateLabel(launch, true)} · Free from{" "}
                    {dateLabel(
                      new Date(Date.parse(launch) + days * 86400000).toISOString().slice(0, 10),
                      true,
                    )}
                    .
                  </p>
                  <p>
                    {i === 0
                      ? "Gives the brand the most coverage allowed by the calendar."
                      : "Releases " +
                        (best!.exclusivity_days - days) +
                        " days for other work but asks for a larger concession."}
                  </p>
                  {choose && (
                    <button
                      className="link"
                      disabled={days === f.selected?.exclusivity_days}
                      onClick={() => {
                        open(null);
                        choose(days);
                      }}
                    >
                      {days === f.selected?.exclusivity_days
                        ? "Current selection"
                        : "Use this duration"}
                    </button>
                  )}
                </div>
              ))}
              {!best && (
                <p>
                  {f.conflicting_facts.join(" ")} No feasible alternative. Ask to reopen the terms
                  or decline.
                </p>
              )}
              <button className="link" onClick={() => show(e[e.length - 1])}>
                Check the brand’s condition <ArrowUpRight />
              </button>
              <button
                className="btn"
                onClick={() => {
                  open(null);
                  lab();
                }}
              >
                Test hypothetical terms
              </button>
            </>
          )}
        </Modal>
      )}
    </>
  );
}
