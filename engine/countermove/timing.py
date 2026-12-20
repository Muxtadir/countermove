"""Recheck an explicit brand promise relative to the manager's review date."""

import re
from datetime import date, timedelta

from .models import BlockerKind, Diagnosis, Evidence, Party, Thread, Visibility
from .reader import _launch

# A direct promise at the end of the latest turn only. Relative dates,
# conditional offers and replies after the promise need human interpretation.
_PROMISE = re.compile(
    r"(?:^|[.!]\s+)(?:(?:we|I)(?:['’]ll| will)) "
    r"(?:get back to you|respond|reply|circle back|let you know|send an update) by "
    r"(?P<due>\d{4}-\d{2}-\d{2}|[A-Za-z]{3,9}\.? \d{1,2},? \d{4})[.!]?$",
    re.I,
)


def promised_reply(thread: Thread, review: date | None = None) -> tuple[Diagnosis, dict] | None:
    focal = [m for m in thread.chronological() if m.deal_id == thread.deal_id]
    if not focal:
        return None
    last = focal[-1]
    if last.speaker.casefold() == "manager" or last.visibility != Visibility.EXTERNAL:
        return None
    found = _PROMISE.search(last.text.strip())
    if not found:
        return None
    due = _launch(found["due"])
    if not due or due == date.max:
        return None
    checked = review or last.timestamp
    if checked < last.timestamp:
        raise ValueError("Review date precedes the last message.")
    overdue = checked > due
    days = (checked - due).days
    if overdue:
        summary = f"The brand promised an answer by {due:%B} {due.day}. The thread is now {days} day{'s' if days != 1 else ''} past that deadline without a reply."
    else:
        summary = f"The brand has through {due:%B} {due.day} to reply. Hold the follow-up until the next day."
    return Diagnosis(
        blocker=BlockerKind.OVERDUE_REPLY if overdue else BlockerKind.AWAITING_PROMISED_REPLY,
        summary=summary,
        owed_by=Party.BRAND,
        evidence=[Evidence(message_id=last.id, quote=found[0].lstrip(".! \n"))],
    ), {
        "due": due,
        "checked": checked,
        "last": last.timestamp,
        "follow_up": due + timedelta(days=1),
    }
