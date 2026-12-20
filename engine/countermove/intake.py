"""Ephemeral, user-entered synthetic examples. No contact details or storage."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from .models import Commitment, Evidence, Message, Thread, Visibility


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Consent(Input):
    approved: Literal[True]
    provider: Literal["openai", "anthropic", "ollama", "groq"]

    @field_validator("approved", mode="before")
    @classmethod
    def explicit_consent(cls, value):
        if value is not True:
            raise ValueError("Explicit permission is required.")
        return value


Label = Annotated[str, StringConstraints(min_length=1, max_length=50, pattern=r"^[^\r\n]+$")]
Day = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]


class Turn(Input):
    speaker: Literal["brand", "manager"]
    text: str = Field(min_length=1, max_length=4000)


class Booking(Input):
    brand: Label
    category: Label
    launch: Day
    fee: int = Field(strict=True, ge=0, le=999999999)
    exclusivity_days: int = Field(strict=True, ge=0, le=3660)


class Intake(Input):
    brand: Label
    creator: Label
    as_of: Day
    turns: list[Turn] = Field(min_length=1, max_length=10)
    booking: Booking | None = None
    consent: Consent | None = None

    @field_validator("brand")
    @classmethod
    def distinct_speaker(cls, value):
        if value.casefold() == "manager":
            raise ValueError("Use a different brand name.")
        return value

    def snapshot(self) -> tuple[Thread, list[Commitment]]:
        # Zero-padded IDs preserve user order for turns on the same calendar day.
        focal = "synthetic"
        messages = [
            Message(
                id=f"M{i:02}",
                deal_id=focal,
                timestamp=self.as_of,
                speaker=self.brand if turn.speaker == "brand" else "Manager",
                text=turn.text,
            )
            for i, turn in enumerate(self.turns, 1)
        ]
        commitments = []
        if b := self.booking:
            record = (
                f"{b.brand} · {b.category} · {b.launch.isoformat()} · ${b.fee:,} · "
                f"{b.exclusivity_days} days of exclusivity from launch."
            )
            messages.append(
                Message(
                    id="B1",
                    deal_id="linked",
                    speaker="Signed booking",
                    text=record,
                    visibility=Visibility.INTERNAL,
                    timestamp=self.as_of,
                )
            )
            commitments.append(
                Commitment(
                    deal_id="linked",
                    creator=self.creator,
                    **b.model_dump(),
                    evidence=[Evidence(message_id="B1", quote=record)],
                )
            )
        return Thread(deal_id=focal, creator=self.creator, messages=messages), commitments
