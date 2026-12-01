"""Saved payment cards (simulated). Only the last 4 digits are stored; the
full number and the CVV are checked and dropped (docs/database/schema.md)."""

from __future__ import annotations

import re

from flask import Blueprint, g, jsonify

from ..core import auth, clock, validation
from ..core.db import db
from ..core.errors import conflict, invalid, not_found
from ..core.serialize import card as card_json

bp = Blueprint("cards", __name__, url_prefix="/api/payment-cards")


def _brand(number: str) -> str:
    if number[0] == "4":
        return "visa"
    if re.match(r"^(5[1-5]|2(2[2-9]|[3-6]\d|7[01]|720))", number):
        return "mastercard"
    if re.match(r"^3[47]", number):
        return "amex"
    raise invalid("unsupported_card_brand", "Only Visa, Mastercard and American Express are accepted")


@bp.get("")
@auth.login_required()
def list_cards():
    """Cards of the logged-in user."""
    cards = db().payment_cards.find({"user_id": g.user["_id"]}).sort("created_at", 1)
    return jsonify(cards=[card_json(doc) for doc in cards])


@bp.post("")
@auth.login_required()
def add_card():
    """Register a card."""
    data = validation.json_body()
    holder = validation.text(data, "holder_name", max_len=100, required_code="holder_name_required")
    raw = data.get("card_number")
    number = re.sub(r"[\s-]", "", raw) if isinstance(raw, str) else ""
    if not re.fullmatch(r"\d{13,19}", number):
        raise invalid("invalid_card_number", "Enter a valid card number")
    cvv = data.get("cvv")
    if not isinstance(cvv, str) or not re.fullmatch(r"\d{3,4}", cvv):
        raise invalid("invalid_cvv", "Enter a valid security code")
    month = validation.integer(
        data.get("exp_month"), "invalid_expiry", "Enter a valid expiry date", minimum=1, maximum=12
    )
    year = validation.integer(
        data.get("exp_year"), "invalid_expiry", "Enter a valid expiry date", minimum=2000, maximum=2100
    )
    today = clock.today()
    if (year, month) < (today.year, today.month):
        raise invalid("card_expired", "The card has expired")
    now = clock.now()
    doc = {
        "user_id": g.user["_id"],
        "holder_name": holder,
        "brand": _brand(number),
        "last4": number[-4:],
        "exp_month": month,
        "exp_year": year,
        "created_at": now,
        "updated_at": now,
    }
    doc["_id"] = db().payment_cards.insert_one(doc).inserted_id
    return jsonify(card=card_json(doc)), 201


@bp.delete("/<card_id>")
@auth.login_required()
def delete_card(card_id: str):
    """Remove a card that is not backing an open reservation."""
    oid = validation.object_id(card_id)
    doc = db().payment_cards.find_one({"_id": oid, "user_id": g.user["_id"]}) if oid else None
    if doc is None:
        raise not_found("card_not_found", "Card not found")
    if db().reservations.count_documents({"card_id": oid, "status": {"$in": ["reserved", "checked_in"]}}):
        raise conflict("card_in_use", "The card is used by an open reservation")
    db().payment_cards.delete_one({"_id": oid})
    return jsonify(message="Card removed")
