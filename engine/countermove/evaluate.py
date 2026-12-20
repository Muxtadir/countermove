"""Opt-in local inference check. No remote endpoints or saved predictions."""

from time import perf_counter

from . import fixtures
from .api import _run
from .backends import detect_provider
from .intake import Consent, Intake
from .models import Diagnosis
from .quotes import validate_evidence

# Targets are read only after prediction. Development examples, not a holdout.
SAMPLES = [
    (
        "We have the concept, but legal still needs to sign off before we can book.",
        "missing_approval",
    ),
    (
        "The campaign brief is still with our creative team. We don't have a final scope to share yet.",
        "missing_brief",
    ),
    ("I can't commit to a figure until finance confirms our budget.", "uncertain_budget"),
    ("Could we license that video for connected TV as well?", "unanswered_question"),
    ("We will get back to you by January 5, 2027.", "awaiting_promised_reply"),
    ("Everything is confirmed and the agreement has been signed.", "needs_clarification"),
    ("Can you include two more Stories for the same price?", "unanswered_question"),
    (
        "We have no money allocated to the campaign yet. The final spend is undecided.",
        "uncertain_budget",
    ),
]


def main():
    if detect_provider() != "ollama":
        raise SystemExit(
            "Enable AI_PROVIDER=ollama COUNTERMOVE_LOCAL_LLM=llama2 with cloud keys unset."
        )
    consent = Consent(approved=True, provider="ollama")
    cases = [(*fixtures.snapshot(fixtures.DEAL_ID), "exclusivity_conflict")]
    for message, expected in SAMPLES:
        sample = Intake(
            brand="Sample",
            creator="Tester",
            as_of="2026-12-17",
            turns=[{"speaker": "brand", "text": message}],
        )
        cases.append((*sample.snapshot(), expected))
    success = 0
    for index, (thread, bookings, target) in enumerate(cases, 1):
        start = perf_counter()
        result = _run(thread, bookings, consent)
        diagnosis = Diagnosis.model_validate(result["diagnosis"])
        assert diagnosis.evidence and all(validate_evidence(e, thread) for e in diagnosis.evidence)
        ok = diagnosis.blocker.value == target
        if bookings:
            ok = bool(
                ok
                and result["feasibility"].best
                and result["feasibility"].best.exclusivity_days == 45
            )
        print(
            index,
            target,
            diagnosis.blocker.value,
            round(perf_counter() - start, 2),
            "PASS" if ok else "MISS",
            flush=True,
        )
        success += int(ok)
    print(f"{success}/{len(cases)} local development outcomes matched. No Arena measurement.")
    return int(success != len(cases))


if __name__ == "__main__":
    raise SystemExit(main())
