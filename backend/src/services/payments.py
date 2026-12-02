"""Simulated payments (BR-15 to BR-17, BR-19): no real gateway is called.

Every movement is a row in ``payments``; the reservation keeps the running
totals (``paid_cents`` and ``refunded_cents``).
"""

from __future__ import annotations

from ..core import clock
from ..core.db import db


def record(reservation: dict, kind: str, amount_cents: int, reason: str) -> None:
    """Add a ledger row and update the reservation totals in memory."""
    db().payments.insert_one(
        {
            "reservation_id": reservation["_id"],
            "user_id": reservation["user_id"],
            "card_id": reservation["card_id"],
            "type": kind,
            "amount_cents": int(amount_cents),
            "reason": reason,
            "created_at": clock.now(),
        }
    )
    if kind in ("capture", "extra_charge", "rebooking_fee"):
        reservation["paid_cents"] += int(amount_cents)
    elif kind == "refund":
        reservation["refunded_cents"] += int(amount_cents)


def percent_of(days: int, day_price_cents: int, pct: int) -> int:
    """Refund for ``days`` days at ``pct`` percent (rounded down to the centavo)."""
    return days * day_price_cents * pct // 100


def capture_if_due(reservation: dict, today) -> bool:
    """Charge the card on ``check_in - 1 day`` (BR-15). True when it just happened."""
    if reservation["payment_status"] != "authorized":
        return False
    if reservation["capture_on"] > today.isoformat():
        return False
    record(reservation, "capture", reservation["total_cents"], "Scheduled capture")
    reservation["payment_status"] = "captured"
    return True
