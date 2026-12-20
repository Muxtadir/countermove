import { useEffect, useState } from "react";
import {
  CalendarDays,
  Sparkles,
  ShieldCheck,
  PanelRight,
  Video,
  History,
  SlidersHorizontal,
  RotateCcw,
  CircleDollarSign,
  ChevronDown,
} from "lucide-react";
import type { Analysis, Evidence, QueueDeal, ScenarioState } from "../types";
import { Diagnosis } from "./Diagnosis";
import { ThreadPane } from "./ThreadPane";
import { Scenario, Replay } from "./Scenario";
import { ReplyPane } from "./ReplyPane";
import { Protection } from "./Protection";
import { Avatar, BrandIcon, dateLabel, money, term } from "./Shared";

interface Props {
  lab: () => void;
  log: (description: string) => void;
  guide: number;
  analysis: Analysis;
  deal: QueueDeal;
  change: (next: ScenarioState) => void;
  state: ScenarioState;
  epoch: number;
  busy: boolean;
  paused: boolean;
  settings: () => void;
  saved?: () => void;
  groq: boolean;
}

export function Workspace({
  lab,
  log,
  guide,
  analysis: a,
  deal,
  change,
  state,
  epoch,
  busy,
  paused,
  settings,
  saved,
  groq,
}: Props) {
  const [highlight, setHighlight] = useState<Evidence | null>(null);
  const [panel, open] = useState<"scenario" | "replay" | null>(null);
  const [play, playing] = useState(false);
  const [hidden, hide] = useState(false);
  const [terms, setTerms] = useState(false);
  const launch = term(a, "launch_date")?.value;
  const fee = term(a, "fee")?.value;
  const history = state.step !== deal.current;
  const altered =
    history || !!state.review_date || !!state.signed_launch || state.selected_days !== undefined;
  const replay = (step: number) => change({ step, signed_launch: state.signed_launch });
  useEffect(() => {
    setTerms(false);
    if (!guide) {
      setHighlight(null);
      return;
    }
    hide(false);
    const id = guide === 2 ? "B1" : guide >= 6 ? "A4" : guide === 4 ? "A2" : "A1";
    const msg = a.thread.find((m) => m.id === id);
    setHighlight(
      msg
        ? {
            message_id: id,
            quote: guide === 3 ? msg.text.slice(msg.text.indexOf("We need")) : msg.text,
          }
        : null,
    );
  }, [epoch, a, guide]);
  useEffect(() => {
    if (!play || busy) return;
    if (state.step >= deal.steps.length) {
      playing(false);
      return;
    }
    const timer = setTimeout(() => replay(state.step + 1), 2800);
    return () => clearTimeout(timer);
  }, [play, busy, state]);
  const reset = () => {
    playing(false);
    open(null);
    change({ step: deal.current });
  };
  const pick = (e: Evidence) => {
    setTerms(false);
    setHighlight({ ...e });
  };
  const toggle = (p: "replay" | "scenario") => {
    playing(false);
    hide(false);
    open(panel === p ? null : p);
  };
  useEffect(() => {
    if (paused || a.is_live || a.inference || a.review) {
      playing(false);
      open(null);
    }
  }, [paused, a.is_live, a.inference, a.review]);
  const custom = a.deal_id === "synthetic";
  const active = a.diagnosis.blocker;
  const status =
    active === "no_conflict"
      ? "Clear"
      : active === "awaiting_promised_reply"
        ? "Waiting"
        : active === "terms_cannot_coexist"
          ? "Blocked"
          : "Stalled";
  return (
    <div
      className={"workspace " + (hidden ? "hide-intel " : "") + "phase-" + guide}
      aria-busy={busy}
    >
      <header className="deal-head row spread">
        <div className="identity row">
          <BrandIcon brand={deal.brand} />
          <div>
            <div className="row title">
              <h1>{deal.brand}</h1>
              <span className={"status " + status}>
                <span className="dot" />
                {status}
              </span>
            </div>
            <div className="meta">
              <span>
                <Avatar name={deal.creator} />
                {deal.creator}
              </span>
              <span>
                <Video />
                {deal.campaign}
              </span>
              {!fee && deal.amount != null && !history && a.backend === "fixture" && (
                <span>
                  {deal.basis} · {money(deal.amount)}
                </span>
              )}
              {fee && (
                <span>
                  <CircleDollarSign />
                  {money(+fee)}
                </span>
              )}
              {launch && (
                <span>
                  <CalendarDays />
                  {dateLabel(launch, true)}
                </span>
              )}
            </div>
          </div>
        </div>
        {!guide && (
          <div className="row controls">
            {groq && !custom && !a.inference && !a.review && (
              <button className="btn saved-open" disabled={busy || play} onClick={settings}>
                <Sparkles />
                Try Groq AI
              </button>
            )}
            {saved && a.has_saved && (
              <button className="btn saved-open" onClick={saved} disabled={busy}>
                <Sparkles />
                Saved Codex
              </button>
            )}
            {custom && (
              <button className="btn" onClick={settings}>
                <SlidersHorizontal />
                Edit thread
              </button>
            )}
            {!custom && (altered || a.is_live || a.inference || a.review) && (
              <button className="btn" onClick={reset} title="Reset to demo">
                <RotateCcw />
                Reset
              </button>
            )}
            {!custom && !a.is_live && !a.inference && !a.review && (
              <>
                <button
                  className="btn"
                  aria-expanded={panel === "replay"}
                  onClick={() => toggle("replay")}
                >
                  <History />
                  Replay
                </button>
                {a.signed_booking && (
                  <button
                    className="btn"
                    aria-expanded={panel === "scenario"}
                    onClick={() => toggle("scenario")}
                  >
                    <SlidersHorizontal />
                    Test scenario
                  </button>
                )}
              </>
            )}
            {a.feasibility.requested_days > 0 && a.backend !== "fixture" && (
              <button className="btn open-lab" disabled={busy} onClick={lab}>
                <SlidersHorizontal />
                What-if Lab
              </button>
            )}
            <button
              className="icon-btn collapse-right"
              title="Toggle intelligence"
              aria-label="Toggle intelligence"
              aria-expanded={!hidden}
              onClick={() => hide(!hidden)}
            >
              <PanelRight />
            </button>
          </div>
        )}
      </header>
      {a.inference ? (
        <section className="review-banner groq-run" aria-label="Groq analysis">
          <span className="row">
            <Sparkles />
            Groq ·{" "}
            {a.backend === "groq_recording"
              ? "Offline example"
              : a.inference.cached
                ? "Cached"
                : "Live"}
          </span>
          <strong>{a.inference.model}</strong>
          <span title="Server-to-Groq round trip, including network time">
            {(a.inference.elapsed_ms / 1000).toFixed(3)} s{" "}
            {!a.is_live ? "original run" : "round trip"}
          </span>
          <time dateTime={a.inference.finished}>
            {new Date(a.inference.finished).toLocaleString()}
          </time>
          <span>
            {a.inference.ai_wording && (!guide || guide >= 5)
              ? "AI draft · Terms checked"
              : "Evidence checked"}
          </span>
        </section>
      ) : a.review ? (
        <section className="review-banner" aria-label="Saved analysis">
          <span className="row">
            <Sparkles /> Saved Codex CLI · {a.review.model}
          </span>
          <time dateTime={a.review.finished}>
            {new Date(a.review.finished).toLocaleString(undefined, {
              dateStyle: "medium",
              timeStyle: "medium",
            })}
          </time>
          <span>{(a.review.elapsed_ms / 1000).toFixed(3)} s original run</span>
          <span>Rechecked locally</span>
        </section>
      ) : custom ? (
        <div className="info-box">
          {a.provider === "ollama" ? "Local Llama 2 + evidence checks" : a.label} · Temporary
          synthetic thread. Switching deals clears this analysis.
        </div>
      ) : a.is_live ? (
        <div className="info-box">
          {a.provider === "ollama"
            ? "Llama 2 classified the thread locally. Countermove checks the wording and calculates the terms."
            : "Live extraction · Check the cited evidence."}{" "}
          Reset to resume the saved demo.
        </div>
      ) : panel === "scenario" ? (
        <Scenario lab={lab} analysis={a} state={state} change={change} reset={reset} />
      ) : panel === "replay" ? (
        <Replay {...{ play, playing, deal, replay, state }} />
      ) : (
        !guide &&
        altered && (
          <div className="info-box row spread">
            Simulation only ·{" "}
            {state.review_date ? dateLabel(state.review_date, true) : deal.steps[state.step - 1]}
            {state.signed_launch && " · booking moved to " + dateLabel(state.signed_launch, true)}
            <button className="link" onClick={reset}>
              Restore original
            </button>
          </div>
        )
      )}
      <div className="ws-grid">
        <ThreadPane
          guided={!!guide}
          analysis={a}
          deal={deal}
          highlight={highlight}
          onHighlight={setHighlight}
          terms={terms}
          setTerms={setTerms}
          onPickEvidence={pick}
        />
        <div className="decision">
          <div className="intel-title row spread">
            <h2>
              <Sparkles />
              Deal intelligence
            </h2>
            <span>{a.backend === "fixture" ? "Demo · Rules checked" : a.label}</span>
          </div>
          <Diagnosis
            analysis={a}
            onPickEvidence={pick}
            pending={busy}
            tools={
              !guide &&
              !busy &&
              !play && (
                <Protection
                  a={a}
                  deal={deal}
                  pick={pick}
                  lab={lab}
                  choose={
                    a.backend === "fixture"
                      ? (days) => change({ ...state, selected_days: days })
                      : undefined
                  }
                />
              )
            }
            onAdjust={() => {
              playing(false);
              open("scenario");
              window.scrollTo({ top: 0 });
            }}
            owner={a.diagnosis.owed_by}
          />
          {a.review && (
            <section className="panel review-checks">
              <h2>
                <ShieldCheck />
                Manager review
              </h2>
              <p>
                {a.feasibility.requested_days
                  ? a.feasibility.best
                    ? `Fee and launch verified. ${a.feasibility.feasible_days.length} permitted durations clear the signed booking.`
                    : "No permitted duration clears the signed booking. The reply is blocked."
                  : "Source messages verified. Check the missing details before agreeing to terms."}
              </p>
              {!!a.review.risks.length && (
                <p>
                  <b>Review for</b> {a.review.risks.join(", ")}
                </p>
              )}
              {!!a.review.missing.length && (
                <p>
                  <b>Still needed</b> {a.review.missing.join(", ")}
                </p>
              )}
              <h3>Other options</h3>
              {a.review.strategies.map((text) => (
                <p key={text}>{text}</p>
              ))}
            </section>
          )}
          {a.timing && (
            <section className="panel deadline">
              <h3>
                <CalendarDays />
                Follow-up window
              </h3>
              <p>
                Promised by <b>{dateLabel(a.timing.due, true)}</b> · First follow-up{" "}
                <b>{dateLabel(a.timing.follow_up, true)}</b>
              </p>
              {a.backend === "fixture" && (
                <>
                  <div className="row">
                    <span>Check as of</span>
                    {[a.timing.last, a.timing.due, a.timing.follow_up].map((iso, i) => (
                      <button
                        className="btn"
                        key={iso}
                        aria-pressed={iso === a.timing!.checked}
                        onClick={() =>
                          change({ step: state.step, review_date: i === 0 ? undefined : iso })
                        }
                      >
                        {dateLabel(iso)}
                      </button>
                    ))}
                  </div>
                  <small>Preview how the next step changes if no reply arrives.</small>
                </>
              )}
            </section>
          )}
          {(!guide || guide >= 5) && (
            <ReplyPane
              key={epoch}
              log={log}
              analysis={a}
              brand={deal.brand}
              pending={busy || play}
              historic={!!guide || history || !!state.signed_launch || !!state.review_date}
            />
          )}
          {!guide && (
            <button className="provenance" onClick={settings} disabled={busy}>
              {a.backend === "groq_recording"
                ? "Recorded Groq example"
                : a.inference
                  ? a.inference.cached
                    ? "Cached Groq analysis"
                    : "Live Groq analysis"
                  : a.review
                    ? "Saved Codex CLI"
                    : a.provider === "ollama"
                      ? "Llama 2"
                      : a.is_live
                        ? "Live extraction"
                        : custom
                          ? "Local rules"
                          : "Saved demo extraction"}{" "}
              · Local constraint checks <ChevronDown />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
