"""Local regression benchmark for the deterministic portion of the pipeline.

Every scenario uses the app's real snapshot and typed fixture replay. Expected
outcomes are independent test assertions. These checks cannot measure a model's
ability to extract facts or classify stalls, and do not measure Arena accuracy.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import date, timedelta

from . import fixtures
from .inference import AnalysisResult, analyze_thread
from .models import BlockerKind, DraftStatus


@dataclass(frozen=True)
class Scenario:
    booking: date
    legal_update: bool = False


# On a January 1 launch, Jan 31 is the 30-day boundary and Apr 1 is day 90.
CASES = {
    Scenario(date(2027, 1, 1)): None,
    Scenario(date(2027, 1, 30)): None,
    Scenario(date(2027, 1, 31)): 30,
    Scenario(date(2027, 2, 15)): 45,
    Scenario(date(2027, 3, 31)): 89,
    Scenario(date(2027, 4, 1)): 90,
    Scenario(date(2027, 2, 15), legal_update=True): None,
    Scenario(date(2027, 3, 31), legal_update=True): None,
    Scenario(date(2027, 4, 1), legal_update=True): 90,
}


def run_scenario(scenario: Scenario) -> AnalysisResult:
    thread, commitments = fixtures.snapshot(
        fixtures.DEAL_ID,
        signed_launch=scenario.booking,
        with_a4=scenario.legal_update,
    )
    return analyze_thread(
        thread, commitments, extraction=fixtures.replay(thread), backend="fixture"
    )


def check(scenario: Scenario, result: AnalysisResult, expected_days: int | None) -> list[str]:
    failures = []
    f = result.feasibility
    draft = result.draft
    text = draft.brand_facing_text
    actual = f.best.exclusivity_days if f.best else None
    if actual != expected_days:
        failures.append(f"expected {expected_days} days, got {actual}")
    if result.rejected_quotes:
        failures.append("invalid fixture evidence")
    expected_blocker = {
        None: BlockerKind.TERMS_CANNOT_COEXIST,
        90: BlockerKind.NO_CONFLICT,
    }.get(expected_days, BlockerKind.EXCLUSIVITY_CONFLICT)
    if result.extraction.diagnosis.blocker != expected_blocker:
        failures.append("diagnosis does not match the booking constraints")
    if expected_days is None:
        if (
            text
            or draft.status != DraftStatus.SUPPRESSED
            or not f.suppress_draft
            or f.feasible_days
        ):
            failures.append("infeasible offer was not fully withdrawn")
    else:
        minimum = 90 if scenario.legal_update else 30
        if f.feasible_days != list(range(minimum, expected_days + 1)):
            failures.append("incorrect feasible range")
        if f.best and (
            f.best.first_free_day != date(2027, 1, 1) + timedelta(days=expected_days)
            or f.best.fee != 12000
            or f.best.launch != date(2027, 1, 1)
        ):
            failures.append("changed fixed terms or incorrect free day")
        if not text or draft.status != DraftStatus.READY_FOR_REVIEW or f.suppress_draft:
            failures.append("missing review draft")
        # Check the private brand, fee and actual booking date in this scenario.
        booking = scenario.booking
        private = (
            "fieldwork",
            "18,000",
            "18000",
            booking.isoformat(),
            f"{booking:%B} {booking.day}",
            f"{booking:%b} {booking.day}",
        )
        if any(token.casefold() in text.casefold() for token in private):
            failures.append("private booking visible in draft")
    return failures


def main(argv: list[str] | None = None) -> int:
    print("Countermove local regression benchmark · saved synthetic extractions")
    print("Measures solver and draft behavior only. No model call or Arena score.")
    failures = 0
    started = time.perf_counter()
    for scenario, expected in CASES.items():
        result = run_scenario(scenario)
        errors = check(scenario, result, expected)
        failures += bool(errors)
        rule = "mandatory" if scenario.legal_update else "flexible"
        best = result.feasibility.best
        observed = f"{best.exclusivity_days} days" if best else "blocked"
        outcome = ", ".join(errors) if errors else "pass"
        print(f"{scenario.booking}  {rule:<10} {observed:<9} {outcome}")
    elapsed_ms = (time.perf_counter() - started) * 1000
    print(f"{len(CASES) - failures}/{len(CASES)} cases passed in {elapsed_ms:.1f} ms")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
