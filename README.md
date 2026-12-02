# HotelTrivago

Final academic testing project for Quality Assurance and Software Engineering.

A monolithic, multi-portal booking and management platform for a single hotel. Clients search and book room types in the **Client Portal**, and staff manage rooms, check-ins, housekeeping and payroll in the **Employee Portal**. It is built with a Python REST API, vanilla JavaScript multi-page frontends and MongoDB, fully containerized with Docker Compose.

---

## Requirements

The functional and non-functional requirements (FR-1 to FR-15, NFRs) and the rules the app follows are documented in `docs/`.

| Document | Content |
| :--- | :--- |
| [Users and actions](docs/architecture/users-and-actions.md) | Roles, portal access and what each role can do, mapped to the FRs |
| [Business rules](docs/architecture/business-rules.md) | Limits and rules (guests, rooms, overbooking, refunds, reset links) |
| [State machines](docs/domain/state-machines.md) | Lifecycle of reservations, rooms and tokens |
| [Rooms and pricing](docs/domain/rooms-and-pricing.md), [Staff and payroll](docs/domain/staff-and-payroll.md) | Domain specs |
| [Traceability matrix](docs/milestones/M3/traceability-matrix.md) | Each requirement and the test cases that verify it |

FR-8 to FR-13 and FR-15 were descoped (single hotel, static prices, no favorites, history or reviews).

---

## Architecture & Technology Stack

| Domain | Technology | Details |
| :--- | :--- | :--- |
| **Backend** | Python 3.11, Flask | REST API, JWT sessions, bcrypt password hashing |
| **Frontend** | Vanilla JS / HTML5 / CSS3 | Multi-portal architecture (Client & Employee) |
| **Tooling / Bundler** | Vite | Multi-Page App (MPA) dev server and build |
| **Database** | MongoDB 8, PyMongo | Document store with schema validation and seed data |
| **Unit & integration tests** | pytest, pytest-cov, mongomock | Backend services, API endpoints and DB layer |
| **System tests (BDD)** | Playwright, playwright-bdd | Gherkin scenarios run in Firefox with Page Objects |
| **Linting & Code Quality** | Pylint, ESLint, Prettier | Pylint runs in CI on every pull request |
| **DevOps & Infra** | Docker Compose, GitHub Actions | Local orchestration and CI pipeline |
| **API contract** | OpenAPI 3 | [`contracts/openapi.yaml`](contracts/openapi.yaml) |

### Dependencies

| Part | File | Main packages |
| :--- | :--- | :--- |
| Backend | [`backend/requirements.txt`](backend/requirements.txt) | flask, gunicorn, pymongo, bcrypt, PyJWT |
| Backend (dev) | [`backend/requirements-dev.txt`](backend/requirements-dev.txt) | pytest, pytest-cov, mongomock, pylint, openapi-spec-validator |
| Frontend | [`frontend/package.json`](frontend/package.json) | vite, eslint, prettier |
| E2E | [`e2e/package.json`](e2e/package.json) | @playwright/test, playwright-bdd |

---

## Application Views

| Client Portal | |
| :---: | :---: |
| ![Room search and results](docs/images/views/client-results.png) | ![Room detail](docs/images/views/client-room-detail.png) |
| Room search and results | Room detail |
| ![Client login](docs/images/views/client-login.png) | ![Register](docs/images/views/client-register.png) |
| Log in | Register |
| ![Reset password](docs/images/views/client-reset-password.png) | ![My account](docs/images/views/client-account.png) |
| Reset password | My account |

| Employee Portal | |
| :---: | :---: |
| ![Employee login](docs/images/views/employee-login.png) | ![Room management](docs/images/views/employee-room-management.png) |
| Staff log in | Room management (admin) |
| ![Check-in](docs/images/views/employee-check-in.png) | ![Housekeeping](docs/images/views/employee-housekeeping.png) |
| Check-in and room assignment | Housekeeping queue |
| ![Staff and payroll](docs/images/views/employee-staff.png) | |
| Staff and payroll | |

---

## Repository Structure

```text
HotelTrivago/
├── .github/
│   └── workflows/ci.yml        # CI: Pylint, backend tests + coverage, Docker smoke test
├── backend/                    # Python API service (Flask)
│   ├── src/                    # API routes, business logic, MongoDB connection, seed
│   ├── tests/                  # Unit and integration tests (pytest, mongomock)
│   ├── Dockerfile
│   └── requirements.txt
├── contracts/
│   └── openapi.yaml            # REST API specification
├── docs/                       # Architecture, domain specs, QA milestones and images
│   ├── architecture/           # Business rules, roles and actions
│   ├── backend/                # Backend guide
│   ├── database/               # MongoDB schema
│   ├── domain/                 # Rooms, pricing, payroll and state machines
│   ├── images/views/           # Screenshots of the app
│   └── milestones/             # Test strategy, plan, cases and traceability matrix
├── e2e/                        # System tests: Gherkin features, steps, Page Objects
├── frontend/                   # Vanilla JS client applications (Vite MPA)
│   ├── public/                 # Static assets (room images)
│   └── src/
│       ├── shared/             # API wrapper, auth and validation utilities
│       ├── client/             # Client booking portal (/client/)
│       └── employee/           # Staff & Admin portal (/employee/)
├── scripts/                    # Helper scripts (backend tests in Docker)
├── tests/data/                 # Test users and CSV data sets for boundary tests
├── .env.example                # Template environment variables
├── docker-compose.yml          # Multi-container orchestration
└── Makefile                    # Shortcuts for seed, DB reset, backend tests and lint
```

---

## Roles and Responsibilities

While all 6 team members contribute across the entire codebase, domain leads oversee verification and standards for each area.

##### Inaki Medina Munguia
**Project Manager (PM):** Scope management, backlog tracking, acceptance criteria, milestone releases.

##### Carlos Emilio Olmedo Navarro
**Frontend Lead:** Multi-portal architecture (/src/client, /src/employee), state flow, shared API consumers.

##### Isaac Ernesto Vasquez Sandoval
**Backend Lead:** API endpoint design, business logic, route handlers, backend performance.

##### Angel Isaac Barbarin Cuevas
**Database (DB) Lead:** MongoDB collections, schema validation, index optimization, initial seed datasets.

##### Gilberto Anaya Mercado
**Quality Assurance (QA) Lead:** End-to-end tests (/e2e), API automated checks, bug tracking, edge case coverage.

##### Fabian Patricio Gaxiola Valades
**DevOps Lead:** Docker container setups, GitHub Actions CI workflows, AWS deployment infrastructure.

## Getting Started

#### Prerequisites
- Docker Desktop (v24+)
- Node.js (v18+) and Python (v3.11+), only to run the tests outside Docker
- Make (optional, for the `Makefile` shortcuts)

#### Run the Application

1) Clone the repository.
```
git clone https://github.com/InakiMedina/HotelTrivago.git
cd HotelTrivago
```

2) Copy the example environment file and set `MONGO_ROOT_PASSWORD`.
```
cp .env.example .env
```

3) Start all services. The backend loads the seed data on first start.
```
docker compose up --build
```

- Client Portal: http://localhost:5173/client/
- Employee Portal: http://localhost:5173/employee/
- Backend API: http://localhost:8000 (contract in [`contracts/openapi.yaml`](contracts/openapi.yaml), guide in [`docs/backend/README.md`](docs/backend/README.md))

Test users (client, admin, booking and cleaning staff) are listed in [`tests/data/test-data.md`](tests/data/test-data.md).

#### Run the Tests

| Suite | Command | Notes |
| :--- | :--- | :--- |
| Backend unit + integration | `cd backend && python -m pytest --cov=src` | Needs `pip install -r requirements-dev.txt`. Also `make backend-test` |
| Backend in Docker | `.\scripts\test-backend-docker.ps1` | No local Python needed |
| Backend lint | `cd backend && python -m pylint src` | Also `make backend-lint` |
| Frontend lint | `cd frontend && npm run lint` | ESLint |
| System tests (BDD) | `docker compose run --rm --build e2e` | Or locally, see [`e2e/README.md`](e2e/README.md) |

The test strategy, plan and test cases are in [`docs/milestones/M3/`](docs/milestones/M3/).

---

## How to Contribute

1. Create a personal branch from `beta` using the naming in the branching strategy below.
2. Keep commits small and use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
3. Before opening the PR, run the tests and the linters of the part you changed (see *Run the Tests*).
4. Open a pull request to `beta` and fill in the PR template.
5. CI must pass and another member must approve the PR before merging.

#### Branching Strategy

**main** deploy branch, can't be modified. 
Update on deliveries or deploys by PR beta -> main
Merge Commit (never Squash or Rebase here, or main and deploy histories will diverge).

**beta** working branch, can't be merged
Updated by pr accepted by another member
requirement to merge:
- All tests passed
- Code coverage ≥ 80%
- No linter errors

**personal branches**
examples:
- docs/api-endpoints-guide
- fix/login-session-timeout
- feat/stripe-webhook-handler
- chore/upgrade-node-runtime
- refactor/auth-middleware

after pr is accepted, branch is deleted
for cleaning them in your local machine:
```
git fetch --prune
```
