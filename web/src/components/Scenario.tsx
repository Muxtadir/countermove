import { Play, Pause, RotateCcw, ArrowRight } from "lucide-react";
import type { Analysis, QueueDeal, ScenarioState } from "../types";
import { dateLabel } from "./Shared";

export function Scenario({
  analysis: a,
  state,
  change,
  reset,
  lab,
}: {
  analysis: Analysis;
  state: ScenarioState;
  change: (state: ScenarioState) => void;
  reset: () => void;
  lab: () => void;
}) {
  const f = a.feasibility;
  const move = (iso: string) =>
    change({ step: state.step, signed_launch: iso === "2027-02-15" ? undefined : iso });
  return (
    <section className="panel experiment">
      <div className="row spread">
        <h3>What if the signed booking moves?</h3>
        <button className="link" onClick={reset}>
          <RotateCcw />
          Reset demo
        </button>
      </div>
      <p>Simulation only. Each change recalculates the offer and clears your approval.</p>
      <div className="scenario-set">
        <label>
          Fieldwork booking
          <input
            type="date"
            min="2026-12-01"
            max="2027-12-31"
            value={a.signed_booking?.launch}
            onChange={(e) => {
              if (e.target.validity.valid && e.target.value) move(e.target.value);
            }}
          />
        </label>
        <div className="row presets">
          {["2027-02-15", "2027-02-10", "2027-01-31", "2027-01-30", "2027-04-01"].map((d) => (
            <button
              key={d}
              className="btn"
              aria-pressed={a.signed_booking?.launch === d}
              onClick={() => move(d)}
            >
              {dateLabel(d)}
            </button>
          ))}
        </div>
        {f.selected && f.best && (
          <label className="duration">
            Counteroffer · {f.selected.exclusivity_days} days
            <select
              value={f.selected.exclusivity_days}
              disabled={f.feasible_days.length === 1}
              onChange={(e) => change({ ...state, selected_days: +e.target.value })}
            >
              {[...f.feasible_days].reverse().map((n) => (
                <option key={n} value={n}>
                  {n} days{n === f.best!.exclusivity_days ? " (longest)" : ""}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      <button
        className="link"
        onClick={() =>
          change({ signed_launch: state.signed_launch, step: state.step === 4 ? 3 : 4 })
        }
      >
        {state.step === 4 ? "Undo legal update" : "Apply legal update · 90 days mandatory"}
        <ArrowRight />
      </button>
      <button className="link advanced" onClick={lab}>
        Simulate fee, deliverables and launch in the Lab <ArrowRight />
      </button>
    </section>
  );
}

export function Replay({
  state,
  deal,
  play,
  playing,
  replay,
}: {
  state: ScenarioState;
  deal: QueueDeal;
  play: boolean;
  playing: (on: boolean) => void;
  replay: (step: number) => void;
}) {
  return (
    <section className="panel experiment">
      <div className="row spread">
        <h3>Negotiation time machine</h3>
        <button
          className="link"
          onClick={() => {
            if (!play) replay(1);
            playing(!play);
          }}
        >
          {play ? (
            <>
              <Pause />
              Pause
            </>
          ) : (
            <>
              <Play />
              Play from start
            </>
          )}
        </button>
      </div>
      <p>Each step uses only the messages available then. The inbox stays unchanged.</p>
      <div className="steps">
        {deal.steps.map((s, i) => (
          <button
            key={i}
            aria-pressed={state.step === i + 1}
            onClick={() => {
              playing(false);
              replay(i + 1);
            }}
          >
            <b>{i + 1}</b>
            <span>
              {s}
              {i + 1 > deal.current ? " · What if" : i + 1 === deal.current ? " · Current" : ""}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
