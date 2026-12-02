"""FR-4 to FR-7 and FR-14 (TC-009 to TC-019, TC-022 b/c/d)."""

import io
from datetime import timedelta

import pytest

from .conftest import days


def ids(response):
    return [room["id"] for room in response.get_json()["rooms"]]


def search(anon, clock, start=7, end=9, guests=1, rooms=1, **extra):
    query = {"check_in": days(clock, start), "check_out": days(clock, end), "guests": guests, "rooms": rooms, **extra}
    return anon.get("/api/rooms", query_string=query)


def test_list_without_dates_returns_every_room_cheapest_first(anon):
    response = anon.get("/api/rooms")
    assert ids(response) == ["R-005", "R-001", "R-002", "R-003", "R-004"]
    assert response.get_json()["rooms"][0]["price"] == 450


def test_search_shows_the_total_for_the_stay(anon, clock):
    rooms = search(anon, clock).get_json()["rooms"]
    assert len(rooms) == 5
    assert rooms[0]["nights"] == 2 and rooms[0]["total_cents"] == 90000


@pytest.mark.parametrize(("guests", "expected"), [(1, 5), (2, 4), (3, 3), (4, 3)])
def test_search_hides_rooms_too_small_for_the_party(anon, clock, guests, expected):
    assert len(search(anon, clock, guests=guests).get_json()["rooms"]) == expected


@pytest.mark.parametrize(
    ("start", "end", "guests", "rooms", "ok", "code"),
    [
        (-1, 1, 2, 1, False, "checkin_in_past"),
        (0, 1, 2, 1, True, None),
        (7, 7, 2, 1, False, "checkout_not_after_checkin"),
        (7, 8, 2, 1, True, None),
        (7, 37, 2, 1, True, None),
        (7, 38, 2, 1, False, "stay_too_long"),
        (7, 9, 0, 1, False, "guests_out_of_range"),
        (7, 9, 1, 1, True, None),
        (7, 9, 10, 3, True, None),
        (7, 9, 11, 1, False, "guests_out_of_range"),
        (7, 9, 2, 0, False, "rooms_out_of_range"),
        (7, 9, 2, 1, True, None),
        (7, 9, 10, 5, True, None),
        (7, 9, 10, 6, False, "rooms_out_of_range"),
        (7, 9, 3, 3, True, None),
        (7, 9, 3, 4, False, "rooms_exceed_guests"),
        (7, 9, 10, 1, False, "rooms_too_few"),
    ],
)
def test_search_boundaries(anon, clock, start, end, guests, rooms, ok, code):
    response = search(anon, clock, start, end, guests, rooms)
    assert (response.status_code == 200) is ok
    if not ok:
        assert response.status_code == 422 and response.get_json()["code"] == code


@pytest.mark.parametrize(
    ("query", "code"),
    [
        ({"check_out": "{+9}", "guests": 2, "rooms": 1}, "checkin_required"),
        ({"check_in": "{+7}", "guests": 2, "rooms": 1}, "checkout_required"),
        ({"check_in": "{+7}", "check_out": "{+9}", "guests": "two"}, "invalid_guests"),
        ({"check_in": "2026-13-45", "check_out": "{+9}"}, "invalid_checkin"),
    ],
)
def test_search_missing_or_invalid_fields(anon, clock, query, code):
    query = {k: days(clock, int(v[1:-1])) if isinstance(v, str) and v.startswith("{") else v for k, v in query.items()}
    response = anon.get("/api/rooms", query_string=query)
    assert response.status_code == 422 and response.get_json()["code"] == code


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    [
        (1500, 2000, ["R-002", "R-003"]),
        (1500, 1999, ["R-002"]),
        (1501, 2000, ["R-003"]),
        (1500, 1500, ["R-002"]),
        (0, 450, ["R-005"]),
    ],
)
def test_price_filter_is_inclusive(anon, low, high, expected):
    assert ids(anon.get("/api/rooms", query_string={"min_price": low, "max_price": high})) == expected


@pytest.mark.parametrize(("low", "high"), [(-1, 1000), (2000, 1500), ("abc", 10)])
def test_price_filter_rejects_bad_ranges(anon, low, high):
    response = anon.get("/api/rooms", query_string={"min_price": low, "max_price": high})
    assert response.status_code == 422 and response.get_json()["code"] == "invalid_price_range"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({"room_type": "suite"}, ["R-003", "R-004"]),
        ({"room_type": "suite", "amenities": "balcony"}, ["R-004"]),
        ({"amenities": "balcony"}, ["R-002", "R-004"]),
        ({"room_type": "single"}, ["R-005"]),
        ({"room_type": "single", "amenities": "balcony"}, []),
        ({"amenities": ["wifi", "minibar"]}, ["R-003", "R-004"]),
    ],
)
def test_combined_filters(anon, query, expected):
    assert ids(anon.get("/api/rooms", query_string=query)) == expected


def test_sorting_keeps_filters(anon):
    assert ids(anon.get("/api/rooms", query_string={"sort": "price_desc"})) == [
        "R-004",
        "R-003",
        "R-002",
        "R-001",
        "R-005",
    ]
    assert ids(anon.get("/api/rooms", query_string={"sort": "price_desc", "room_type": "suite"})) == ["R-004", "R-003"]


@pytest.mark.parametrize("query", [{"sort": "foo"}, {"room_type": "penthouse"}, {"amenities": "pool"}])
def test_invalid_options_are_422(anon, query):
    assert anon.get("/api/rooms", query_string=query).status_code == 422


def test_detail(anon):
    room = anon.get("/api/rooms/R-002").get_json()["room"]
    assert len(room["photos"]) == 3 and room["amenities"] == ["wifi", "balcony"] and room["price"] == 1500


@pytest.mark.parametrize("room_id", ["000000000000000000000000", "abc", "%7B%22$ne%22:null%7D"])
def test_unknown_and_malformed_ids_are_404(anon, room_id):
    assert anon.get(f"/api/rooms/{room_id}").status_code == 404


def test_overbooking_cap_removes_a_fully_booked_type(anon, client1, card, clock):
    """Master Suite: 10 rooms, so at most 11 reservations on a night (BR-10)."""
    from src.services.availability import capacity

    with anon.http.application.app_context():
        assert capacity("R-004") == 11 and capacity("R-001") == 22
    body = {
        "check_in": days(clock, 7),
        "check_out": days(clock, 8),
        "guests": 1,
        "rooms": [{"room_type_id": "R-004", "quantity": 1}],
        "card_id": card,
    }
    for _ in range(11):
        assert client1.post("/api/reservations", body).status_code == 201
    assert "R-004" not in ids(search(anon, clock, 7, 8))
    assert "R-004" in ids(search(anon, clock, 8, 9))


# ----------------------------------------------------------------------- admin CRUD
ROOM = {
    "name": "QA Test Room",
    "room_type": "double",
    "price_cents": 120000,
    "photos": [{"url": "/images/rooms/r-001-1.jpg", "alt": "QA"}],
    "amenities": ["wifi"],
}


def test_admin_route_access_control(anon, client1, admin, desk):
    assert anon.post("/api/admin/rooms", ROOM).status_code == 401
    anon.token = "x"
    assert anon.post("/api/admin/rooms", ROOM).status_code == 401
    assert client1.post("/api/admin/rooms", ROOM).status_code == 403
    assert desk.post("/api/admin/rooms", ROOM).status_code == 403
    assert admin.post("/api/admin/rooms", ROOM).status_code == 201


def test_admin_room_crud(admin, anon, clock):
    created = admin.post("/api/admin/rooms", ROOM).get_json()["room"]
    assert created["id"] == "R-006" and created["units"] == 0
    assert "R-006" in ids(anon.get("/api/rooms"))
    updated = admin.put("/api/admin/rooms/R-006", {**ROOM, "price_cents": 130000, "amenities": ["wifi", "balcony"]})
    assert updated.get_json()["room"]["price_cents"] == 130000
    patched = admin.patch("/api/admin/rooms/R-006", {"name": "Renamed"})
    assert patched.get_json()["room"]["name"] == "Renamed" and patched.get_json()["room"]["price_cents"] == 130000
    assert admin.delete("/api/admin/rooms/R-006").status_code == 200
    assert "R-006" not in ids(anon.get("/api/rooms"))
    assert anon.get("/api/rooms/R-006").status_code == 404
    assert "R-006" in [r["id"] for r in admin.get("/api/admin/rooms?include_inactive=true").get_json()["rooms"]]


@pytest.mark.parametrize(
    ("change", "code", "message"),
    [
        ({"name": ""}, "name_required", "Name is required"),
        ({"room_type": None}, "room_type_required", "Room type is required"),
        ({"price_cents": -1}, "invalid_price", "Price must be greater than 0"),
        ({"price_cents": 0}, "invalid_price", "Price must be greater than 0"),
        ({"room_type": "penthouse"}, "invalid_room_type", None),
        ({"amenities": ["pool"]}, "invalid_amenities", None),
        ({"amenities": ["wifi", "wifi"]}, "invalid_amenities", None),
        ({"photos": [{"alt": "no url"}]}, "invalid_photos", None),
        ({"photos": [{"url": "javascript:alert(1)"}]}, "invalid_photos", None),
        ({"name": {"$ne": None}}, "invalid_name", None),
    ],
)
def test_admin_room_validation(admin, db, change, code, message):
    response = admin.post("/api/admin/rooms", {**ROOM, **change})
    assert response.status_code == 422 and response.get_json()["code"] == code
    if message:
        assert response.get_json()["error"] == message
    assert db.room_types.count_documents({}) == 5


def test_price_can_be_sent_in_pesos(admin):
    body = {k: v for k, v in ROOM.items() if k != "price_cents"}
    assert admin.post("/api/admin/rooms", {**body, "price": 999.5}).get_json()["room"]["price_cents"] == 99950


def test_xss_text_is_stored_as_typed_for_the_frontend_to_escape(admin, anon):
    payload = "<img src=x onerror=alert(1)>"
    admin.post("/api/admin/rooms", {**ROOM, "name": payload, "description": "<script>alert('xss')</script> Quiet room"})
    room = anon.get("/api/rooms/R-006").get_json()["room"]
    assert room["name"] == payload and room["description"].startswith("<script>")


def test_cannot_delete_a_room_type_with_open_reservations(admin, client1, card, clock):
    booking = {
        "check_in": days(clock, 7),
        "check_out": days(clock, 9),
        "guests": 1,
        "rooms": [{"room_type_id": "R-005", "quantity": 1}],
        "card_id": card,
    }
    assert client1.post("/api/reservations", booking).status_code == 201
    response = admin.delete("/api/admin/rooms/R-005")
    assert response.status_code == 409 and response.get_json()["code"] == "has_active_reservations"


def test_inventory_management(admin):
    admin.post("/api/admin/rooms", ROOM)
    assert admin.post("/api/admin/rooms/R-006/units", {"floor": 6, "numbers": ["601", "602"]}).status_code == 201
    assert admin.post("/api/admin/rooms/R-006/units", {"floor": 6, "numbers": ["601"]}).status_code == 409
    room = admin.get("/api/admin/rooms/R-006").get_json()["room"]
    assert room["units"] == 2 and room["max_reservations"] == 2
    assert admin.patch("/api/admin/units/601", {"out_of_order": True}).status_code == 200
    assert admin.get("/api/admin/rooms/R-006").get_json()["room"]["units_in_service"] == 1
    assert admin.patch("/api/admin/units/601", {"out_of_order": "yes"}).status_code == 422
    assert admin.delete("/api/admin/units/602").status_code == 200
    assert admin.delete("/api/admin/units/999").status_code == 404
    assert admin.post("/api/admin/rooms/R-006/units", {"floor": 0, "numbers": ["603"]}).status_code == 422
    assert admin.post("/api/admin/rooms/R-006/units", {"floor": 6, "numbers": ["x"]}).status_code == 422


def test_photo_upload(admin, anon):
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
    response = admin.post(
        "/api/admin/rooms/R-001/photos",
        data={"photo": (io.BytesIO(png), "room.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 201
    url = response.get_json()["photo"]["url"]
    assert url.startswith("/media/r-001-") and url.endswith(".png")
    assert anon.get(url).data == png
    assert any(p["url"] == url for p in anon.get("/api/rooms/R-001").get_json()["room"]["photos"])


def test_photo_upload_rejects_non_images(admin):
    response = admin.post(
        "/api/admin/rooms/R-001/photos",
        data={"photo": (io.BytesIO(b"<?php ?>"), "x.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 422 and response.get_json()["code"] == "invalid_photo"
    assert admin.post("/api/admin/rooms/R-001/photos", data={}, content_type="multipart/form-data").status_code == 422


def test_media_rejects_path_tricks(anon):
    assert anon.get("/media/..%2Fsecret").status_code == 404
    assert anon.get("/media/missing.png").status_code == 404


def test_unknown_routes_and_methods_return_json(anon):
    response = anon.get("/api/nothing")
    assert response.status_code == 404 and response.get_json()["code"] == "not_found"
    assert anon.delete("/api/rooms").status_code == 405


def test_timedelta_import_used():
    assert timedelta(days=1).days == 1
