import { useState } from "react";
import {
  ArrowUpRight,
  History,
  Inbox,
  LayoutGrid,
  Users,
  FlaskConical,
  BriefcaseBusiness,
  ChevronRight,
  ShieldCheck,
  AlarmClock,
} from "lucide-react";
import { Avatar, BrandIcon, dateLabel, money } from "./Shared";
import type { QueueDeal } from "../types";

const menu = [
  ["Overview", LayoutGrid, "Overview"],
  ["Deal Inbox", Inbox, "Inbox"],
  ["Campaigns", BriefcaseBusiness, "Campaigns"],
  ["Creators", Users, "Creators"],
  ["Negotiation Lab", FlaskConical, "Lab"],
  ["Activity History", History, "Activity"],
] as const;
export type Destination = (typeof menu)[number][0];
export type LogItem = { time: Date; description: string; deal?: QueueDeal };
export function Rail({ view, go }: { view: Destination; go: (v: Destination) => void }) {
  return (
    <nav className="rail" aria-label="Workspace">
      {menu.map(([v, Icon, label]) => (
        <button
          key={v}
          title={v}
          aria-label={v}
          aria-current={v === view ? "page" : undefined}
          onClick={() => go(v)}
        >
          <Icon />
          {label}
        </button>
      ))}
    </nav>
  );
}

export function Portfolio({
  view,
  queue,
  pick,
  events,
  clear,
}: {
  view: Destination;
  queue: QueueDeal[];
  pick: (d: QueueDeal) => void;
  events: LogItem[];
  clear: () => void;
}) {
  const [sector, filter] = useState("");
  const [creator, select] = useState("");
  const creators = [...new Set(queue.map((d) => d.creator))];
  const entries = queue.filter((d) => !sector || sector === d.sector);
  const row = (d: QueueDeal) => (
    <button className="campaign-row" key={d.deal_id} onClick={() => pick(d)}>
      <BrandIcon brand={d.brand} />
      <span>
        <strong>{d.brand}</strong>
        <small>{d.campaign}</small>
      </span>
      <span className="row">
        <Avatar name={d.creator} />
        {d.creator}
      </span>
      <span>
        {d.amount != null ? money(d.amount) : "—"}
        <small>{d.basis}</small>
      </span>
      <span>
        {d.headline}
        <small>{d.next_owner === "manager" ? "Your turn" : "Waiting on brand"}</small>
      </span>
      <ChevronRight />
    </button>
  );
  const signed = queue.filter((d) => d.signed);
  const proposals = queue.filter((d) => d.basis === "Proposed");
  const mine = queue.filter((d) => d.next_owner === "manager");
  return (
    <section className="page">
      <h1>{view}</h1>
      <p>
        {view === "Activity History"
          ? "Actions on this tab only. Reloading clears this history."
          : "Synthetic portfolio · December 17, 2026"}
      </p>
      {view === "Overview" && (
        <>
          <div className="totals">
            <div>
              <span>Proposed fees</span>
              <strong>{money(proposals.reduce((total, d) => total + (d.amount || 0), 0))}</strong>
              <small>{proposals.length} proposals · excludes budgets and invoices</small>
            </div>
            <div>
              <span>Signed commitments</span>
              <strong>{money(signed.reduce((total, d) => total + d.signed!.fee, 0))}</strong>
              <small>{signed.length} linked booking · contract value</small>
            </div>
            <div>
              <span>Waiting on you</span>
              <strong>
                {mine.length} of {queue.length}
              </strong>
              <small>Open manager decisions</small>
            </div>
          </div>
          <div className="panel priority">
            <h2>
              <ShieldCheck />
              Deal protection
            </h2>
            {signed.map((d) => (
              <button className="row spread" key={d.deal_id} onClick={() => pick(d)}>
                <Avatar name={d.creator} />
                <span>
                  <strong>
                    {d.creator} · {d.brand} × {d.signed!.brand}
                  </strong>
                  <small>
                    The requested window covers the {dateLabel(d.signed!.launch)} booking. Review
                    the {money(d.amount!)} proposal before replying.
                  </small>
                </span>
                <ArrowUpRight />
              </button>
            ))}
          </div>
          <div className="panel">
            <h2>
              <AlarmClock />
              Your next decisions
            </h2>
            {mine.map(row)}
          </div>
        </>
      )}
      {view === "Campaigns" && (
        <div className="panel">
          <div className="row spread">
            <h2>{entries.length} campaigns</h2>
            <select
              value={sector}
              aria-label="Campaign sector"
              onChange={(e) => filter(e.target.value)}
            >
              <option value="">All sectors</option>
              {[...new Set(queue.map((d) => d.sector))].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </div>
          {entries.map(row)}
        </div>
      )}
      {view === "Creators" && (
        <div className="roster">
          {creators.map((name) => {
            const list = queue.filter((d) => d.creator === name);
            return (
              <article className="panel" key={name}>
                <button
                  className="row spread"
                  aria-expanded={creator === name}
                  onClick={() => select(creator === name ? "" : name)}
                >
                  <Avatar name={name} />
                  <span>
                    <strong>{name}</strong>
                    <small>{list.map((d) => d.sector).join(" · ")}</small>
                  </span>
                  <ChevronRight />
                </button>
                {creator === name &&
                  list.map((d) => (
                    <button key={d.deal_id} onClick={() => pick(d)} className="row talent">
                      <BrandIcon brand={d.brand} />
                      <span>
                        {d.brand} · {d.headline}
                        {d.signed && (
                          <small>
                            {d.signed.brand} signed · {dateLabel(d.signed.launch, true)}
                          </small>
                        )}
                      </span>
                      <ArrowUpRight />
                    </button>
                  ))}
              </article>
            );
          })}
        </div>
      )}
      {view === "Activity History" && (
        <div className="panel">
          <div className="row spread">
            <h2>Session activity</h2>
            <button className="link" disabled={!events.length} onClick={clear}>
              Clear history
            </button>
          </div>
          {!events.length && <p>No actions recorded in this session.</p>}
          {events.map(({ time, description, deal }, i) => (
            <div className="activity" key={i}>
              <time>{time.toLocaleTimeString()}</time>
              <span>{description}</span>
              {deal && (
                <button className="link" onClick={() => pick(deal)}>
                  {deal.brand}
                  <ArrowUpRight />
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
