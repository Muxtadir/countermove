import { NewAnalysis } from "./components/NewAnalysis";
import { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  Plus,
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
import { BrandIcon, Modal } from "./components/Shared";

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
  function finish(input: CustomThread, result: Analysis) {
    current.current?.abort();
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
        show(result);
        setState(next);
      }
    } catch (e) {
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
      if (ctl.signal.reason === "timeout") report("The request timed out. Try again.");
      else if (!ctl.signal.aborted)
        report(e instanceof Error ? e.message : "Analysis unavailable.");
    } finally {
      clearTimeout(timeout);
      if (ctl === current.current) loading(false);
    }
  }
  function pick(deal: QueueDeal) {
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
          report("Could not open the deal inbox. Check the local API.");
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
      (!owner || d.next_owner === owner) &&
      [d.brand, d.creator, d.headline, d.campaign]
        .join(" ")
        .toLowerCase()
        .includes(search.trim().toLowerCase()),
  );
  const close = () => open(null);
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
  const settings = () => {
    drawer(false);
    open(custom ? "edit" : "model");
  };
  return (
    <div className={`app ${collapsed ? "collapsed" : ""} ${mobile ? "expanded" : ""}`}>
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
              matchMedia("(max-width: 970px)").matches ? drawer(!mobile) : collapse(!collapsed)
            }
          >
            <PanelLeft />
          </button>
          <span className="workspace-label">Deal workspace</span>
        </div>
        <div className="row utilities">
          <button
            className="btn new"
            onClick={() => {
              drawer(false);
              open("new");
            }}
            disabled={busy}
            aria-label="New analysis"
            title="New analysis"
          >
            <Plus />
            <span>New analysis</span>
          </button>
          <button className="mode" disabled={!analysis || busy} onClick={settings}>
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
            TM
          </span>
        </div>
      </header>
      <div className="layout">
        {mobile && (
          <button className="shade" aria-label="Close inbox" onClick={() => drawer(false)} />
        )}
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
                <option value="">All deals</option>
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
                <BrandIcon brand={d.brand} />
                <span className="queue-body">
                  <strong>{d.brand}</strong>
                  <span>{d.creator}</span>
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
            <button disabled={!analysis || busy} onClick={settings}>
              <Settings2 /> Analysis settings
            </button>
            <span>
              <ShieldCheck /> Manager review only
            </span>
          </div>
        </aside>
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
          {selected && analysis && (
            <Workspace
              key={selected.deal_id}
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
