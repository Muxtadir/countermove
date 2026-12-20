import { useEffect, useRef } from "react";
import {
  Highlighter,
  LockKeyhole,
  Link2,
  ArrowUpRight,
  MessagesSquare,
  ListChecks,
} from "lucide-react";
import type { Analysis, Evidence, QueueDeal, Term, ThreadMessage } from "../types";
import { Avatar, BrandIcon, dateLabel, money, term } from "./Shared";

function renderText(text: string, quote?: string) {
  if (!quote) return text;
  // Backend permits whitespace changes only. Preserve the original message.
  const words = quote.trim().split(/\s+/);
  const i = text.replace(/\s+/g, " ").indexOf(words.join(" "));
  if (i < 0) return text;
  let from = 0;
  for (let n = 0; n < i; n++) from += text.slice(from).match(/^\s+/)?.[0].length || 1;
  let to = from;
  words.forEach((w, n) => {
    if (n) to += text.slice(to).match(/^\s+/)?.[0].length || 0;
    to += w.length;
  });
  return (
    <>
      {text.slice(0, from)}
      <mark>{text.slice(from, to)}</mark>
      {text.slice(to)}
    </>
  );
}

const value = (t: Term) => {
  if (!t.value) return "Unknown";
  if (t.kind === "fee") return money(+t.value);
  if (t.kind === "launch_date") return dateLabel(t.value, true);
  if (t.kind === "exclusivity_days")
    return (
      (t.min_value !== null && t.min_value !== Number(t.value) ? t.min_value + "–" : "") +
      t.value +
      " days"
    );
  return t.value;
};

export function ThreadPane({
  guided,
  analysis: a,
  deal,
  highlight,
  onHighlight,
  terms,
  setTerms,
  onPickEvidence,
}: {
  guided: boolean;
  analysis: Analysis;
  deal: QueueDeal;
  highlight: Evidence | null;
  onHighlight: (v: Evidence | null) => void;
  terms: boolean;
  setTerms: (v: boolean) => void;
  onPickEvidence: (e: Evidence) => void;
}) {
  const active = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (highlight && !terms && !guided) {
      const el = active.current;
      if (el) {
        el.focus({ preventScroll: true });
      }
      if (
        el &&
        (el.getBoundingClientRect().top < 70 || el.getBoundingClientRect().bottom > innerHeight)
      )
        el.scrollIntoView({ block: "center" });
    }
  }, [highlight, terms]);
  const exclusivity = term(a, "exclusivity_days")?.evidence;
  const cause =
    exclusivity?.find((e) => /mandatory|no exceptions/i.test(e.quote)) ||
    exclusivity?.find((e) => /exclusiv/i.test(e.quote)) ||
    a.diagnosis.evidence[0];
  const culprit = a.thread.find((m) => m.id === cause?.message_id);
  const sentence =
    culprit && cause
      ? culprit.text
          .split(/(?<=[.!?])\s+/)
          .find(
            (s) =>
              s.includes(cause.quote) || (cause.quote.includes(s) && /exclusiv|mandatory/i.test(s)),
          )
      : null;
  const scan = cause && { ...cause, quote: sentence || cause.quote };

  const focal = a.thread.filter((m) => m.deal_id === a.deal_id);
  const linked = a.thread.filter((m) => m.deal_id !== a.deal_id);
  const sources = [
    ...a.diagnosis.evidence,
    ...a.terms.flatMap((t) => t.evidence),
    ...a.feasibility.hard_limits.map((h) => h.source),
  ];
  const ids = [...new Set(sources.map((e) => e.message_id))];
  function message(m: ThreadMessage, cross = false) {
    const selected = highlight?.message_id === m.id,
      internal = m.visibility === "internal";
    const replaced = a.supersessions.some(([id]) => m.id === id);
    const quote = sources.find((e) => e.message_id === m.id);
    return (
      <div
        key={m.id}
        className={"msg" + (selected ? " active" : "") + (cross ? " linked" : "")}
        tabIndex={-1}
        ref={selected ? active : null}
      >
        <div className="row msg-head">
          {cross || m.speaker === deal.brand ? (
            <BrandIcon brand={cross ? a.signed_booking!.brand : deal.brand} />
          ) : (
            <Avatar name={m.speaker === "Manager" ? "Manager" : deal.creator} />
          )}
          <strong>
            {cross
              ? a.signed_booking?.brand
              : internal && m.speaker !== "Manager"
                ? deal.creator
                : m.speaker}
          </strong>
          {internal && (
            <span className="private">
              <LockKeyhole />
              Private
            </span>
          )}
          <time>{dateLabel(m.timestamp)}</time>
        </div>
        <div className="msg-text">
          {renderText(m.text, selected ? highlight?.quote : undefined)}
        </div>
        {replaced && (
          <span className="replaced">
            {a.backend === "fixture"
              ? "Replaced by the legal update"
              : "Replaced by a later message"}
          </span>
        )}
        {quote && (
          <button
            className="source-link"
            aria-pressed={selected}
            aria-label={(selected ? "Clear" : "Highlight") + " evidence " + m.id}
            title="Highlight source"
            onClick={() => onHighlight(selected ? null : quote)}
          >
            <Highlighter />
          </button>
        )}
      </div>
    );
  }
  return (
    <section className="panel panel-thread">
      <nav aria-label="Evidence views" className="tabs">
        <button aria-pressed={!terms} onClick={() => setTerms(false)}>
          <MessagesSquare />
          Thread <span className="count">{focal.length}</span>
        </button>
        <button aria-pressed={terms} onClick={() => setTerms(true)}>
          <ListChecks />
          Deal terms
        </button>
        {scan && (
          <button
            className="xray"
            aria-pressed={
              !terms && highlight?.message_id === scan.message_id && highlight?.quote === scan.quote
            }
            onClick={() =>
              !terms && highlight?.message_id === scan.message_id && highlight?.quote === scan.quote
                ? onHighlight(null)
                : onPickEvidence(scan)
            }
          >
            <Highlighter />
            Deal X-ray
          </button>
        )}
      </nav>
      {terms ? (
        <div className="facts">
          {a.terms.map((t, i) => (
            <div key={i}>
              <div className="row spread">
                <strong>{t.kind.replace(/_/g, " ")}</strong>
                <span>{t.state}</span>
              </div>
              <p>{value(t)}</p>
              {t.evidence.map((e, j) => (
                <button key={j} className="link" onClick={() => onPickEvidence(e)}>
                  “{e.quote}” <ArrowUpRight />
                </button>
              ))}
            </div>
          ))}
          {!a.terms.length && (
            <p>No commercial terms have been verified. Check the thread for the open question.</p>
          )}
          {a.diagnosis.evidence.map((e, i) => (
            <button key={i} className="citation" onClick={() => onPickEvidence(e)}>
              “{e.quote}”<ArrowUpRight />
            </button>
          ))}
          {a.feasibility.hard_limits.map((h, i) => (
            <button key={i} className="citation" onClick={() => onPickEvidence(h.source)}>
              <LockKeyhole />
              {h.description}
              <ArrowUpRight />
            </button>
          ))}
        </div>
      ) : (
        <>
          <div className="thread">{focal.map((m) => message(m))}</div>
          {linked.length > 0 && (
            <div className="booking">
              <h3>
                <Link2 />
                Linked booking
                {a.signed_booking && (
                  <span className="signed-value">{money(a.signed_booking.fee)} signed</span>
                )}
              </h3>
              {linked.map((m) => message(m, true))}
            </div>
          )}
          {ids.length > 0 && !guided && (
            <button
              className="link cycle"
              onClick={() => {
                const index = ids.indexOf(highlight?.message_id || "");
                const id = ids[(index + 1) % ids.length];
                onPickEvidence(sources.find((e) => e.message_id === id)!);
              }}
            >
              <Highlighter />
              {highlight ? "Next source" : "Highlight evidence"} · {ids.length} sources
            </button>
          )}
        </>
      )}
    </section>
  );
}
