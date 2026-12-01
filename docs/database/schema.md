# Database Schema — Phase 1

**Owner**: Angel Isaac Barbarin Cuevas (DB Lead)
**Scope**: authentication and room catalog (FR-1 to FR-7, FR-14) — everything the M3 test cases (TC-001 to TC-023) need.
**Code**: [`backend/src/db/`](../../backend/src/db/)

Phase 1 has 6 collections. Phase 2 ([section 2.1](#21-phase-2-collections)) adds 6 more for reservations, payments, staff HR data, payroll and hotel policies.

---

## 1. Conventions

| Topic | Rule | Example |
| --- | --- | --- |
| Names | English, `snake_case`; collections in plural | `room_types.price_cents` |
| Catalog `_id` | Readable natural key | `"R-002"`, `"301"` |
| Other `_id` | ObjectId; the API sends it as a 24-character string | `users`, `sessions` |
| Money | Integer MXN cents, taxes included; the API shows pesos | 1,500 MXN → `150000` |
| Instants | BSON Date in UTC (the client is `tz_aware`) | `created_at`, `expires_at` |
| Closed lists | Lowercase codes; the frontend shows the label | `wifi` → "Wi-Fi", `suite` → "Suite" |
| Text | Stored as typed; the frontend escapes it on display | TC-022 c, d |
| Deletion | Logical for room types (`active: false`) | TC-018 step 5 |

---

## 2. Collections

### `users`

One collection for clients, staff and admins: everyone logs in the same way and the role decides the portal.

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id` | ObjectId | Fixed in the seed for the test users | test-data |
| `email` | string | Trimmed and lowercase; unique | BR-07, TC-004 |
| `password_hash` | string | bcrypt `$2b$`, 60 characters; never the password | BR-01, TC-001 step 5 |
| `role` | enum | `user`, `booking_staff`, `cleaning_staff`, `admin` | RBAC, TC-019 |
| `status` | enum | `active`, `terminated`; `terminated` cannot log in | — |
| `first_name` | string or null, optional | 1–60 characters, not blank; the header shows `first_name` + `last_name` | TC-005 step 1, PR #7 review |
| `last_name` | string or null, optional | 1–80 characters, not blank; every surname in one field | PR #7 review |
| `phone` | object or null, optional | `{country_code, number}`, both required inside: `country_code` is `+` and 1–3 digits (`+52`), `number` 4–14 digits without the code. Not unique | PR #7 review |
| `created_at`, `updated_at` | date | — | — |

### `password_reset_tokens`

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id` | ObjectId | — | — |
| `user_id` | ObjectId → `users` | — | — |
| `token_hash` | string | SHA-256 of the token (`hash_token()`); the raw token only goes in the email; unique | BR-06 |
| `status` | enum | `issued`, `used`, `superseded` | ST-1 |
| `created_at` | date | QA edits it directly to simulate expiry | TC-008 |
| `expires_at` | date | `created_at` + 10 minutes | BR-06 |
| `used_at` | date | Required when `status` is `used` | ST-1, TC-023 |
| `superseded_at` | date | Required when `status` is `superseded` | ST-1 |

- A token is **expired** when `status` is `issued` and `expires_at` is in the past. There is no `expired` status: it depends on the clock.
- Requesting a new token first sets every `issued` token of that user to `superseded` (BR-06).
- An unknown email creates nothing, and the response is the same (BR-08).

### `sessions`

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id` | ObjectId | — | — |
| `token_id` | string | JWT `jti`, or `hash_token()` of an opaque token; unique | TC-005 |
| `user_id` | ObjectId → `users` | — | — |
| `created_at` | date | — | — |
| `expires_at` | date | Session lifetime (short in the test configuration) | TC-005 step 7 |

A session is valid while its document exists **and** `expires_at` is in the future. Logout deletes the document; firing someone deletes all their sessions. Because sessions live in MongoDB, they survive a backend restart (TC-023).

### `payment_cards`

Optional saved cards (the card form of the booking page). The same collection serves clients (BR-15, phase 2) and staff who get paid on the platform; the API decides who may add one, because `$jsonSchema` cannot look at another collection. A user can have zero or more cards.

**The full card number and the CVV are never stored**, not even in tests: the backend keeps only the last 4 digits and drops the CVV after using it, and `additionalProperties: false` rejects any other field (`card_number`, `cvv`).

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id` | ObjectId | — | — |
| `user_id` | ObjectId → `users` | Owner | — |
| `holder_name` | string | 1–100 characters, not blank | "Nombre del titular" |
| `brand` | enum | `visa`, `mastercard`, `amex` | Card logos |
| `last4` | string | Exactly 4 digits | "Número de tarjeta" |
| `exp_month` | int | 1–12 | "Caducidad" |
| `exp_year` | int | 2000–2100 (four digits) | "Caducidad" |
| `created_at`, `updated_at` | date | — | — |

The expiry is two integers rather than a date because it is a month, not an instant. The booking page's two consent checkboxes (rewards program, payment and cancellation terms) are not stored here: accepting terms belongs to each reservation (phase 2).

### `room_types`

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id` | string | `R-###`; the admin creates the next free one | test-data, TC-017 |
| `name` | string | Required, 1–80 characters, not blank | TC-018 b |
| `room_type` | enum | `single`, `double`, `suite` | TC-015, TC-018 c |
| `description` | string, optional | Up to 2,000 characters | FR-7 |
| `price_cents` | int | Greater than 0 | TC-018 d, BR-05 |
| `amenities` | array | No repeats; `wifi`, `balcony`, `minibar` | TC-015 |
| `photos` | array | `{url, alt?}`, up to 20; R-002 has 3 | TC-017 |
| `max_guests` | int, optional | 1–10 | — |
| `bed_configuration` | string, optional | — | — |
| `upgrade_rank` | int, optional | 1 = lowest tier; unique when set | Collision upgrades |
| `active` | bool | `false` = deleted: hidden from search, detail returns 404 | TC-018 step 5 |
| `created_at`, `updated_at` | date | — | — |

With string ids, the TC-017 ids `000000000000000000000000` and `abc` simply do not exist, so the API can answer 404 without errors.

### `room_units`

The 60 physical rooms. No M3 test case uses them yet, but the overbooking capacity (N) is the number of units per type.

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id` | string | Room number, `"101"` to `"510"` | — |
| `floor` | int | ≥ 1 | — |
| `room_type_id` | string → `room_types` | — | — |
| `occupancy` | enum | `vacant`, `occupied` | BR-33 |
| `cleanliness` | enum | `clean`, `dirty`, `cleaning`; an `occupied` room is never `clean` | BR-33 |
| `out_of_order` | bool | Not counted in N, never assigned | — |
| `clean_since` | date or null | When it last became clean (for BR-34) | BR-34 |
| `current_booking_id` | ObjectId or null | Phase 2 | BR-11 |
| `updated_at` | date | — | — |

### 2.1 Phase 2 collections

Reservations, simulated payments, staff HR data, payroll and hotel policies. The validators are in [`backend/src/db/schemas/`](../../backend/src/db/schemas/); the business behaviour and the decisions where the domain docs leave room are in [`docs/backend/README.md`](../backend/README.md).

Two conventions differ from phase 1 on purpose:

- **Calendar dates are `YYYY-MM-DD` strings** (`check_in`, `check_out`, `capture_on` and the day lists). They are hotel calendar days, not instants, so they carry no time zone; `HOTEL_TIMEZONE` decides what today is. Instants (`created_at`, `checked_in_at`...) stay BSON dates in UTC. ISO strings sort and compare like dates, which the `$expr` rule below relies on.
- **Rates are whole percentages** (`70` = 70%) and **hours are numbers** (`7.5`).

#### `reservations`

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id`, `user_id` | ObjectId | — | — |
| `status` | enum | `reserved`, `checked_in`, `checked_out`, `early_departure`, `evicted`, `cancelled` | ST-3 |
| `check_in`, `check_out` | `YYYY-MM-DD` | `check_out` after `check_in` (`$expr`) | BR-02, BR-03 |
| `nights` | int | 1–30, extensions included | BR-03 |
| `guests` | int | 1–10 | BR-04 |
| `rooms_count` | int | 1–5 | BR-04 |
| `virtual_rooms` | array, 1–5 | One element per booked room (below) | BR-25 |
| `total_cents`, `paid_cents`, `refunded_cents` | int | ≥ 0 | 4.2 |
| `payment_status` | enum | `authorized`, `captured`, `voided` | BR-15, BR-16 |
| `card_id` | ObjectId → `payment_cards` | Required | BR-15 |
| `capture_on` | `YYYY-MM-DD` | `check_in - 1 day` | BR-15 |
| `cancelled_at` | date or null | — | — |
| `created_at`, `updated_at` | date | — | — |

Each `virtual_rooms` element: `index`, `room_type_id`, `price_cents` (the booked price, kept after an upgrade), `state` (same values as `status`), `unit_id` (physical room after check-in, else null), `checked_in_at`, `checked_out_at`, and one list of days per fate of a reserved day:

| List | Meaning | Rule |
| --- | --- | --- |
| `virtual_reserved` | Paid, not used yet (the docs' `virtual_reserved` array) | BR-25 |
| `converted` | Consumed by the stay; the check-in day is not refundable | BR-26 |
| `expired` | Passed before check-in | BR-28 |
| `refunded` | Given back (cancellation, early departure) | BR-16, BR-17, BR-27 |
| `forfeited` | Lost on eviction, no refund | backend decision |

#### `payments`

Simulated ledger; no real gateway is charged.

| Field | Type | Rule |
| --- | --- | --- |
| `_id`, `reservation_id`, `user_id` | ObjectId | — |
| `card_id` | ObjectId or null | — |
| `type` | enum | `authorization`, `capture`, `void`, `refund`, `extra_charge`, `rebooking_fee` |
| `amount_cents` | int | ≥ 0 |
| `reason` | string, optional | Up to 200 characters |
| `created_at` | date | — |

#### `staff_profiles`

HR record of each `booking_staff` and `cleaning_staff` user (the admin has none).

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id` | ObjectId | — | — |
| `user_id` | ObjectId → `users` | Unique | — |
| `role` | enum | `booking_staff`, `cleaning_staff` | — |
| `hourly_rate_cents` | int | > 0; the backend keeps it ≥ the role floor | BR-19, BR-20B |
| `tied_to_base` | bool | A base increase updates these employees | BR-20A |
| `hours_worked_in_period`, `total_lifetime_hours` | number | ≥ 0 | BR-21, BR-22 |
| `metrics` | object | `checkins_completed`, `checkouts_completed`, `room_assignments_made`, `collisions_resolved`, `rooms_cleaned`, `active_cleaning_tasks` (ints ≥ 0) | BR-21 |
| `created_at`, `updated_at` | date | — | — |

#### `role_configs`

`_id` is the role (`booking_staff`, `cleaning_staff`): `base_hourly_rate_cents` and `min_hourly_rate_cents` (ints > 0, minimum ≤ base, checked with `$expr`), `updated_at`.

#### `settings`

One document, `_id: "hotel"`: `non_expired_refund_pct`, `expired_refund_pct`, `early_departure_refund_pct` (0–100), `dirty_after_days` (1–365), and `check_in_start`, `check_in_end`, `check_out_start`, `check_out_end`, `day_open`, `day_close` as `HH:MM`; `updated_at`.

#### `payroll_history`

Simulated payouts: `user_id`, `role`, `hours_worked` (number ≥ 0), `hourly_rate_cents` (snapshot), `amount_cents` (≥ 0), `status` (`paid`), `created_at`.

#### Phase 2 seed

`staff_profiles` for U-04 and U-05 at their role's base rate (BR-19); `role_configs` with base salaries of 120 and 90 MXN/h and minimums of 80 and 60 MXN/h (the minimums are not in the domain docs yet); `settings` with the defaults. No reservations, payments or payouts.

#### Known gaps (backend)

- **Overbooking race**: two clients booking the last room of a type at the same moment can both succeed, because the capacity check counts reservations without a lock (see the backend guide). A unique per-night counter updated with one conditional `$inc` would close it.
- **Rates after #11**: `business-rules.md` now refunds early-departure days at `unused_day_refund_rate` (70%), and the seed and the backend defaults still use 50%. There is no setting for `expired_day_rebooking_rate` (the 120% is a constant).

--- | --- | --- |
| `reservations` | A booking of virtual rooms (BR-25) | `user_id`, `status`, `check_in`/`check_out` (`YYYY-MM-DD`), `virtual_rooms[]`, `total_cents`, `paid_cents`, `refunded_cents`, `payment_status` (`authorized`, `captured`, `voided`), `card_id`, `capture_on` |
| `payments` | Simulated ledger | `reservation_id`, `type` (`authorization`, `capture`, `void`, `refund`, `extra_charge`, `rebooking_fee`), `amount_cents`, `reason` |
| `staff_profiles` | HR record per employee | `user_id` (unique), `role`, `hourly_rate_cents`, `tied_to_base`, `hours_worked_in_period`, `total_lifetime_hours`, `metrics` |
| `role_configs` | `_id` is the role | `base_hourly_rate_cents`, `min_hourly_rate_cents` |
| `settings` | One document, `_id: "hotel"` | refund percentages, `dirty_after_days`, check-in/out windows, day open/close |
| `payroll_history` | Simulated payouts | `user_id`, `hours_worked`, `hourly_rate_cents`, `amount_cents`, `status` |

Each element of `reservations.virtual_rooms` is one booked room: `index`, `room_type_id`, `price_cents` (the booked
price, kept even after an upgrade), `state`, `unit_id` (physical room after check-in) and one date list per fate of a
reserved day: `virtual_reserved` (still to be used), `converted` (consumed by the stay), `expired` (passed before
check-in), `refunded` and `forfeited` (eviction).

Seed additions: `staff_profiles` for U-04 and U-05, `role_configs` (booking 120 MXN/h, cleaning 90 MXN/h; minimums 80 and
60) and `settings` with the defaults from BR-29, BR-34 and BR-36.

---

## 3. Indexes

| Collection | Index | Type | Used by |
| --- | --- | --- | --- |
| `users` | `email_unique` `{email: 1}` | Unique | Login, registration, duplicate email (TC-004) |
| `users` | `role_status` `{role: 1, status: 1}` | Normal | Staff lists |
| `password_reset_tokens` | `token_hash_unique` `{token_hash: 1}` | Unique | Opening the email link (TC-007) |
| `password_reset_tokens` | `user_status` `{user_id: 1, status: 1}` | Normal | Superseding older tokens (BR-06) |
| `password_reset_tokens` | `expires_at_ttl` `{expires_at: 1}` | TTL, 1 day after expiry | Cleanup |
| `sessions` | `token_id_unique` `{token_id: 1}` | Unique | Checking every authenticated request |
| `sessions` | `user_id` `{user_id: 1}` | Normal | Ending all sessions of a user |
| `sessions` | `expires_at_ttl` `{expires_at: 1}` | TTL, at expiry | Cleanup |
| `room_types` | `upgrade_rank_unique` `{upgrade_rank: 1}` | Unique, partial | Upgrade order without ties |
| `room_units` | `type_occupancy_cleanliness` | Normal | Assignable rooms of a type; counting N |
| `payment_cards` | `user_id` `{user_id: 1}` | Normal | Cards of a user |
| `reservations` | `user_created`, `status_check_in`, `stay_dates` | Normal | History, front desk lists, availability |
| `payments` | `reservation_id` | Normal | Ledger of a reservation |
| `staff_profiles` | `user_id_unique`, `role` | Unique, normal | Payroll, staff lists |
| `payroll_history` | `user_created` | Normal | Payouts of an employee |

MongoDB removes expired documents about once a minute, so **the API must always compare `expires_at` with the current time** and never rely on the document being gone (TC-005 step 7, TC-008).

---

## 4. Validation

MongoDB checks the shape of every insert and update (`$jsonSchema`, `validationLevel: strict`, `validationAction: error`, `additionalProperties: false`). The schemas are in [`backend/src/db/schemas/`](../../backend/src/db/schemas/); a new field means a PR to that file.

| What | Where | Example |
| --- | --- | --- |
| Types, required fields, enums, patterns | MongoDB | A role outside the list is rejected |
| Simple ranges | MongoDB | `price_cents` > 0 |
| Combinations in one document | MongoDB (`anyOf`) | Occupied and clean is rejected (BR-33) |
| Uniqueness | MongoDB (unique indexes) | Duplicate email |
| Rules about dates or other documents | Backend | BR-02, BR-03, BR-04 |
| Password policy | Backend, before hashing | BR-01 |
| User-facing error messages | Backend | `invalid_email_format`, "Name is required" |
| NoSQL injection | Backend: reject an object where text is expected | TC-022 a, b |
| HTML escaping | Frontend, on display | TC-022 c, d |

A MongoDB validation error that reaches the user is a backend bug (it would be a 500): the backend validates first and MongoDB is the last line of defense.

---

## 5. Seed and reset

The seed matches [`tests/data/test-data.md`](../../tests/data/test-data.md), plus two staff users that are not in that file yet.

| ID | Email | Password | Role | `_id` | Name | Phone |
| --- | --- | --- | --- | --- | --- | --- |
| U-01 | `client1@example.com` | `Client1Pass` | `user` | `000000000000000000000001` | Client One | +52 5500000001 |
| U-02 | `client2@example.com` | `Client2Pass` | `user` | `000000000000000000000002` | Client Two | +52 5500000002 |
| U-03 | `admin@example.com` | `AdminPass123` | `admin` | `000000000000000000000003` | Hotel Admin | +52 5500000003 |
| U-04 | `booking1@example.com` | `Booking1Pass` | `booking_staff` | `000000000000000000000004` | Booking Staff One | +52 5500000004 |
| U-05 | `cleaning1@example.com` | `Cleaning1Pass` | `cleaning_staff` | `000000000000000000000005` | Cleaning Staff One | +52 5500000005 |

Names and phones are fictitious. U-04 and U-05 also get one fictitious card each in `payment_cards` (`visa` ending `0004`, 12/2030; `mastercard` ending `0005`, 06/2031), with `_id` `000000000000000000000101` and `…0102`.

It also loads R-001 to R-005 (R-002 with 3 photos, the others with 1) and the 60 physical rooms, all vacant and clean: 101–110 Single, 201–220 Standard Double, 301–310 Deluxe Double, 401–410 Junior Suite, 501–510 Master Suite. The data files are in [`backend/src/db/seed_data/`](../../backend/src/db/seed_data/).

Commands, run from `backend/`:

```bash
python -m src.db.seed            # creates collections, validators, indexes and missing seed documents; never deletes
python -m src.db.seed --reset    # drops the database and loads the seed again
```

- `--reset` only runs on a database whose name ends in `_dev` or `_test`; any other name needs `--force`.
- Without `--reset`, existing documents are never changed, so a password changed in a test (TC-007) survives.
- Tests can call `load_seed(db)` or `reset_database(db)` from `src.db.seed` directly.

### Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `MONGO_URI` | `mongodb://localhost:27017` | Server address (`mongodb://mongo:27017` inside Docker Compose) |
| `MONGO_DB_NAME` | `hoteltrivago_dev` | Database name |
| `MONGO_TIMEOUT_MS` | `5000` | Fail fast when MongoDB is down (TC-021) |
| `BCRYPT_ROUNDS` | `12` | bcrypt cost; use `4` in tests so they stay fast |
| `SEED_ADMIN_PASSWORD` | — | Replaces `AdminPass123` in deployed demos |

---

## 6. Using it from the backend

```python
from datetime import datetime, timezone

from src.db import get_db, hash_password, hash_token, normalize_email, verify_password

db = get_db()

# Login (TC-005, TC-006): look up by the normalized email, compare with bcrypt.
user = db.users.find_one({"email": normalize_email(email), "status": "active"})
ok = user is not None and verify_password(password, user["password_hash"])

# Reset link (TC-007, TC-008): look up by the hash of the token in the URL.
now = datetime.now(timezone.utc)
reset = db.password_reset_tokens.find_one(
    {"token_hash": hash_token(raw_token), "status": "issued", "expires_at": {"$gt": now}}
)
```

- `email`, `password`, `raw_token` must be checked to be strings before they reach a query (TC-022 a).
- `hash_password()` raises `ValueError` for passwords over 72 bytes, the bcrypt limit.

---

## 7. Tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest tests/db --cov=src/db
```

Tests marked `mongo` need a real MongoDB (validators and TTL indexes do not exist in mongomock) and are skipped when none is reachable at `MONGO_TEST_URI` (default `mongodb://localhost:27017`). To run them locally:

```bash
docker run -d --name mongo-test -p 27017:27017 mongo:7
```

The seed tests also check the seed against the QA data files (`tests/data/price-filter.csv`, the TC-015 filters and the TC-016 sort orders).

---

## 8. Pending agreements

| With | Topic |
| --- | --- |
| DevOps | `mongo` service in `docker-compose.yml` (TC-021 uses that name), a named volume, `MONGO_URI` and `MONGO_DB_NAME` in `.env.example`, `make seed` / `make db-reset`, and a MongoDB service in CI for the `mongo` tests |
| Backend | PyMongo (synchronous, fits Flask) instead of Motor; sessions as JWT `jti` + the `sessions` collection; where uploaded room photos are stored (only the URL goes in MongoDB) |
| QA | Add U-04 and U-05 to `tests/data/test-data.md`; whether search filters by room capacity (TC-009 expects R-005, max 1 guest, for 2 guests in 1 room) |
| Frontend | Labels for the codes (`wifi`, `balcony`, `minibar`, `single`, `double`, `suite`) and the 7 seed photos under `/images/rooms/` |
