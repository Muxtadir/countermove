"""Named synthetic demo data (fictional creator Maya Ortiz).

This is custom demo data, kept entirely separate from any official kit. The
thread, the signed booking commitment, and the SAVED typed extraction below are
all hand-authored. The saved extraction is "fixture playback": pre-recorded
typed output for the Maya thread, used when no live LLM is configured. It is
NEVER presented as live model output — callers label it as fixture.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .models import (
    BlockerKind,
    Commitment,
    Diagnosis,
    Evidence,
    Extraction,
    Message,
    Party,
    Term,
    TermKind,
    TermState,
    Thread,
    Visibility,
)

CREATOR = "Maya Ortiz"
DEAL_ID = "northline-reel-2027"
SIGNED_DEAL_ID = "fieldwork-booking-2027"
CATEGORY = "footwear"

# --------------------------------------------------------------------------- #
# Messages (exact source text — quotes must match these verbatim)             #
# --------------------------------------------------------------------------- #
A1 = Message(
    id="A1",
    speaker="Northline",
    timestamp=date(2026, 12, 11),
    text=(
        "We can do $12,000 for one Reel on January 1, 2027. We need 90 calendar "
        "days of footwear exclusivity, starting on the day it posts."
    ),
    visibility=Visibility.EXTERNAL,
    deal_id=DEAL_ID,
)
A2 = Message(
    id="A2",
    speaker="Northline",
    timestamp=date(2026, 12, 12),
    text=(
        "We prefer the full 90 days but can consider any term of at least 30 "
        "days. Same fee and launch date."
    ),
    visibility=Visibility.EXTERNAL,
    deal_id=DEAL_ID,
)
A3 = Message(
    id="A3",
    speaker="Maya",
    timestamp=date(2026, 12, 13),
    text=(
        "I'm good with the fee and the Reel. I can't sign until we check the "
        "other shoe campaign. Please keep that deal private."
    ),
    visibility=Visibility.INTERNAL,
    deal_id=DEAL_ID,
)
B1 = Message(
    id="B1",
    speaker="Signed booking",
    timestamp=date(2026, 11, 1),  # booked before the Northline thread
    text=(
        "Maya will post a sponsored footwear Reel for Fieldwork on February 15, "
        "2027. The fee is $18,000. The date is fixed. There are no restrictions "
        "on other dates."
    ),
    visibility=Visibility.INTERNAL,
    deal_id=SIGNED_DEAL_ID,
)

# The simulated late message that supersedes A2 (behaviour 5).
A4 = Message(
    id="A4",
    speaker="Northline",
    timestamp=date(2026, 12, 18),
    text=(
        "Update from legal. All 90 days are mandatory, and we can't allow "
        "exceptions or move the launch."
    ),
    visibility=Visibility.EXTERNAL,
    deal_id=DEAL_ID,
)


def maya_thread(include_a4: bool = False) -> Thread:
    """The Northline deal thread. ``include_a4`` appends the stricter legal update."""
    msgs = [A1, A2, A3, B1]
    if include_a4:
        msgs = [A1, A2, A3, B1, A4]
    return Thread(deal_id=DEAL_ID, creator=CREATOR, messages=msgs)


def signed_commitment() -> Commitment:
    """The binding Fieldwork booking that constrains feasibility."""
    return Commitment(
        deal_id=SIGNED_DEAL_ID,
        brand="Fieldwork",
        category=CATEGORY,
        launch=date(2027, 2, 15),
        fee=18_000,
        exclusivity_days=0,  # the signed booking imposes no exclusivity itself
        visibility=Visibility.INTERNAL,
        evidence=[
            Evidence(
                message_id="B1",
                quote=(
                    "Maya will post a sponsored footwear Reel for Fieldwork on February 15, 2027."
                ),
            )
        ],
    )


# --------------------------------------------------------------------------- #
# SAVED typed extractions (fixture playback)                                  #
# --------------------------------------------------------------------------- #
def _base_terms() -> list[Term]:
    return [
        Term(
            kind=TermKind.FEE,
            state=TermState.PROPOSED,
            value="12000",
            evidence=[Evidence(message_id="A1", quote="We can do $12,000 for one Reel")],
        ),
        Term(
            kind=TermKind.LAUNCH_DATE,
            state=TermState.PROPOSED,
            value="2027-01-01",
            evidence=[Evidence(message_id="A1", quote="for one Reel on January 1, 2027")],
        ),
        Term(
            kind=TermKind.CATEGORY,
            state=TermState.PROPOSED,
            value=CATEGORY,
            evidence=[Evidence(message_id="A1", quote="footwear exclusivity")],
        ),
        Term(
            kind=TermKind.DELIVERABLE,
            state=TermState.CONFIRMED,
            value="one Reel",
            evidence=[
                Evidence(message_id="A1", quote="one Reel"),
                Evidence(message_id="A3", quote="I'm good with the fee and the Reel"),
            ],
        ),
    ]


def saved_extraction(include_a4: bool = False) -> Extraction:
    """Pre-recorded typed extraction for the Maya thread.

    Before A4: exclusivity is FLEXIBLE (30..90). After A4: a new mandatory-90
    term supersedes the flexible one, and the diagnosis flips to
    "terms cannot coexist".
    """
    terms = _base_terms()
    if not include_a4:
        terms.append(
            Term(
                kind=TermKind.EXCLUSIVITY_DAYS,
                state=TermState.FLEXIBLE,
                value="90",
                min_value=30,
                max_value=90,
                evidence=[
                    Evidence(
                        message_id="A1",
                        quote="We need 90 calendar days of footwear exclusivity",
                    ),
                    Evidence(
                        message_id="A2",
                        quote="can consider any term of at least 30 days",
                    ),
                ],
            )
        )
        diagnosis = Diagnosis(
            blocker=BlockerKind.EXCLUSIVITY_CONFLICT,
            summary=(
                "The $12,000 Reel is agreed on fee and deliverable, but the "
                "requested 90-day footwear exclusivity would cover a signed "
                "footwear booking. Northline allows any term of at least 30 days, "
                "so a shorter exclusivity can clear the conflict."
            ),
            owed_by=Party.MANAGER,
            evidence=[
                Evidence(message_id="A2", quote="can consider any term of at least 30 days"),
                Evidence(
                    message_id="A3", quote="I can't sign until we check the other shoe campaign"
                ),
            ],
            unknowns=[],
        )
        return Extraction(deal_id=DEAL_ID, terms=terms, diagnosis=diagnosis, supersessions=[])

    # include_a4: A4 supersedes A2's flexibility.
    terms.append(
        Term(
            kind=TermKind.EXCLUSIVITY_DAYS,
            state=TermState.SUPERSEDED,
            value="90",
            min_value=30,
            max_value=90,
            superseded_by="A4",
            evidence=[Evidence(message_id="A2", quote="can consider any term of at least 30 days")],
        )
    )
    terms.append(
        Term(
            kind=TermKind.EXCLUSIVITY_DAYS,
            state=TermState.CONFIRMED,  # brand now treats 90 as mandatory
            value="90",
            min_value=90,
            max_value=90,
            evidence=[Evidence(message_id="A4", quote="All 90 days are mandatory")],
        )
    )
    diagnosis = Diagnosis(
        blocker=BlockerKind.TERMS_CANNOT_COEXIST,
        summary=(
            "Legal now requires the full 90 days with no exceptions and no launch "
            "change. A 90-day footwear exclusivity from January 1 covers the "
            "signed February 15 footwear booking, so the two cannot coexist. "
            "Recommend declining for manager review."
        ),
        owed_by=Party.MANAGER,
        evidence=[
            Evidence(
                message_id="A4",
                quote="All 90 days are mandatory, and we can't allow exceptions or move the launch",
            ),
        ],
        unknowns=[],
    )
    return Extraction(
        deal_id=DEAL_ID,
        terms=terms,
        diagnosis=diagnosis,
        supersessions=[("A2", "A4")],
    )


# Synthetic inbox, frozen as of Dec 17. "Next" is the party who owes the work.
# Each short case is a conversation plus an annotated final turn.


@dataclass(frozen=True)
class Case:
    brand: str
    creator: str
    campaign: str
    headline: str
    blocker: BlockerKind
    owner: Party
    summary: str
    action: str
    messages: tuple[tuple[str, str], ...]
    private_turns: tuple[int, ...] = ()


CASES = {
    "atlas-story-2027": Case(
        "Atlas",
        CREATOR,
        "Travel Stories",
        "Missing brief",
        BlockerKind.MISSING_BRIEF,
        Party.BRAND,
        "Atlas wants a quote, but the scope and usage rights are still open.",
        "Ask for the brief before quoting",
        (
            (
                "Atlas",
                "Could Maya do a travel Stories series in January? We'd love a rate this week.",
            ),
            (
                "Manager",
                "Happy to price it. Could you share the brief, usage rights and frame count?",
            ),
            (
                "Atlas",
                "Our team is still putting the brief together. We haven't set usage or the number of frames.",
            ),
        ),
    ),
    "ember-podcast": Case(
        "Ember",
        "Noah Kim",
        "Podcast integration",
        "Unanswered question",
        BlockerKind.UNANSWERED_QUESTION,
        Party.MANAGER,
        "Ember needs a decision on paid usage before it can finalize the podcast order.",
        "Check usage rights with Noah",
        (
            ("Ember", "We're interested in sponsoring a 60-second mid-roll in Noah's podcast."),
            ("Manager", "The slot is open in January. The standard rate covers the podcast only."),
            (
                "Ember",
                "Can we also run the clip as a paid social ad for six months? We need that answer before issuing the order.",
            ),
        ),
    ),
    "lumen-launch": Case(
        "Lumen",
        "Sofia Patel",
        "Launch video",
        "Pending approval",
        BlockerKind.MISSING_APPROVAL,
        Party.BRAND,
        "The concept is ready, but Lumen's legal team still needs to clear the claims.",
        "Request a decision date from legal",
        (
            ("Lumen", "Please include a product demo in the launch video."),
            ("Manager", "Sofia has sent the revised concept. Can we lock production?"),
            (
                "Lumen",
                "The concept looks good, but we're still waiting for legal approval on the product claims.",
            ),
        ),
    ),
    "forma-spring": Case(
        "Forma",
        "Jules Carter",
        "Spring campaign",
        "Promised reply",
        BlockerKind.AWAITING_PROMISED_REPLY,
        Party.BRAND,
        "Forma promised an answer by December 21. As of December 17, the reply is still on time.",
        "Wait until December 22 to follow up",
        (
            ("Forma", "Could Jules join our spring campaign?"),
            ("Manager", "We can hold the shoot for a few days. When can you confirm the budget?"),
            (
                "Forma",
                "Finance is reviewing the quote. We'll get back to you by December 21, 2026.",
            ),
        ),
    ),
    "sora-license": Case(
        "Sora",
        "Elle Morgan",
        "Serum launch",
        "Licensing restriction",
        BlockerKind.UNANSWERED_QUESTION,
        Party.MANAGER,
        "The $6,400 proposal covers organic use. Retailer display rights are outside the license.",
        "Price retailer rights separately with Elle",
        (
            ("Sora", "We’ve proposed $6,400 for the serum routine and organic reposts."),
            (
                "Manager",
                "Elle’s license covers your own channels only. Retail partners are excluded.",
            ),
            (
                "Sora",
                "Our stockists also want the cut for in-store screens. Can you clear that before we lock the creative?",
            ),
        ),
    ),
    "brio-invoice": Case(
        "Brio",
        "Theo Jameson",
        "Kitchen sessions",
        "Late payment",
        BlockerKind.MISSING_APPROVAL,
        Party.BRAND,
        "The invoice is past due. Finance needs to approve the transfer before a payment date can be confirmed.",
        "Get a payment date from accounts payable",
        (
            (
                "Brio",
                "We’ve received the final kitchen episode and your $4,200 invoice. It’s due December 15.",
            ),
            ("Manager", "The due date has passed. Can you share a remittance reference?"),
            (
                "Brio",
                "Finance hasn’t approved the transfer yet. We can’t release payment until they do.",
            ),
        ),
    ),
    "talo-budget": Case(
        "Talo",
        "Liv Meyer",
        "Sleep journal",
        "Budget gap",
        BlockerKind.UNCERTAIN_BUDGET,
        Party.BRAND,
        "The brand ceiling is $2,500 below the $10,000 quote. No reduction in scope has been agreed.",
        "Confirm whether a reduced scope is possible",
        (
            ("Talo", "Could Liv create a four-part series on better sleep habits?"),
            ("Manager", "Liv’s quote for four episodes is $10,000 including editing."),
            (
                "Talo",
                "Our budget stops at $7,500. We need to check internally before changing the episode count.",
            ),
        ),
    ),
    "rove-scope": Case(
        "Rove",
        "Iris Chen",
        "Studio tour",
        "Scope change",
        BlockerKind.NEEDS_CLARIFICATION,
        Party.MANAGER,
        "Rove added a live session to the original proposal. The fee covers only the edited tour.",
        "Confirm capacity and quote the live session separately",
        (
            ("Rove", "We’d like to offer $5,800 for an edited studio tour."),
            (
                "Manager",
                "That covers one edit and one revision. Any extra production needs a separate quote.",
            ),
            (
                "Rove",
                "The team now wants a live Q&A on launch day as well. Could we include that for the same fee?",
            ),
        ),
        private_turns=(2,),
    ),
}


# The five original threads remain the focused inbox. Other cases are in All deals.
PORTFOLIO = {
    DEAL_ID: ("Fitness", 12000, "Proposed"),
    "atlas-story-2027": ("Travel", None, "Unquoted"),
    "ember-podcast": ("Lifestyle", None, "Unquoted"),
    "lumen-launch": ("Technology", None, "Unquoted"),
    "forma-spring": ("Fashion", None, "Undisclosed"),
    "sora-license": ("Beauty", 6400, "Proposed"),
    "brio-invoice": ("Food", 4200, "Invoice"),
    "talo-budget": ("Wellness", 7500, "Budget"),
    "rove-scope": ("Lifestyle", 5800, "Proposed"),
}


def snapshot(
    deal_id: str,
    *,
    signed_launch: date | None = None,
    with_a4: bool = False,
    step: int | None = None,
) -> tuple[Thread, list[Commitment]]:
    """Build exactly the messages known at this step, without future evidence."""
    if deal_id == DEAL_ID:
        if step is not None and step not in (1, 2, 3, 4):
            raise ValueError("Invalid replay step")
        through = step or (4 if with_a4 else 3)
        thread = maya_thread(through == 4)
        c = signed_commitment()
        if signed_launch is not None:

            def moved(text: str) -> str:
                return text.replace(
                    "February 15, 2027",
                    f"{signed_launch:%B} {signed_launch.day}, {signed_launch.year}",
                )

            c = c.model_copy(
                update={
                    "launch": signed_launch,
                    "evidence": [
                        Evidence(message_id=e.message_id, quote=moved(e.quote)) for e in c.evidence
                    ],
                }
            )
            thread.messages = [
                m.model_copy(update={"text": moved(m.text)}) if m.id == B1.id else m
                for m in thread.messages
            ]
        thread.messages = thread.chronological()[: through + 1]
        return thread, [c]
    case = CASES[deal_id]
    if (
        with_a4
        or signed_launch
        or (step is not None and step not in range(1, len(case.messages) + 1))
    ):
        raise ValueError("Scenario does not apply to this conversation")
    return Thread(
        deal_id=deal_id,
        creator=case.creator,
        messages=[
            Message(
                id=f"M{i}",
                speaker=s,
                text=text,
                timestamp=date(2026, 12, 14 + i),
                deal_id=deal_id,
                visibility=Visibility.INTERNAL if i in case.private_turns else Visibility.EXTERNAL,
            )
            for i, (s, text) in enumerate(case.messages[:step], 1)
        ],
    ), []


def replay(thread: Thread) -> Extraction:
    """Read only the saved annotations for matching synthetic messages."""
    focal = [m for m in thread.chronological() if m.deal_id == thread.deal_id]
    if not focal:
        raise ValueError("No focal messages")
    if thread.deal_id != DEAL_ID:
        case = CASES.get(thread.deal_id)
        if not case or thread != snapshot(thread.deal_id, step=len(focal))[0]:
            raise ValueError("No saved analysis for this thread")
        last = focal[-1]
        final = len(focal) == len(case.messages)
        return Extraction(
            deal_id=thread.deal_id,
            diagnosis=Diagnosis(
                blocker=case.blocker if final else BlockerKind.NEEDS_CLARIFICATION,
                summary=case.summary
                if final
                else "The conversation is still open. No final decision is recorded.",
                owed_by=case.owner
                if final
                else (Party.BRAND if last.speaker == "Manager" else Party.MANAGER),
                evidence=[Evidence(message_id=last.id, quote=last.text)],
            ),
        )
    if focal != [A1, A2, A3, A4][: len(focal)] or thread.creator != CREATOR:
        raise ValueError("No saved analysis for this thread")
    if len(focal) >= 3:
        return saved_extraction(include_a4=len(focal) == 4)
    base = saved_extraction()
    terms = [
        t.model_copy(update={"state": TermState.PROPOSED, "evidence": t.evidence[:1]})
        if t.kind == TermKind.DELIVERABLE
        else t
        for t in base.terms
    ]
    if len(focal) == 1:
        terms[-1] = terms[-1].model_copy(
            update={
                "state": TermState.PROPOSED,
                "min_value": 90,
                "evidence": terms[-1].evidence[:1],
            }
        )
    return Extraction(
        deal_id=DEAL_ID,
        terms=terms,
        diagnosis=Diagnosis(
            blocker=BlockerKind.EXCLUSIVITY_CONFLICT,
            owed_by=Party.MANAGER,
            summary="Check the proposed footwear exclusivity against Maya's signed campaign.",
            evidence=terms[-1].evidence,
        ),
    )
