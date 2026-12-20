import { ArrowRight, PlayCircle } from "lucide-react";
const tour = [
  [
    "A $12,000 opportunity",
    "Northline wants Maya’s Reel on January 1. Check what 90 days of exclusivity would cover.",
    "Check commitments",
  ],
  [
    "The $18,000 commitment",
    "Fieldwork already has February 15. This private record stays out of the model and the reply.",
    "Reveal the conflict",
  ],
  [
    "The hidden conflict",
    "The requested window includes February 15. The brand’s second message gives us room to negotiate down to 30 days.",
    "Find a safe term",
  ],
  [
    "45 days fit",
    "January 1 through February 14 keeps the fee and launch intact. The next day belongs to Fieldwork.",
    "Generate counteroffer",
  ],
  [
    "Review the counter",
    "Check the draft against the source. This uses a recorded Groq reading and freshly checked terms. Nothing is sent.",
    "Introduce a legal update",
  ],
  [
    "Legal changes the deal",
    "Northline now requires all 90 days. The new message replaces the earlier flexibility and invalidates the draft.",
    "Explain withdrawal",
  ],
  [
    "No compatible offer",
    "Only 45 days are clear. With 90 mandatory, ask legal to reopen the terms or decline. The previous reply cannot be copied.",
    "Finish & reset",
  ],
];
export function Guide({
  step,
  move,
  busy,
}: {
  step: number;
  move: (n: number) => void;
  busy: boolean;
}) {
  const [title, detail, action] = tour[step - 1];
  return (
    <section className="guide" aria-label="Guided demo">
      <div aria-live="polite">
        <span>
          <PlayCircle /> Guided demo · {step} / 7
        </span>
        <h2>{title}</h2>
        <p>{detail}</p>
      </div>
      <div className="row">
        <button className="link" onClick={() => move(0)}>
          Skip
        </button>
        {step > 1 && (
          <button className="btn" disabled={busy} onClick={() => move(step - 1)}>
            Back
          </button>
        )}
        <button
          className="primary"
          disabled={busy}
          onClick={() => move(step === tour.length ? 0 : step + 1)}
        >
          {action}
          <ArrowRight />
        </button>
      </div>
    </section>
  );
}
