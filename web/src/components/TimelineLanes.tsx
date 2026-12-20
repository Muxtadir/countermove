import { ChartNoAxesGantt, LockKeyhole, ChevronDown } from "lucide-react";
import type { Analysis, Evidence } from "../types";
import { dateLabel, term } from "./Shared";

// UTC day indexes avoid shifting a calendar deadline across DST or time zones.
const day = (s: string) => Date.parse(s + "T00:00:00Z") / 86400000;
const iso = (d: number) => new Date(d * 86400000).toISOString().slice(0, 10);
export function TimelineLanes({
  analysis: a,
  pick,
}: {
  analysis: Analysis;
  pick: (e: Evidence) => void;
}) {
  const f = a.feasibility,
    co = f.selected;
  const booking = f.hard_limits[0]?.source && a.signed_booking;
  const start = day(term(a, "launch_date")!.value!);
  const end = start + f.requested_days;
  const date = booking ? day(booking.launch) : null;
  // A distant, non-overlapping booking would shrink a short offer to a pixel.
  const signed =
    date !== null && date >= start - f.requested_days && date <= end + f.requested_days
      ? date
      : null;
  const left = signed === null ? start : Math.min(start, signed);
  const right = signed === null ? end : Math.max(end, signed + 1);
  const span = right - left;
  const pct = (n: number) => (n / span) * 100 + "%";
  const pos = (d: number) => pct(d - left);
  const tickAt = (part: number) => {
    const tick = left + Math.round((span * part) / 3);
    const month = Math.round(Date.parse(iso(tick).slice(0, 7) + "-01T00:00:00Z") / 86400000);
    const next = day(iso(month + 32).slice(0, 7) + "-01");
    if (span > 45 && Math.abs(month - tick) <= span * 0.07) return month;
    if (span > 45 && Math.abs(next - tick) <= span * 0.07) return next;
    return tick;
  };
  const ticks =
    span <= 1 ? [left] : span <= 7 ? [left, right - 1] : [left, tickAt(1), tickAt(2), right - 1];
  const limit = term(a, "exclusivity_days")!.evidence;
  const conflict = !!f.conflicting_facts.length;
  const width = co ? co.exclusivity_days / span : 0;
  const marker = signed === null ? 0 : (signed - left) / span;
  return (
    <div className="timeline">
      <div className="row spread">
        <h3>
          <ChartNoAxesGantt />
          Exclusivity timeline
        </h3>
        <span>
          {iso(left).slice(0, 4)}
          {iso(right - 1).slice(0, 4) !== iso(left).slice(0, 4) &&
            " – " + iso(right - 1).slice(0, 4)}
        </span>
      </div>
      <div className="graph">
        <div className="row-labels">
          <span>Requested</span>
          <span>
            {co && co.exclusivity_days === f.requested_days ? "Feasible" : "Counteroffer"}
          </span>
          {booking && signed !== null && (
            <span title={booking.brand}>
              <LockKeyhole />
              {booking.brand}
            </span>
          )}
        </div>
        <div className="lanes">
          {ticks.map((t, i) => (
            <div
              key={t}
              className="tick"
              style={{ left: i > 0 && i === ticks.length - 1 ? "100%" : pos(t) }}
            >
              <span
                style={{
                  transform: `translateX(${i === 0 ? 0 : i === ticks.length - 1 ? -100 : -50}%)`,
                }}
              >
                {dateLabel(iso(t))}
              </span>
            </div>
          ))}
          <div className="lane">
            <button
              className="bar request"
              style={{ left: pos(start), width: pct(end - start) }}
              onClick={() => pick(limit[0])}
              title={dateLabel(iso(start)) + " – " + dateLabel(iso(end - 1))}
            >
              {conflict && signed !== null && (
                <span
                  className="stripes"
                  style={{ width: Math.min(1, (end - signed) / f.requested_days) * 100 + "%" }}
                />
              )}
              <b>{f.requested_days} days</b>
            </button>
          </div>
          <div className="lane">
            {co && co.exclusivity_days ? (
              <button
                className={"bar counter" + (width < 0.28 ? " narrow" : "")}
                style={{ left: pos(start), width: pct(co.exclusivity_days) }}
                onClick={() => pick(limit[limit.length - 1])}
                title={dateLabel(co.launch) + " – " + dateLabel(co.exclusivity_end_inclusive)}
              >
                <b>{co.exclusivity_days} days</b>
              </button>
            ) : (
              <span className="withdrawn">{co ? "No exclusivity" : "No safe window"}</span>
            )}
          </div>
          {booking && signed !== null && (
            <button
              className={"marker " + (conflict ? "conflict " : "") + (marker > 0.57 ? "flip" : "")}
              style={{ left: pos(signed) }}
              onClick={() => pick(f.hard_limits[0].source)}
            >
              <span className="diamond" />
              <b>{dateLabel(booking.launch)} · Signed</b>
            </button>
          )}
        </div>
      </div>
      {booking && signed === null && (
        <button className="link outside" onClick={() => pick(f.hard_limits[0].source)}>
          <LockKeyhole />
          {booking.brand} · {dateLabel(booking.launch, true)}
        </button>
      )}
      {booking && f.best && f.best.exclusivity_days < f.requested_days && (
        <details className="proof">
          <summary>
            Why {f.best.exclusivity_days} days? <ChevronDown />
          </summary>
          <p>
            Counting {dateLabel(f.best.launch)} as day one,{" "}
            {dateLabel(f.best.exclusivity_end_inclusive)} is day {f.best.exclusivity_days}. Day{" "}
            {f.best.exclusivity_days + 1} would block {booking.brand} on {dateLabel(booking.launch)}
            .{" "}
            {f.feasible_days.length === 1
              ? "Only the minimum fits."
              : "Any whole term from " +
                f.min_days +
                " to " +
                f.best.exclusivity_days +
                " days fits."}
          </p>
        </details>
      )}
    </div>
  );
}
