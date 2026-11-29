# Backend API

Flask REST API in [`backend/src/`](../../backend/src/). The contract is
[`contracts/openapi.yaml`](../../contracts/openapi.yaml) (a test fails when a route and the
contract disagree).

## Layout

| Path | Purpose |
| --- | --- |
| `src/main.py` | `create_app()` factory, CORS, optional first-start database setup |
| `src/config.py` | Settings from environment variables |
| `src/core/` | Error format, input validation, JWT sessions, clock, serializers |
| `src/services/` | Business rules without HTTP: availability, reservations, payments, housekeeping, staff and payroll, policies, mail |
| `src/routes/` | One blueprint per area (`/api/auth`, `/api/rooms`, `/api/reservations`, `/api/staff`, `/api/housekeeping`, `/api/admin/...`) |
| `src/db/` | MongoDB layer: connection, `$jsonSchema` validators, indexes, seed |

## Run and test

```bash
docker compose up --build          # API on http://localhost:8000, demo data loaded on first start
make seed / make db-reset          # load the seed / drop and reload it (dev and test databases)

cd backend
pip install -r requirements-dev.txt
python -m pytest tests --cov=src   # mongomock; no server needed
API_TEST_MONGO_URI=mongodb://localhost:27017 python -m pytest tests/api   # same tests on a real MongoDB, validators on
python -m pylint src
```

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `MONGO_URI` or `MONGO_HOST`/`MONGO_PORT`/`MONGO_USERNAME`/`MONGO_PASSWORD`/`MONGO_AUTH_SOURCE` | `mongodb://localhost:27017` | Database server |
| `MONGO_DB_NAME` or `MONGO_DB` | `hoteltrivago_dev` | Database name |
| `JWT_SECRET` | dev value | Token signing key. **Required (32+ characters) when `APP_ENV=production`** |
| `SESSION_TTL_MINUTES` | `480` | Session lifetime |
| `HOTEL_TIMEZONE` | `America/Mexico_City` | Zone for dates, windows and `TODAY` |
| `CORS_ORIGINS` | `*` | Comma separated allowed origins |
| `FRONTEND_URL` | `http://localhost:5173` | Base of the password reset link |
| `SMTP_HOST`, `SMTP_PORT`, `MAIL_FROM` | unset | Mail catcher for reset emails; without `SMTP_HOST` the email is only logged |
| `UPLOAD_DIR`, `MAX_UPLOAD_BYTES` | `uploads`, 5 MB | Room photo uploads, served from `/media/` |
| `AUTO_SETUP_DB` | `0` (`1` in Compose) | Create collections, validators and seed data at start |
| `BCRYPT_ROUNDS` | `12` | Use `4` in tests |

## Decisions where the documents leave room

| Topic | Decision |
| --- | --- |
| Sessions | JWT (HS256) whose `jti` is a document in `sessions`; valid only while that document exists and has not expired (logout, firing and password reset delete it) |
| Late cancellation refund | BR-29 percentages (70% unused, 50% expired); BR-17's 50% applies to early departure and late arrival |
| Early departure / late arrival | 50% (`early_departure_refund_pct`, `expired_refund_pct`), configurable |
| "Free date change 1 day before check-in" | Allowed while `today <= check_in - 1 day`, same number of nights, no charge |
| Rebooking an expired day | The original day stays paid; the 20% difference to 120% is charged |
| Eviction | Unused days are forfeited (no refund) |
| Check-out window | Check-out opens at `check_out_start`; after `check_out_end` it is still allowed, and staff may add one extra night (`charge_extra_night`), never automatic |
| Minimum salary floor | Seeded at 80 MXN/h (booking) and 60 MXN/h (cleaning); admins can change it |
| Daily jobs | There is no scheduler. Day conversion, expiry, payment capture and dirty-room marking run lazily when a reservation or the housekeeping queue is read, and on `POST /api/admin/maintenance/run` |
| Room photos | Uploaded files are stored on disk (`UPLOAD_DIR`) and only the URL goes in MongoDB; mount a volume to keep them across container restarts |
| Search and capacity | A type is listed when it fits `ceil(guests / rooms)` guests per room and has at least one room left on every night (cap `floor(N * 1.1)`) |

## Known limits

- Two clients booking the last room of a type at the same instant can both succeed (no transaction around the capacity check).
- Seeded demo users have known passwords; set `SEED_ADMIN_PASSWORD` and delete the others before a public deployment.
