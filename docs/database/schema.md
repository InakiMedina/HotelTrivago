# Database Schema

**Owner**: Angel Isaac Barbarin Cuevas (DB Lead)
**Scope**: phase 1 covers authentication and the room catalog (FR-1 to FR-7, FR-14), everything the M3 test cases (TC-001 to TC-023) need. Phase 2 adds reservations, simulated payments, application settings, staff and payroll ([`business-rules.md`](../architecture/business-rules.md), [`rooms-and-pricing.md`](../domain/rooms-and-pricing.md), [`staff-and-payroll.md`](../domain/staff-and-payroll.md), [`state-machines.md`](../domain/state-machines.md)).
**Code**: [`backend/src/db/`](../../backend/src/db/)

12 collections: `users`, `password_reset_tokens`, `sessions`, `payment_cards`, `room_types`, `room_units`, `reservations`, `payments`, `settings`, `role_configs`, `work_logs` and `payroll_history`. Staff HR data is stored in `users.staff`.

---

## 1. Conventions

| Topic | Rule | Example |
| --- | --- | --- |
| Names | English, `snake_case`; collections in plural | `room_types.price_cents` |
| Catalog `_id` | Readable natural key | `"R-002"`, `"301"` |
| Other `_id` | ObjectId; the API sends it as a 24-character string | `users`, `sessions` |
| Money | Integer MXN cents, taxes included; the API shows pesos | 1,500 MXN → `150000` |
| Instants | BSON Date in UTC (the client is `tz_aware`) | `created_at`, `expires_at` |
| Calendar dates | UTC midnight of the hotel date; `settings.timezone` decides what the hotel date is | `check_in` 2026-12-01 → `2026-12-01T00:00:00Z` |
| Rates | Integer basis points | 70% → `7000`, 120% → `12000` |
| Durations | Integer minutes; the API shows hours | 8 h → `480` |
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
| `staff` | object or null, optional | HR data of `booking_staff` and `cleaning_staff`; see [Staff and payroll](#staff-and-payroll) | BR-18 to BR-22 |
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

The expiry is two integers rather than a date because it is a month, not an instant. The booking page's two consent checkboxes (rewards program, payment and cancellation terms) are not stored here: accepting the terms is `reservations.terms_accepted_at`, and the rewards program is not part of this hotel.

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
| `max_guests` | int, optional during migration | 1–10 when present; missing legacy values use the backend default of 2 | — |
| `bed_configuration` | string, optional | — | — |
| `upgrade_rank` | int, optional | 1 = lowest tier; unique when set | Collision upgrades |
| `active` | bool | `false` = deleted: hidden from search, detail returns 404 | TC-018 step 5 |
| `created_at`, `updated_at` | date | — | — |

With string ids, the TC-017 ids `000000000000000000000000` and `abc` simply do not exist, so the API can answer 404 without errors.

Search and booking check guest capacity (BR-04): for one category `max_guests × rooms ≥ guests`; for several categories the sum of `max_guests × rooms` must reach `guests`. That check spans the request and several documents, so it belongs in the backend. `max_guests` remains optional until legacy room records are backfilled; missing values use a default capacity of 2.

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
| `current_reservation_id` | ObjectId or null → `reservations` | Reservation staying in the room; canonical field for new writes | BR-11 |
| `current_booking_id` | ObjectId or null → `reservations` | Accepted only for legacy room-unit records during migration | Migration compatibility |
| `updated_at` | date | — | — |

There is no separate `cleaned` state (ST-4): when cleaning finishes on a vacant room it becomes `clean`, and `clean_since` records when, which is what "returned to the assignable pool" means. A room is assignable when it is `vacant`, `clean` and not `out_of_order` (BR-38).

### `reservations`

A client reservation of one or more room types: the "virtual room" of the docs (BR-09, BR-25 to BR-32). Clients never pick a physical room; Booking Staff assign one at check-in.

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id` | ObjectId | — | — |
| `user_id` | ObjectId → `users` | The client | — |
| `card_id` | ObjectId → `payment_cards` | Required: the card is registered when booking | BR-15 |
| `items` | array, 1–5 | `{room_type_id, rooms 1–5, price_cents}`; the nightly price is frozen at booking time, so an upgrade keeps it (price protection) | BR-04, BR-09, 3.2 |
| `guests` | int | 1–10 | BR-04 |
| `check_in`, `check_out` | date | Hotel calendar dates; `check_out` after `check_in` | BR-02, BR-03 |
| `nights` | int | 1–30 | BR-03 |
| `total_cents` | int | Sum of the virtual days | 4.2 |
| `status` | enum | `reserved`, `checked_in`, `checked_out`, `early_departure`, `evicted`, `cancelled` | ST-3 |
| `late_arrival` | bool | The client checked in after `check_in` | ST-3 `Checked_In_Late` |
| `virtual_rooms` | array, 1–5 | One per booked room; its `virtual_reserved` dates are used for availability and overbooking checks | BR-10, BR-25 |
| `virtual_days` | array, 1–150 | Owned-night ledger: one entry per night and virtual room, with `date`, `virtual_room_index`, `room_type_id`, `price_cents`, `status`, and optional physical-room id | BR-25 |
| `assignments` | array | `{room_unit_id, room_type_id, from, to, upgraded}`: check-in, room switches and collision upgrades | BR-26, BR-10 |
| `terms_accepted_at` | date | When the client accepted the payment and cancellation terms (the checkbox of the booking page) | PR #7 review |
| `checked_in_at`, `checked_out_at`, `cancelled_at` | date or null | Required by the status that uses them | ST-3 |
| `created_at`, `updated_at` | date | — | — |

**Virtual days are never removed.** `virtual_rooms` are the availability source: a reserved night leaves `virtual_reserved` when it is converted, expired, refunded, or forfeited. `virtual_days` records the per-night ownership history and is synchronized from each room's date lists:

| Day status | Meaning | Rule |
| --- | --- | --- |
| `reserved` | Paid, not used yet: the "active" entries of `virtual_reserved` | BR-25 |
| `converted` | Consumed: the client slept in `room_unit_id`. The check-in day is converted at check-in and is not refundable | BR-26 |
| `expired` | The date passed before check-in | BR-28 |
| `refunded` | Given back: cancellation or early departure (see `payments`) | BR-16, BR-17, BR-27 |
| `rebooked` | An expired day moved to a new date; the new date is a new `reserved` entry | BR-28, BR-32 |

`virtual_days.status` records ownership/consumption; the virtual room's own `state` records the room's lifecycle. Availability counts dates in `virtual_reserved` and `converted` for active reservations against ⌊N × 1.1⌋, where N is the number of in-service physical rooms. The reservation `status` follows ST-3.

The backend also checks what spans several documents or the request: check-in on or after today (BR-02), at most 5 rooms in total and `rooms ≤ guests` (BR-04), guest capacity with `max_guests`, and remaining capacity based on active reservations' `virtual_rooms`.

### `payments`

Simulated card movements of a reservation; no real gateway is charged (BR-19 note).

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `_id` | ObjectId | — | — |
| `reservation_id`, `user_id` | ObjectId | — | — |
| `card_id` | ObjectId or null | The card charged or refunded | BR-15 |
| `kind` | enum | `authorization`, `capture`, `void`, `refund`, `rebooking_charge`, `extra_night` | BR-15 to BR-17, BR-28, 3.6 |
| `amount_cents` | int | ≥ 0 | — |
| `status` | enum | `scheduled` (needs `scheduled_for`), `succeeded` or `failed` (need `processed_at`), `cancelled` | — |
| `scheduled_for` | date or null | The deferred capture runs at `check_in - 1 day` | BR-15 |
| `processed_at` | date or null | — | — |
| `rate_bp` | int or null | Rate applied to a refund or rebooking charge (snapshot of `settings`) | BR-29 |
| `days` | array of dates | Nights the refund or charge covers | BR-17 |
| `created_at`, `updated_at` | date | — | — |

A booking creates an `authorization` and a `scheduled` `capture`. Cancelling before the deadline cancels the capture and adds a `void` (BR-16). Any refund is a `refund` entry with its rate and days.

### `settings`

One document, `_id: "app"`, with the application values the docs call configurable. If rate management is not implemented (BR-29), the seed values are the defaults.

| Field | Type | Default | Source |
| --- | --- | --- | --- |
| `unused_day_refund_rate_bp` | int, 0–10000 | `7000` (70%) | BR-17, BR-29 |
| `expired_day_refund_rate_bp` | int, 0–10000 | `5000` (50%) | BR-17, BR-29 |
| `expired_day_rebooking_rate_bp` | int, 0–100000 | `12000` (120%, a charge multiplier) | BR-28, BR-32 |
| `dirty_after_days` | int, 1–365 | `10` | BR-34 |
| `check_in_window` | `{start, end}` as `HH:MM` | `15:00`–`22:00` | 3.6 |
| `check_out_window` | `{start, end}` as `HH:MM` | `07:00`–`13:00` | 3.6 |
| `timezone` | IANA name | `America/Mexico_City` | BR-02 |
| `updated_at` | date | — | — |
| `updated_by` | ObjectId or null | Admin who changed it | — |

### `role_configs`

Salary of each staff role; `_id` is the role (`booking_staff`, `cleaning_staff`, `admin`).

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `base_hourly_rate_cents` | int | > 0; copied to every new hire | BR-19 |
| `min_hourly_rate_cents` | int | > 0 and ≤ the base | BR-20B |
| `payroll_type` | enum | `automated`, `exempt` | staff-and-payroll 1 |
| `updated_at` | date | — | — |

### Staff and payroll

`users.staff` (only `booking_staff` and `cleaning_staff`; the admin is exempt from automated payroll):

| Field | Type | Rule | Source |
| --- | --- | --- | --- |
| `hourly_rate_cents` | int | > 0; the backend keeps it ≥ the role floor | BR-19, BR-20B |
| `tied_to_base` | bool | `true` while it follows the role base: a base **increase** updates these employees, a decrease changes nobody. A manual change sets it to `false` | BR-20, BR-20A |
| `hired_at` | date | — | BR-18 |
| `terminated_at` | date or null | Set with `users.status: terminated`, which blocks the login | BR-18 |
| `minutes_in_period` | int | Back to 0 after each payout | BR-22 |
| `lifetime_minutes` | int | Never reset | staff-and-payroll 4 |
| `metrics` | object | `checkins_completed`, `checkouts_completed`, `room_assignments_made`, `collisions_resolved`, `rooms_cleaned`; optional `active_cleaning_tasks` for cleaning staff | BR-21 |

`work_logs`, one document per shift:

| Field | Type | Rule |
| --- | --- | --- |
| `user_id` | ObjectId → `users` | — |
| `started_at` | date | — |
| `ended_at`, `minutes` | date and int, or both null | Null while the shift is open; `ended_at` after `started_at`. A user has at most one open shift |
| `payroll_id` | ObjectId or null → `payroll_history` | The payout that paid it |
| `created_at` | date | — |

`payroll_history`, one document per payout (BR-22):

| Field | Type | Rule |
| --- | --- | --- |
| `user_id` | ObjectId → `users` | — |
| `period_start`, `period_end` | date | End after start; one payout per user and period start |
| `minutes`, `hourly_rate_cents` | int | Snapshots at payout time |
| `gross_cents` | int | `hourly_rate_cents × minutes / 60`, rounded by the backend |
| `status` | enum | `paid` (payroll is simulated) |
| `paid_at` | date | — |
| `card_id` | ObjectId or null | The employee's card, when there is one (PR #7 review) |
| `created_at` | date | — |

### Compatibility during migration

The strict validators accept either the legacy backend document shape or the beta shape for `reservations`, `payments`, `settings`, `role_configs` and `payroll_history`. New writes should use the beta shape; existing legacy records remain valid until they are migrated.

| Collection | Legacy format | Beta format |
| --- | --- | --- |
| `reservations` | `virtual_rooms`, date strings, `card_id`, `payment_status` | `items`, BSON dates, `virtual_rooms`, `virtual_days`, `card_id`, `assignments` |
| `payments` | `type`, `card_id`, optional `reason` | `kind`, `card_id`, `status`, processing dates |
| `settings` | `_id: "hotel"`, percentages and flat time fields | `_id: "app"`, basis-point rates, time windows and timezone |
| `role_configs` | Staff roles without `payroll_type` | Includes admin and `payroll_type` |
| `payroll_history` | `hours_worked`, `amount_cents` | Period snapshots, minutes and `gross_cents` |

`work_logs` remains beta-only. The API uses `virtual_rooms` for availability. Staff endpoints and seed data use `users.staff`; existing `staff_profiles` records must be migrated into that embedded field before the old collection is removed from any deployed database. Before applying the stricter merged schemas to populated data, rename `payment_card_id` to `card_id` in beta reservations/payments/payroll records, backfill beta reservations with `virtual_rooms`, and migrate any `current_booking_id` values to `current_reservation_id`. Legacy payroll entries have no `period_start`, so the unique period index only applies to beta-format payouts. `room_types.max_guests` remains optional until old room records are backfilled.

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
| `reservations` | `user_created` `{user_id: 1, created_at: 1}` | Normal | Legacy reservation history |
| `reservations` | `user_check_in` `{user_id: 1, check_in: 1}` | Normal | "My account" reservation history |
| `reservations` | `status_check_in` `{status: 1, check_in: 1}` | Normal | Today's arrivals and in-house guests for Booking Staff |
| `reservations` | `stay_dates` `{check_in: 1, check_out: 1}` | Normal | Legacy availability queries |
| `payments` | `reservation_id` `{reservation_id: 1}` | Normal | Movements of a reservation |
| `payments` | `status_scheduled_for` `{status: 1, scheduled_for: 1}` | Normal | Running the deferred captures (BR-15) |
| `work_logs` | `user_started_at` `{user_id: 1, started_at: 1}` | Normal | Hours of an employee (BR-21) |
| `work_logs` | `open_shift_unique` `{user_id: 1}` | Unique, partial (`ended_at` null) | One open shift per user |
| `payroll_history` | `user_created` | Normal | Legacy payout history |
| `payroll_history` | `user_period_unique` `{user_id: 1, period_start: 1}` | Unique, partial (`period_start` is a date) | Never paying a beta-format period twice |

MongoDB removes expired documents about once a minute, so **the API must always compare `expires_at` with the current time** and never rely on the document being gone (TC-005 step 7, TC-008).

---

## 4. Validation

MongoDB checks the shape of every insert and update (`$jsonSchema`, `validationLevel: strict`, `validationAction: error`, `additionalProperties: false`). The schemas are in [`backend/src/db/schemas/`](../../backend/src/db/schemas/); a new field means a PR to that file.

| What | Where | Example |
| --- | --- | --- |
| Types, required fields, enums, patterns | MongoDB | A role outside the list is rejected |
| Simple ranges | MongoDB | `price_cents` > 0 |
| Combinations in one document | MongoDB (`anyOf`) | Occupied and clean is rejected (BR-33) |
| Comparing two fields of a document | MongoDB (`$expr` next to `$jsonSchema`) | `check_out > check_in`, floor ≤ base salary, a shift ends after it starts |
| Uniqueness | MongoDB (unique indexes) | Duplicate email |
| Rules about dates or other documents | Backend | BR-02, BR-03, BR-04 |
| Reservation guest capacity | Backend | `max_guests × rooms ≥ guests` (sum category capacities for multi-category bookings) |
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

Phase 2 seed:

- `settings`: the defaults in the table above.
- `role_configs`: base salaries of 120, 90 and 200 MXN per hour (staff-and-payroll section 1). **The minimum floors (100, 75 and 170 MXN per hour) are placeholders**: the docs do not give them yet.
- U-04 and U-05 get `staff` with their role's base salary (BR-19), `tied_to_base: true` and zero counters. The admin has no `staff`.
- No reservations, payments, shifts or payouts: reservations depend on today's date. Tests build them with `src.db.booking.build_reservation()`.

Commands, run from `backend/`:

```bash
python -m src.db.seed            # creates collections, validators, indexes and missing seed documents; never deletes
python -m src.db.seed --reset    # drops the database and loads the seed again
```

With Docker Compose (from the repository root, with the stack running):

```bash
docker compose exec backend python -m src.db.seed
```

- `--reset` only runs on a database whose name ends in `_dev` or `_test`; any other name needs `--force`. The Compose defaults (`hoteltrivago`, and `hoteltrivago_ci` in CI) are therefore protected: inside Compose use the plain seed, or set `MONGO_DB=hoteltrivago_dev` in `.env` for a database you can reset.
- Without `--reset`, existing documents are never changed, so a password changed in a test (TC-007) survives.
- Tests can call `load_seed(db)` or `reset_database(db)` from `src.db.seed` directly.

### Environment variables

`docker-compose.yml` passes the connection as separate variables; `get_db()` builds the address from them. `MONGO_URI`, when set, replaces all of them (handy outside Docker).

| Variable | Default | Purpose |
| --- | --- | --- |
| `MONGO_URI` | — | Full address; wins over the variables below |
| `MONGO_HOST` | `localhost` | Server host (`mongodb` inside Docker Compose) |
| `MONGO_PORT` | `27017` | Server port |
| `MONGO_USERNAME`, `MONGO_PASSWORD` | — | Login; Compose uses the root user from `.env` (`MONGO_ROOT_USERNAME`, `MONGO_ROOT_PASSWORD`) |
| `MONGO_AUTH_SOURCE` | `admin` | Database that holds the user |
| `MONGO_DB_NAME` or `MONGO_DB` | `hoteltrivago_dev` | Database name; Compose sets `MONGO_DB` (default `hoteltrivago`) |
| `MONGO_TIMEOUT_MS` | `5000` | Fail fast when MongoDB is down (TC-021) |
| `BCRYPT_ROUNDS` | `12` | bcrypt cost; use `4` in tests so they stay fast |
| `SEED_ADMIN_PASSWORD` | — | Replaces `AdminPass123` in deployed demos |

---

## 6. Using it from the backend

```python
from datetime import datetime, timezone

from src.db import (
    check_connection,
    get_db,
    hash_password,
    hash_token,
    normalize_email,
    verify_password,
)

db = get_db()

# Health check / TC-021: False (never an exception) when MongoDB is down or the login fails.
database_up = check_connection()

# Login (TC-005, TC-006): look up by the normalized email, compare with bcrypt.
user = db.users.find_one({"email": normalize_email(email), "status": "active"})
ok = user is not None and verify_password(password, user["password_hash"])

# Reset link (TC-007, TC-008): look up by the hash of the token in the URL.
now = datetime.now(timezone.utc)
reset = db.password_reset_tokens.find_one(
    {"token_hash": hash_token(raw_token), "status": "issued", "expires_at": {"$gt": now}}
)
```

Booking (phase 2), with the helpers in `src.db.booking`:

```python
from src.db.booking import Item, build_reservation

reservation = build_reservation(
    user_id=user["_id"], card_id=card["_id"],
    items=[Item(room_type["_id"], rooms, room_type["price_cents"])],
    guests=guests, check_in=check_in, check_out=check_out, now=now,
)
db.reservations.insert_one(reservation)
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

The seed tests also check the seed against the QA data files (`tests/data/price-filter.csv`, the TC-015 filters, the TC-016 sort orders and the rooms table with `max_guests`). Reservation API tests verify the virtual-room availability cap; `test_booking.py` verifies that the builder emits one virtual room per booking and one ownership-ledger day per room per night.

---

## 8. Pending agreements

| With | Topic |
| --- | --- |
| DevOps | `make seed` (`docker compose exec backend python -m src.db.seed`); a CI job that runs `pytest tests/db --cov=src/db` with a MongoDB service so the `mongo` tests and the 80% coverage rule are checked; publishing MongoDB's port if the README's `localhost:27017` is meant for local tools |
| Backend | PyMongo (synchronous, fits Flask) instead of Motor; sessions as JWT `jti` + the `sessions` collection; where uploaded room photos are stored (only the URL goes in MongoDB) |
| Backend | Use `check_connection()` in `/health` or the error handler for TC-021, if wanted |
| PM | Minimum salary floor per role (BR-20B): the seed has placeholders (100, 75, 170 MXN/h); hotel timezone (`America/Mexico_City` assumed) |

Already settled: the Compose service is `mongodb` with a named volume (DevOps), U-04/U-05 and `max_guests` are in `tests/data/test-data.md` and TC-009 uses 1 guest (QA), and the frontend has the code labels and the 7 seed photos (Frontend).
