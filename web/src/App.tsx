import { NewAnalysis } from "./components/NewAnalysis";
import { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  Plus,
  PlayCircle,
  CircleHelp,
  Clock3,
  FlaskConical,
  Inbox,
  ListFilter,
  LoaderCircle,
  PanelLeft,
  Search,
  Settings2,
  ShieldCheck,
  X,
  Sparkles,
  ArrowUpRight,
} from "lucide-react";
import { fetchHealth, fetchQueue, fetchSaved, fetchRecording, solveDeal } from "./api";
import type {
  Analysis,
  CustomThread,
  LiveApproval,
  Provider,
  QueueDeal,
  ScenarioState,
} from "./types";
import { Workspace } from "./components/Workspace";
import { Guide } from "./components/Guide";
import { Lab } from "./components/Lab";
import { Rail, Portfolio, type Destination, type LogItem } from "./components/Portfolio";
import { Avatar, BrandIcon, Modal, dateLabel, money, term } from "./components/Shared";

function ModelDialog({
  analysis,
  provider,
  close,
  run,
  saved,
  recording,
}: {
  recording?: () => void;
  saved?: () => void;
  analysis: Analysis;
  provider: Provider | null;
  close: () => void;
  run: (approval: LiveApproval) => void;
}) {
  const visible = analysis.thread.filter(
    (m) => m.visibility === "external" && m.deal_id === analysis.deal_id,
  );
  const [messages, edit] = useState(() => Object.fromEntries(visible.map((m) => [m.id, m.text])));
  const local = provider === "ollama";
  const name =
    provider === "groq"
      ? "Groq"
      : local
        ? "Llama 2"
        : provider === "openai"
          ? "OpenAI"
          : "Anthropic";
  return (
    <Modal title="Analysis settings" close={close}>
      <div className="info-box">
        <b>
          {analysis.backend === "groq_recording"
            ? "Offline Groq example"
            : analysis.inference
              ? analysis.inference.cached
                ? "Cached Groq analysis"
                : "Live Groq analysis"
              : analysis.review
                ? "Saved Codex CLI review"
                : analysis.is_live
                  ? "Live model analysis"
                  : "Synthetic demo · Saved extraction"}
        </b>
        <p>
          {analysis.inference
            ? "Groq reads the external messages and drafts the request. Countermove verifies the evidence and supplies the permitted terms."
            : analysis.review
              ? "You’re viewing an earlier ChatGPT run. Countermove verified the terms again on this computer."
              : "Countermove checks the sources and signed commitments before drafting. Demo annotations are hand-labeled."}
        </p>
      </div>
      {recording && (
        <button className="btn" onClick={recording}>
          View offline Groq example
        </button>
      )}
      {saved && (
        <section className="cli-load">
          <h3>Saved Codex CLI review</h3>
          <p>
            Run this command from the project root to share the synthetic creator name and external
            messages with OpenAI through ChatGPT. A matching saved review skips inference.
          </p>
          <code>
            engine/.venv/bin/python -m countermove.codex_cli {analysis.scenario} --approve
          </code>
          <button className="btn" onClick={saved}>
            Load saved review
          </button>
          <p>This button only reads an existing result. It cannot start Codex.</p>
        </section>
      )}
      {!provider ? (
        <>
          <p>
            Live browser analysis is off. The synthetic demo and local rules work without an
            account.
          </p>
          <button className="primary" onClick={close}>
            Back to workspace
          </button>
        </>
      ) : (
        <>
          <h3>
            {local ? "Local AI review with " : "Try a live extraction with "}
            {name}
          </h3>
          <p>
            {local ? (
              "Llama 2 runs on this Mac. It classifies the issue from external messages. Local rules verify the evidence and read explicit terms. Private notes and linked bookings stay outside the model."
            ) : (
              <>
                Use fictional messages only. Review each external message below before sharing it
                with {name}. Internal records stay local. Provider charges may apply.
              </>
            )}
          </p>
          {provider === "groq" && (
            <p className="provider-note">
              Groq drafts the wording. Countermove checks the terms locally. Unedited demo threads
              may reuse the original analysis for up to 15 minutes. Your edits are never cached. A
              failed request may be retried up to twice.
            </p>
          )}
          {visible.map((m) => (
            <label key={m.id}>
              {m.speaker} · {m.timestamp}
              <textarea
                value={messages[m.id]}
                maxLength={4000}
                onChange={(e) => edit({ ...messages, [m.id]: e.target.value })}
              />
            </label>
          ))}
          <button
            className="primary"
            disabled={!visible.length || Object.values(messages).some((s) => !s.trim())}
            onClick={() => run({ approved: true, provider, messages })}
          >
            Approve & analyze with {name} <ArrowUpRight />
          </button>
        </>
      )}
    </Modal>
  );
}

export default function App() {
  const [queue, setQueue] = useState<QueueDeal[]>([]);
  const [selected, select] = useState<QueueDeal | null>(null);
  const [analysis, show] = useState<Analysis | null>(null);
  const [state, setState] = useState<ScenarioState>({ step: 3 });
  const [provider, setProvider] = useState<Provider | null>(null);
  const [error, report] = useState("");
  const [busy, loading] = useState(true);
  const [modal, open] = useState<"help" | "model" | "new" | "edit" | null>(null);
  const [custom, setCustom] = useState<CustomThread | null>(null);
  const [view, navigate] = useState<Destination>("Deal Inbox");
  const [all, expand] = useState(false);
  const [guide, stage] = useState(0);
  const [events, record] = useState<LogItem[]>([]);
  // A failed recheck must never make the previous proposal actionable again.
  const [held, hold] = useState(false);
  const [sample, setSample] = useState<Analysis | null>(null);
  function log(description: string, deal?: QueueDeal) {
    record((old) =>
      [
        { time: new Date(), description, deal: deal?.deal_id === "synthetic" ? undefined : deal },
        ...old,
      ].slice(0, 100),
    );
  }
  function go(v: Destination) {
    drawer(false);
    if (guide) walk(0);
    navigate(v);
    if (v === "Deal Inbox") {
      collapse(false);
      if (view === v && matchMedia("(max-width: 970px)").matches) drawer(true);
    }
    window.scrollTo({ top: 0 });
  }
  function walk(n: number) {
    const deal = queue[0];
    if (!deal) return;
    if (n === 0) {
      pick(deal);
      return;
    }
    filter("");
    by("");
    expand(false);
    drawer(false);
    navigate("Deal Inbox");
    setCustom(null);
    select(deal);
    stage(n);
    const step = n >= 6 ? 4 : 3;
    const recorded = n >= 3 && n <= 5;
    if (
      n === 5 ||
      !guide ||
      analysis?.step !== step ||
      (analysis?.backend === "groq_recording") !== recorded
    ) {
      show(null);
      void load(deal, { step }, undefined, recorded ? "recording" : false);
    }
    window.scrollTo({ top: 0 });
  }
  function finish(input: CustomThread, result: Analysis) {
    current.current?.abort();
    stage(0);
    navigate("Deal Inbox");
    hold(false);
    log("Custom thread analyzed · " + result.label);
    setCustom(input);
    invalidate((n) => n + 1);
    select({
      deal_id: "synthetic",
      brand: input.brand.trim(),
      creator: input.creator.trim(),
      campaign: "Custom thread",
      steps: [],
      current: input.turns.length,
      headline: "",
      next_owner: result.diagnosis.owed_by,
      rank: 0,
    });
    show(result);
    loading(false);
    report("");
    setState({ step: input.turns.length });
    open(null);
    window.scrollTo({ top: 0 });
  }
  const [mobile, drawer] = useState(false);
  const [collapsed, collapse] = useState(false);
  const [search, filter] = useState("");
  const [owner, by] = useState("");
  const searchRef = useRef<HTMLInputElement>(null);
  const current = useRef<AbortController>();
  const [epoch, invalidate] = useState(0);

  // Only the most recent user selection may restore a draft, even if an older
  // provider call finishes late. Approval is invalidated before the fetch.
  async function load(
    deal: QueueDeal,
    next: ScenarioState,
    approval?: LiveApproval,
    saved: boolean | "recording" = false,
  ) {
    current.current?.abort();
    const ctl = new AbortController();
    current.current = ctl;
    const timeout = window.setTimeout(() => ctl.abort("timeout"), approval ? 125000 : 12000);
    invalidate((n) => n + 1);
    loading(true);
    report("");
    try {
      const result =
        saved === "recording"
          ? await fetchRecording(ctl.signal)
          : saved
            ? await fetchSaved(deal.deal_id, next.step, ctl.signal)
            : await solveDeal(deal.deal_id, next, ctl.signal, approval);
      if (!ctl.signal.aborted) {
        if (
          deal.rank === 1 &&
          !approval &&
          !saved &&
          next.step === deal.current &&
          !next.signed_launch &&
          next.selected_days === undefined
        )
          setSample(result);
        log(
          result.step === 4 && deal.rank === 1 && result.draft.status !== "ready_for_review"
            ? "Legal update · draft withdrawn"
            : result.feasibility.selected
              ? result.label + " · " + result.feasibility.selected.exclusivity_days + " days"
              : result.diagnosis.blocker.replace(/_/g, " "),
          deal,
        );
        hold(false);
        show(result);
        setState(next);
      }
    } catch (e) {
      if (!ctl.signal.aborted) stage(0);
      if (
        !ctl.signal.aborted &&
        approval?.provider === "groq" &&
        canRecord &&
        analysis?.backend === "fixture" &&
        analysis.thread
          .filter((m) => m.visibility === "external" && m.deal_id === deal.deal_id)
          .every((m) => approval.messages[m.id] === m.text)
      ) {
        try {
          const replay = await fetchRecording(ctl.signal);
          if (!ctl.signal.aborted) {
            hold(false);
            show(replay);
            setState(next);
            report(
              (e instanceof Error ? e.message : "Groq unavailable.") +
                " Showing the recorded example.",
            );
          }
          return;
        } catch {
          /* The previous demo remains available if the server is offline. */
        }
      }
      if (ctl === current.current && !saved && analysis) hold(true);
      if (ctl.signal.reason === "timeout") report("The request timed out. Try again.");
      else if (!ctl.signal.aborted)
        report(e instanceof Error ? e.message : "Analysis unavailable.");
    } finally {
      clearTimeout(timeout);
      if (ctl === current.current) loading(false);
    }
  }
  function pick(deal: QueueDeal) {
    stage(0);
    navigate("Deal Inbox");
    hold(false);
    if (deal.rank > 5) expand(true);
    select(deal);
    setCustom(null);
    drawer(false);
    show(null);
    window.scrollTo({ top: 0 });
    void load(deal, { step: deal.current });
  }
  useEffect(() => {
    let active = true;
    Promise.all([fetchQueue(), fetchHealth()])
      .then(([q, h]) => {
        if (!active) return;
        if (!q.length) throw Error("Empty inbox");
        setQueue(q);
        setProvider(h.provider);
        pick(q[0]);
      })
      .catch(() => {
        if (active) {
          loading(false);
          report(
            "Could not open the deal inbox. The service may still be starting. Retry in a moment.",
          );
        }
      });
    function key(e: KeyboardEvent) {
      if (e.key === "Escape") drawer(false);
      if (
        e.key !== "/" ||
        document.querySelector("dialog") ||
        /INPUT|TEXTAREA/.test((e.target as HTMLElement)?.tagName)
      )
        return;
      e.preventDefault();
      navigate("Deal Inbox");
      collapse(false);
      if (matchMedia("(max-width: 970px)").matches) drawer(true);
      requestAnimationFrame(() => searchRef.current?.focus());
    }
    window.addEventListener("keydown", key);
    return () => {
      active = false;
      current.current?.abort();
      window.removeEventListener("keydown", key);
    };
  }, []);

  const matches = queue.filter(
    (d) =>
      (all || !!search.trim() || d.rank <= 5) &&
      (!owner || d.next_owner === owner) &&
      [d.brand, d.creator, d.headline, d.campaign, d.sector]
        .join(" ")
        .toLowerCase()
        .includes(search.trim().toLowerCase()),
  );
  const close = () => open(null);
  const inbox = view === "Deal Inbox";
  const labSource =
    !held &&
    analysis?.feasibility.requested_days &&
    ["category", "fee", "launch_date"].every((k) => term(analysis, k)?.value)
      ? analysis
      : sample;

  const canRecord =
    selected?.deal_id === "northline-reel-2027" &&
    state.step === 3 &&
    !state.signed_launch &&
    !state.review_date &&
    !state.selected_days;
  const loadSaved =
    selected &&
    analysis?.scenario &&
    !state.review_date &&
    !state.signed_launch &&
    state.selected_days === undefined
      ? () => {
          close();
          void load(selected, { step: state.step }, undefined, true);
        }
      : undefined;
  const openPortfolioDeal = (deal: QueueDeal) => {
    by("");
    filter("");
    pick(deal);
  };
  const settings = () => {
    drawer(false);
    if (guide) return;
    if (custom) invalidate((n) => n + 1);
    open(custom ? "edit" : "model");
  };
  return (
    <div
      className={`app ${collapsed ? "collapsed" : ""} ${mobile ? "expanded" : ""} ${inbox ? "" : "section-open"} ${guide ? "tour" : ""}`}
    >
      <header className="topbar">
        <div className="row">
          <div className="brand">
            <img src="/mark.svg" alt="" />
            Countermove
          </div>
          <button
            className="icon-btn panel-btn"
            title="Toggle inbox"
            aria-label="Toggle inbox"
            onClick={() =>
              !inbox
                ? go("Deal Inbox")
                : matchMedia("(max-width: 970px)").matches
                  ? drawer(!mobile)
                  : collapse(!collapsed)
            }
          >
            <PanelLeft />
          </button>
          <span className="workspace-label">{view}</span>
        </div>
        <div className="row utilities">
          {!guide && (
            <button
              className="btn demo-start"
              disabled={busy || !queue.length}
              onClick={() => walk(1)}
              aria-label="Start Guided Demo"
            >
              <PlayCircle />
              <span>Start Guided Demo</span>
              <span className="short-demo">Demo</span>
            </button>
          )}
          <button
            className="primary new"
            onClick={() => {
              drawer(false);
              open("new");
            }}
            disabled={busy || !!guide}
            aria-label="New analysis"
            title="Try Your Own Deal"
          >
            <Plus />
            <span>Try Your Own Deal</span>
          </button>
          <button
            className="mode"
            disabled={!analysis || busy || !!guide || (held && !custom)}
            onClick={settings}
          >
            {analysis?.inference || analysis?.is_live ? <Sparkles /> : <FlaskConical />}
            {analysis?.backend === "groq_recording"
              ? "Groq · Offline"
              : analysis?.inference
                ? analysis.inference.cached
                  ? "Groq · Cached"
                  : "Groq · Live"
                : analysis?.review
                  ? "Saved review"
                  : analysis?.provider === "ollama"
                    ? "Local AI"
                    : analysis?.is_live
                      ? "Live analysis"
                      : custom
                        ? "Local rules"
                        : "Synthetic demo"}{" "}
            <ChevronDown />
          </button>
          <button
            className="icon-btn"
            title="How it works"
            aria-label="How it works"
            onClick={() => open("help")}
          >
            <CircleHelp />
          </button>
          <span className="profile" title="Talent manager">
            <Avatar name="Manager" />
          </span>
        </div>
      </header>
      <div className="layout">
        <Rail view={view} go={go} />
        {mobile && (
          <button className="shade" aria-label="Close inbox" onClick={() => drawer(false)} />
        )}
        {inbox && (
          <aside className="queue" aria-label="Deal inbox">
            <div className="row spread">
              <h2>
                Deal inbox <span className="count">{matches.length}</span>
              </h2>
              <label
                className={"icon-btn filter " + (owner ? "on" : "")}
                title="Filter by next owner"
              >
                <ListFilter />
                <select
                  aria-label="Filter by next owner"
                  value={owner}
                  onChange={(e) => by(e.target.value)}
                >
                  <option value="">All owners</option>
                  <option value="manager">My turn</option>
                  <option value="brand">Waiting on brand</option>
                </select>
              </label>
            </div>
            <div className="search">
              <Search />
              <input
                type="search"
                ref={searchRef}
                placeholder="Search deals"
                aria-label="Search deals"
                value={search}
                onChange={(e) => filter(e.target.value)}
              />
              {!search && <kbd>/</kbd>}
            </div>
            <div className="buckets">
              <button
                aria-current={!all && !search.trim() ? "true" : undefined}
                onClick={() => {
                  expand(false);
                  filter("");
                }}
              >
                Priority
              </button>
              <button
                aria-current={all || search.trim() ? "true" : undefined}
                onClick={() => expand(true)}
              >
                All deals · {queue.length}
              </button>
            </div>
            {owner && (
              <button className="link filter-reset" onClick={() => by("")}>
                {owner === "brand" ? "Waiting on brand" : "My turn"} <X />
              </button>
            )}
            <div className="queue-list">
              {matches.map((d) => (
                <button
                  key={d.deal_id}
                  className="queue-item"
                  aria-pressed={selected?.deal_id === d.deal_id}
                  onClick={() => pick(d)}
                >
                  <span className="stack">
                    <BrandIcon brand={d.brand} />
                    <Avatar name={d.creator} />
                  </span>
                  <span className="queue-body">
                    <span className="row spread">
                      <strong>{d.brand}</strong>
                      <time>{d.latest && dateLabel(d.latest)}</time>
                    </span>
                    <span className="row spread">
                      {d.creator}
                      <span className="amount" title={d.basis}>
                        {d.amount != null
                          ? (d.basis === "Proposed" ? "" : d.basis + " ") + money(d.amount)
                          : d.basis}
                      </span>
                    </span>
                    <span className={"reason " + d.next_owner}>
                      {d.next_owner === "manager" ? <span className="dot" /> : <Clock3 />}
                      {d.headline}
                    </span>
                  </span>
                </button>
              ))}
              {!matches.length && (
                <div className="empty">
                  <Inbox />
                  No matching deals
                  <button
                    className="link"
                    onClick={() => {
                      filter("");
                      by("");
                    }}
                  >
                    Clear filters
                  </button>
                </div>
              )}
            </div>
            <div className="queue-bottom">
              <button
                disabled={!analysis || busy || !!guide || (held && !custom)}
                onClick={settings}
              >
                <Settings2 /> Analysis settings
              </button>
              <span>
                <ShieldCheck /> Manager review only
              </span>
            </div>
          </aside>
        )}
        <main className="main">
          {error && (
            <div className="error row spread" role="alert">
              {error}
              {provider === "groq" && analysis && selected && !custom && (
                <button onClick={() => pick(selected)}>Use offline demo</button>
              )}
              {analysis ? (
                <button onClick={() => report("")}>Dismiss</button>
              ) : (
                <button onClick={() => location.reload()}>Retry</button>
              )}
            </div>
          )}
          {busy && (
            <div className="loading" role="status">
              <LoaderCircle />{" "}
              {selected
                ? "Analyzing deal…"
                : "Opening the demo… The free server may take a minute to wake up."}
            </div>
          )}
          {busy && !analysis && (
            <div className="skeleton" aria-hidden="true">
              <div />
              <div />
              <div />
            </div>
          )}
          {!inbox &&
            (view === "Negotiation Lab" ? (
              labSource && (
                <Lab
                  key={labSource.input_version}
                  analysis={labSource}
                  brand={labSource === analysis ? selected!.brand : queue[0].brand}
                  done={() => go("Deal Inbox")}
                />
              )
            ) : (
              <Portfolio
                view={view}
                key={view}
                queue={queue}
                events={events}
                clear={() => record([])}
                pick={openPortfolioDeal}
              />
            ))}
          {!!guide && <Guide step={guide} move={walk} busy={busy} />}
          {inbox && held && selected && !busy && (
            <section className="panel hold">
              <h2>Recheck required</h2>
              <p>The updated terms could not be verified. The previous draft is locked.</p>
              {custom ? (
                <button className="btn" onClick={settings}>
                  Edit thread
                </button>
              ) : (
                <button className="btn" onClick={() => pick(selected)}>
                  Reset to original deal
                </button>
              )}
            </section>
          )}
          {inbox && !held && selected && analysis && (
            <Workspace
              key={selected.deal_id}
              guide={guide}
              lab={() => go("Negotiation Lab")}
              log={(message) => log(message, selected)}
              deal={selected}
              analysis={analysis}
              state={state}
              epoch={epoch}
              busy={busy}
              paused={!!modal || !!error}
              change={(next) => load(selected, next)}
              settings={settings}
              groq={provider === "groq"}
              saved={loadSaved}
            />
          )}
        </main>
      </div>
      {(modal === "new" || modal === "edit") && (
        <NewAnalysis
          initial={modal === "edit" ? custom : null}
          provider={provider}
          close={close}
          checking={(input) => {
            if (modal === "edit") {
              hold(true);
              setCustom(input);
            }
          }}
          finish={finish}
        />
      )}
      {modal === "help" && (
        <Modal title="How Countermove works" close={close}>
          <p>
            Choose a synthetic deal from the inbox. The analysis identifies the blocker, who owes
            the next step and what to do next.
          </p>
          <h3>Verify the evidence</h3>
          <p>
            Select a source or a deal term to highlight the original wording. Linked bookings and
            creator notes are private.
          </p>
          <h3>Test the counteroffer</h3>
          <p>
            On Northline, move the booking in Test scenario or replay the legal update. The solver
            keeps the fee and launch fixed and finds the longest allowed window.
          </p>
          <h3>Review before copying</h3>
          <p>
            Only an approved reply can be copied with the app. Nothing is sent, signed or accepted.
            Change a term and review starts over.
          </p>
          <button className="primary" onClick={close}>
            Got it
          </button>
        </Modal>
      )}
      {modal === "model" && analysis && selected && (
        <ModelDialog
          analysis={analysis}
          provider={provider}
          close={close}
          saved={loadSaved}
          recording={
            canRecord
              ? () => {
                  close();
                  void load(selected, { step: 3 }, undefined, "recording");
                }
              : undefined
          }
          run={(approval) => {
            close();
            void load(selected, { ...state, selected_days: undefined }, approval);
          }}
        />
      )}
    </div>
  );
}
