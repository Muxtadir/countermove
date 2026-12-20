"""Counterfactuals only. A sandbox never creates evidence, a draft, or a consent."""

from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import Field, StrictBool

from .intake import Booking, Day, Input, Label
from .models import Commitment
from .solver import solve


class Experiment(Input):
    launch: Day
    fee: int = Field(strict=True, ge=0, le=999999999)
    scope: Literal["Reel", "Story", "Post", "Video", "Package"]
    quantity: int = Field(strict=True, ge=1, le=100)
    category: Label
    requested: int = Field(strict=True, ge=1, le=3660)
    floor: int = Field(strict=True, ge=0, le=3660)
    mandatory: StrictBool
    booking: Booking | None

    def evaluate(self):
        bookings = (
            [Commitment(deal_id="sandbox", **self.booking.model_dump())] if self.booking else []
        )
        result = solve(
            launch=self.launch,
            fee=self.fee,
            category=self.category,
            requested_days=self.requested,
            min_days=self.requested if self.mandatory else self.floor,
            commitments=bookings,
        )
        return {
            "best": result.best,
            "minimum": result.min_days,
            "choices": len(result.feasible_days),
            "conflicts": result.conflicting_facts,
            "per_unit": float(
                (Decimal(self.fee) / self.quantity).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            ),
            "scope": self.scope,
        }
