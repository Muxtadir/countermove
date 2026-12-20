import { useState, useEffect } from "react";
import { ArrowRight, FlaskConical, RotateCcw, ShieldCheck } from "lucide-react";
import type { Analysis, Experiment, Simulation } from "../types";
import { simulate } from "../api";
import { dateLabel, money, term } from "./Shared";

function seed(a: Analysis): Experiment {
  const f = a.feasibility;
  const booking = a.signed_booking;
  const deliverable = term(a, "deliverable")?.value?.trim().toLowerCase() || "";
  const scope = /^(?:one|a|1) (?:instagram )?(story|post|video|reel)$/.exec(deliverable)?.[1];
  return {
    launch: term(a, "launch_date")!.value!,
    fee: Number(term(a, "fee")!.value),
    category: term(a, "category")!.value!,
    quantity: 1,
    scope: ["Story", "Post", "Video", "Reel"].find((s) => s.toLowerCase() === scope) || "Package",
    requested: f.requested_days,
    floor: f.min_days,
    mandatory:
      term(a, "exclusivity_days")?.state === "confirmed" && f.min_days === f.requested_days,
    booking: booking
      ? {
          brand: booking.brand,
          category: booking.category,
          launch: booking.launch,
          fee: booking.fee,
          exclusivity_days: booking.exclusivity_days,
        }
      : null,
  };
}

export function Lab({
  analysis,
  brand,
  done,
}: {
  analysis: Analysis;
  brand: string;
  done: () => void;
}) {
  const [initial] = useState(() => seed(analysis));
  const [input, update] = useState(initial);
  const [reading, set] = useState<{ input: Experiment; value: Simulation } | null>(null);
  const result = reading?.input === input ? reading.value : null;
  const [error, report] = useState("");
  function patch(fields: Partial<Experiment>) {
    set(null);
    report("");
    update({ ...input, ...fields });
  }
  useEffect(() => {
    if (
      !input.launch ||
      input.booking?.launch === "" ||
      [
        input.fee,
        input.quantity,
        input.requested,
        input.floor,
        input.booking?.exclusivity_days ?? 0,
      ].some((n) => !Number.isFinite(n))
    ) {
      report("Fill in the missing dates and values to recheck the calendar.");
      return;
    }
    const ctl = new AbortController();
    const timer = setTimeout(() => {
      simulate(input, ctl.signal)
        .then((r) => {
          if (!ctl.signal.aborted) set({ input, value: r });
        })
        .catch((e) => {
          if (!ctl.signal.aborted) report(e.message);
        });
    }, 90);
    return () => {
      clearTimeout(timer);
      ctl.abort();
    };
  }, [input]);
  const b = input.booking;
  const best = result?.best;
  const revised =
    input.fee !== initial.fee ||
    input.scope !== initial.scope ||
    input.quantity !== initial.quantity ||
    input.launch !== initial.launch ||
    input.requested !== initial.requested ||
    input.mandatory !== initial.mandatory ||
    input.floor !== initial.floor ||
    JSON.stringify(input.booking) !== JSON.stringify(initial.booking);
  return (
    <section className="page lab">
      <div className="row spread">
        <h1>Negotiation Lab</h1>
        <button className="btn" onClick={done}>
          Return to deal <ArrowRight />
        </button>
      </div>
      <p>
        {brand} · {initial.category} · Hypothetical terms only. The solver checks calendar
        conflicts. New prices, dates and scope always require agreement.
      </p>
      <div className="lab-grid">
        <div className="panel">
          <div className="row spread">
            <h2>
              <FlaskConical />
              What-if simulator
            </h2>
            <button
              className="link"
              onClick={() => {
                if (input !== initial) {
                  set(null);
                  report("");
                  update(initial);
                }
              }}
            >
              <RotateCcw />
              Reset inputs
            </button>
          </div>
          <div className="fields">
            <label>
              Campaign launch
              <input
                type="date"
                value={input.launch}
                onChange={(e) => patch({ launch: e.target.value })}
              />
            </label>
            <label>
              Compensation ($)
              <input
                type="number"
                min="0"
                value={Number.isFinite(input.fee) ? input.fee : ""}
                onChange={(e) => patch({ fee: e.target.valueAsNumber })}
              />
            </label>
            <label>
              Deliverable
              <select value={input.scope} onChange={(e) => patch({ scope: e.target.value })}>
                {["Reel", "Story", "Video", "Post", "Package"].map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </label>
            <label>
              Quantity
              <input
                type="number"
                min="1"
                max="100"
                value={Number.isFinite(input.quantity) ? input.quantity : ""}
                onChange={(e) => patch({ quantity: e.target.valueAsNumber })}
              />
            </label>
            <label>
              Requested days
              <input
                type="number"
                min="1"
                max="3660"
                value={Number.isFinite(input.requested) ? input.requested : ""}
                onChange={(e) => patch({ requested: e.target.valueAsNumber })}
              />
            </label>
            <label>
              Minimum days
              <input
                type="number"
                min="0"
                disabled={input.mandatory}
                value={
                  Number.isFinite(input.mandatory ? input.requested : input.floor)
                    ? input.mandatory
                      ? input.requested
                      : input.floor
                    : ""
                }
                onChange={(e) => patch({ floor: e.target.valueAsNumber })}
              />
            </label>
          </div>
          <input
            aria-label="Requested duration"
            type="range"
            min="1"
            max={Math.max(180, input.requested || 1)}
            value={input.requested || 1}
            onChange={(e) => patch({ requested: e.target.valueAsNumber })}
          />
          <label className="row">
            <input
              type="checkbox"
              checked={input.mandatory}
              onChange={(e) => patch({ mandatory: e.target.checked })}
            />{" "}
            Full duration mandatory
          </label>
          <hr />
          <label className="row">
            <input
              type="checkbox"
              checked={!!b}
              onChange={(e) =>
                patch({
                  booking: e.target.checked
                    ? initial.booking || {
                        category: input.category,
                        brand: "Test booking",
                        launch: input.launch,
                        fee: 0,
                        exclusivity_days: 0,
                      }
                    : null,
                })
              }
            />{" "}
            Include {initial.booking?.brand || "test"} commitment
          </label>
          {b && (
            <div className="fields">
              <label>
                Booking date
                <input
                  type="date"
                  value={b.launch}
                  onChange={(e) => patch({ booking: { ...b, launch: e.target.value } })}
                />
              </label>
              <label>
                Signed exclusivity (days)
                <input
                  min="0"
                  max="3660"
                  type="number"
                  value={Number.isFinite(b.exclusivity_days) ? b.exclusivity_days : ""}
                  onChange={(e) =>
                    patch({ booking: { ...b, exclusivity_days: e.target.valueAsNumber } })
                  }
                />
              </label>
            </div>
          )}
        </div>
        <div className="panel lab-result" aria-live="polite">
          <h2>
            <ShieldCheck />
            Calendar check
          </h2>
          {result ? (
            <>
              <strong>{best ? best.exclusivity_days + " days" : "No safe window"}</strong>
              <p>
                {best
                  ? "Longest feasible term · " +
                    result.choices +
                    " possible duration" +
                    (result.choices === 1 ? "" : "s")
                  : "No allowed duration clears this commitment."}
              </p>
              <div className="meter">
                <span
                  style={{ width: (100 * (best?.exclusivity_days || 0)) / input.requested + "%" }}
                />
              </div>
              {best && (
                <p>
                  Restrictions lift <b>{dateLabel(best.first_free_day, true)}</b>.{" "}
                  {result.choices > 1 && <>The shortest alternative is {result.minimum} days.</>}
                </p>
              )}
              {result.conflicts.map((s) => (
                <p className="caution" key={s}>
                  {s}
                </p>
              ))}
              <hr />
              <h3>Scope and compensation</h3>
              <p>
                {input.quantity} × {result.scope} · {money(input.fee)} total ·{" "}
                {money(result.per_unit)} each
              </p>
              <p>
                {revised
                  ? "Changed assumptions. This result cannot authorize a reply."
                  : "Using the current deal’s calendar and fee."}{" "}
                No model calls or changes to the deal.
              </p>
            </>
          ) : (
            <p role="status">{error || "Recalculating…"}</p>
          )}
        </div>
      </div>
    </section>
  );
}
