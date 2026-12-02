"""Saved payment cards: only the last 4 digits are ever stored."""

import pytest

CARD = {
    "holder_name": "Client One",
    "card_number": "4111 1111 1111 1111",
    "cvv": "123",
    "exp_month": 12,
    "exp_year": 2030,
}


def test_add_list_and_delete(client1, db):
    created = client1.post("/api/payment-cards", CARD)
    assert created.status_code == 201
    card = created.get_json()["card"]
    assert card["brand"] == "visa" and card["last4"] == "1111"
    stored = db.payment_cards.find_one({"last4": "1111"})
    assert "card_number" not in stored and "cvv" not in stored
    assert [c["id"] for c in client1.get("/api/payment-cards").get_json()["cards"]] == [card["id"]]
    assert client1.delete(f"/api/payment-cards/{card['id']}").status_code == 200
    assert client1.get("/api/payment-cards").get_json()["cards"] == []


@pytest.mark.parametrize(("number", "brand"), [("5555555555554444", "mastercard"), ("378282246310005", "amex")])
def test_brands(client1, number, brand):
    assert client1.post("/api/payment-cards", {**CARD, "card_number": number}).get_json()["card"]["brand"] == brand


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"card_number": "1234"}, "invalid_card_number"),
        ({"card_number": "6011111111111117"}, "unsupported_card_brand"),
        ({"cvv": "12"}, "invalid_cvv"),
        ({"cvv": 123}, "invalid_cvv"),
        ({"exp_month": 13}, "invalid_expiry"),
        ({"exp_year": 2020}, "card_expired"),
        ({"holder_name": " "}, "holder_name_required"),
        ({"exp_month": 1, "exp_year": 2026}, "card_expired"),
    ],
)
def test_card_validation(client1, change, code):
    response = client1.post("/api/payment-cards", {**CARD, **change})
    assert response.status_code == 422 and response.get_json()["code"] == code


def test_cards_are_private(client1, client2, anon):
    card_id = client1.post("/api/payment-cards", CARD).get_json()["card"]["id"]
    assert client2.get("/api/payment-cards").get_json()["cards"] == []
    assert client2.delete(f"/api/payment-cards/{card_id}").status_code == 404
    assert anon.get("/api/payment-cards").status_code == 401
    assert client1.delete("/api/payment-cards/not-an-id").status_code == 404


def test_card_in_use_cannot_be_deleted(client1, card, clock):
    from .conftest import days

    client1.post(
        "/api/reservations",
        {
            "check_in": days(clock, 7),
            "check_out": days(clock, 9),
            "guests": 1,
            "rooms": [{"room_type_id": "R-005"}],
            "card_id": card,
        },
    )
    response = client1.delete(f"/api/payment-cards/{card}")
    assert response.status_code == 409 and response.get_json()["code"] == "card_in_use"
