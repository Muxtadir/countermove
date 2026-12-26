import { useEffect, useState } from "react";
import tasks from "../../user-study/tasks.json";
import "./study.css";
const header =
  "participant,task,mode,order,seconds,conflict,days,correct,missed,completed,confidence,ease,feedback";
function csv(v: unknown) {
  const x = String(v).replace(/[\r\n]/g, " ");
  return '"' + (/^[\s=+@-]/.test(x) ? "'" : "") + x.replace(/"/g, '""') + '"';
}
const remote = location.pathname === "/study";
const headers = {
  Authorization: "Bearer " + location.hash.slice(1),
  "Content-Type": "application/json",
};
type Entry = Record<string, string | number>;
function Results({ data, test }: { data: Entry[]; test: Entry[] }) {
  const file = [
    header,
    ...data.map((r) =>
      header
        .split(",")
        .map((k) => csv(r[k]))
        .join(","),
    ),
  ].join("\n");
  return (
    <main className="study">
      <div className="panel">
        <h3>Countermove · Private study</h3>
        <h1>Review results</h1>
        <p>
          {data.length} of 30 decisions saved · TEST excluded ({test.length} checks)
        </p>
        <button onClick={() => location.reload()}>Refresh</button>
        <a
          className="primary"
          download="results.csv"
          href={"data:text/csv;charset=utf-8," + encodeURIComponent(file)}
        >
          Export CSV
        </a>
        <a
          className="primary"
          download="results.json"
          href={"data:application/json," + encodeURIComponent(JSON.stringify(data))}
        >
          Export JSON
        </a>
        {["P01", "P02", "P03", "P04", "P05"].map((id) => (
          <section key={id}>
            <h2>{id}</h2>
            {["manual", "assisted"].map((mode) => {
              const rs = data.filter((r) => r.participant === id && r.mode === mode);
              return (
                <details key={mode}>
                  <summary>
                    {mode} · {rs.length}/3 saved · {rs.filter((r) => r.correct).length} correct ·{" "}
                    {rs.filter((r) => r.missed).length} missed conflicts
                  </summary>
                  {rs.map((r) => (
                    <p key={r.task}>
                      {r.task} · {r.seconds}s · {r.days} days · Confidence {r.confidence}/5 · Ease{" "}
                      {r.ease}/5 · {r.feedback}
                    </p>
                  ))}
                </details>
              );
            })}
          </section>
        ))}
      </div>
    </main>
  );
}
export default function Study() {
  const [session, setSession] = useState<{
    pid: string;
    count: number;
    rows: Entry[];
    test: Entry[];
  } | null>(null);
  useEffect(() => {
    if (!remote) return;
    let active = true;
    fetch("/api/study", { headers })
      .then(async (r) => {
        if (!r.ok) throw Error();
        const x = await r.json();
        if (!active) return;
        setSession(x);
        if (x.pid === "admin") return;
        identify(x.pid);
        save(Array(x.count).fill(""));
        if (x.count) next(x.count === 6 ? 7 : 8);
      })
      .catch(() => warn("Unable to open study. Check your private link or retry later."));
    return () => {
      active = false;
    };
  }, []);

  const [pid, identify] = useState("P01"),
    [step, next] = useState(-1),
    [rows, save] = useState<string[]>([]),
    [start, time] = useState(0),
    [hint, show] = useState(""),
    [busy, lock] = useState(false),
    [error, warn] = useState("");
  if (remote && !session)
    return (
      <main className="study">
        <p>{error || "Opening private study…"}</p>
      </main>
    );
  if (session?.pid === "admin") return <Results data={session.rows} test={session.test} />;
  const n = pid === "TEST" ? 0 : Number(pid.slice(1)) - 1;
  const order = [
    [1, 5, 2, 3, 6, 4],
    [1, 5, 2, 3, 6, 4],
    [4, 6, 3, 2, 5, 1],
    [4, 6, 3, 2, 5, 1],
    [6, 3, 4, 5, 1, 2],
  ][n];
  const assisted = (s: number) => s > 0 && s <= 3 === (n % 2 === 1);
  async function begin(s: number) {
    lock(true);
    warn("");
    try {
      let help = "";
      if (assisted(s)) {
        const t = tasks[order[s - 1]];
        const r = await fetch("/api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            brand: "Pine",
            creator: "Test",
            as_of: "2026-12-01",
            turns: t.email.split("\n").map((text) => ({ speaker: "brand", text })),
            booking: t.booking,
          }),
        });
        if (!r.ok) throw Error();
        const a = await r.json();
        const best = a.feasibility?.best;
        help =
          "Recorded Llama 2 triage · " +
          t.issue +
          " | Calendar check · " +
          (best
            ? "Longest safe term " +
              best.exclusivity_days +
              " days, through " +
              best.exclusivity_end_inclusive
            : "No feasible term. Reopen or decline.");
      }
      show(help);
      next(s);
      time(performance.now());
    } catch {
      warn("Analysis unavailable. Check the local server and retry.");
    } finally {
      lock(false);
    }
  }
  const t = tasks[step === 0 ? 0 : order[step - 1]];
  return (
    <main className="study">
      <div className="panel">
        <h3>Countermove · Review study</h3>
        {step === -1 ? (
          <>
            <h1>Review seven fictional offers</h1>
            <p>
              Practice once, then review six timed cases. Decide if the requested period blocks a
              signed post. Count launch as day one. Give the longest allowed whole-day term or zero
              if none works. Without an explicit minimum, the full request is required.
            </p>
            <p>
              {remote
                ? "Participation is voluntary. Your timed decisions, ratings, elapsed times and optional feedback save after each task for private review. Practice is excluded. Close this tab to stop. Leave out personal details."
                : `Participation is voluntary. Stop by closing this tab. Timing, decisions, ratings and
              comments stay in memory until you export. Share the CSV only with the facilitator.
              Omit personal details.`}
            </p>
            {remote ? (
              <p>Assigned code · {pid}</p>
            ) : (
              <label>
                Assigned code{" "}
                <select value={pid} onChange={(e) => identify(e.target.value)}>
                  {[1, 2, 3, 4, 5].map((i) => (
                    <option key={i}>P0{i}</option>
                  ))}
                </select>
              </label>
            )}
            <button className="primary" onClick={() => begin(0)}>
              I consent · Start practice
            </button>
          </>
        ) : step === 7 ? (
          <>
            <h1>Review complete</h1>
            {remote ? (
              <p>All six decisions are saved. Thank you. You may close this window.</p>
            ) : (
              <a
                className="primary"
                download={pid + ".csv"}
                href={
                  "data:text/csv;charset=utf-8," + encodeURIComponent([header, ...rows].join("\n"))
                }
              >
                Export CSV
              </a>
            )}
          </>
        ) : step === 8 ? (
          <>
            <h1>{rows.length ? "Decision recorded" : "Practice complete"}</h1>
            {!rows.length && (
              <p>No conflict. The 30-day window ends January 30. The signed post is January 31.</p>
            )}
            <button className="primary" disabled={busy} onClick={() => begin(rows.length + 1)}>
              Begin timed task {rows.length + 1}
            </button>
          </>
        ) : (
          <form
            key={step}
            onSubmit={async (e) => {
              e.preventDefault();
              const d = new FormData(e.currentTarget),
                yes = d.get("conflict") === "yes",
                days = Number(d.get("days")),
                done = d.get("conflict") !== "skip";
              if (busy) return;
              if (step && remote) {
                lock(true);
                warn("");
                try {
                  const r = await fetch("/api/study", {
                    method: "POST",
                    headers,
                    body: JSON.stringify({
                      position: step,
                      days,
                      seconds: Math.max(0.01, +((performance.now() - start) / 1000).toFixed(2)),
                      conflict: d.get("conflict"),
                      confidence: Number(d.get("confidence")),
                      ease: Number(d.get("ease")),
                      feedback: d.get("feedback"),
                    }),
                  });
                  if (!r.ok) throw Error();
                } catch {
                  warn(
                    "Save not confirmed. Reload your private link to resume from the last saved decision.",
                  );
                  return;
                } finally {
                  lock(false);
                }
              }
              if (step)
                save([
                  ...rows,
                  [
                    pid,
                    t.id,
                    assisted(step) ? "assisted" : "manual",
                    step,
                    ((performance.now() - start) / 1000).toFixed(2),
                    d.get("conflict"),
                    days,
                    Number(done && yes === t.conflict && days === t.days),
                    Number(!yes && t.conflict),
                    Number(done),
                    d.get("confidence"),
                    d.get("ease"),
                    d.get("feedback"),
                  ]
                    .map(csv)
                    .join(","),
                ]);
              next(step === 6 ? 7 : 8);
            }}
          >
            <h1>
              {step ? "Task " + step + " / 6" : "Practice"} · {hint ? "AI-assisted" : "Manual"}
            </h1>
            <p>{t.email}</p>
            <p>
              Signed {t.booking.category} post · {t.booking.launch} · Date fixed
            </p>
            {hint && <p className="studyHelp">{hint}</p>}
            <label>
              Does the requested window conflict?{" "}
              <select name="conflict" defaultValue="" required>
                <option disabled value="">
                  Choose
                </option>
                <option value="yes">Yes</option>
                <option value="no">No</option>
                <option value="skip">Skip (enter 0)</option>
              </select>
            </label>
            <label>
              Longest permitted term in days (0 to reject){" "}
              <input name="days" type="number" min="0" max="3660" required />
            </label>
            {["confidence", "ease"].map((k) => (
              <label key={k}>
                {k} · 1 low to 5 high{" "}
                <select name={k} required defaultValue="">
                  <option value="" disabled>
                    Rate
                  </option>
                  {[1, 2, 3, 4, 5].map((i) => (
                    <option key={i}>{i}</option>
                  ))}
                </select>
              </label>
            ))}
            <label>
              Feedback (optional) <input name="feedback" maxLength={300} />
            </label>
            <button disabled={busy} className="primary">
              Record decision
            </button>
          </form>
        )}
        {error && <p role="alert">{error}</p>}
      </div>
    </main>
  );
}
