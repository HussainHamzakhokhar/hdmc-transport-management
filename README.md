# Jeevay Rana Brothers Stone Suppliers (HDMC platform)

Contact: CEO Rana Faisal Abbas — 0300 0071520 · Built by Hussain Developers Company.

Transport management platform for a construction-material carriage business (boulder, sand, crush, soil). It connects
everyone involved in moving material from a source to a construction site — the HDMC office, contractors, transport
addas, dumper owners, drivers, petrol pumps and material providers — each with their own dashboard and permissions.

**Live:** <https://hdmc-frontend.vercel.app> (sign-in required) · English / اردو · also available as an Android app.

| Sign-in (desktop) | Phone |
| --- | --- |
| ![HDMC sign-in page](docs/screenshots/sign-in.webp) | ![HDMC on a phone](docs/screenshots/phone.webp) |

## How it works

1. **Contract** — a contractor submits a transport request (material, quantity, route, dates, royalty option).
2. **Review** — HDMC approves it with a quoted fare, rejects it or asks for clarification.
3. **Offers** — HDMC sends transport offers to selected addas and dumper owners, who accept (with a dumper count) or decline.
4. **Allocation** — HDMC confirms allocations, split across several recipients if needed, never above the requirement.
5. **Trips** — recipients assign dumpers and drivers. Each trip gets a **dispatch code** that the petrol pump and the
   loading point use to record fuel and loading.
6. **Checks** — the pump confirms fuel, the material source confirms loading, and the contractor ticks the delivery
   (material OK + weight complete).
7. **Settlement** — the transporter's pay order becomes ready, calculated automatically:
   `fare − commission − fuel − royalty − material`. Paying it in full completes the trip; a printable settlement
   receipt is available for every trip.

Trip lifecycle:

```
DRAFT → ASSIGNED → BUILTY_ISSUED → LOADING → LOADED → ON_ROUTE → REACHED
  → MEASUREMENT_VERIFIED → PAYMENT_PENDING → PAID → COMPLETED
  (CANCELLED from any pre-PAID state)
```

## Features

- **Seven roles:** super admin, contractor, adda manager, dumper owner, driver, fuel provider (petrol pump) and material
  provider — each with its own dashboard and an Excel export.
- **Access requests:** sign-up creates a request; nobody gets access until an admin approves it, assigns the role and
  links the login to its adda / owner / driver / pump / material source.
- **Privacy on the server:** query scoping (`app/core/scoping.py`) and field redaction (`app/core/redaction.py`) —
  contractors never see transporter fares or identities, transporters never see contractor details.
- **Money:** royalty rules per material (per dumper / per ton / fixed / custom), fixed or percentage commission,
  partial payments with idempotency keys, bills and pay orders with audited paid / not-paid ticks, contractor ↔ HDMC
  payment confirmations.
- **Reports:** 14 report types with Excel export, global search, audit log, in-app notifications.
- **Accounts:** one account per email (Gmail dot / +tag variants count as the same), password rules, password-reset
  emails (when SMTP is configured), optional Google sign-in.
- **Forms:** Pakistani phone, CNIC, vehicle-number and name rules on the server (`app/utils/validation.py`) with
  matching hints in the browser (`frontend/lib/validation.ts`).
- **Urdu:** EN | اردو switch on every page (`frontend/contexts/LanguageContext.tsx`, dictionary `frontend/lib/i18n/ur.ts`).

## Tech stack

| Part | Technology |
| --- | --- |
| Backend | Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · Pydantic |
| Database | PostgreSQL (Neon in production) |
| Auth | JWT access tokens (15 min) + refresh token in an httpOnly cookie |
| Frontend | Next.js 15 (App Router) · React 19 · TypeScript · Tailwind CSS · shadcn/ui · TanStack Query |
| Files | Cloudinary (receipts and documents) |
| Hosting | Vercel (frontend and backend as separate projects) |
| Android | Capacitor app that loads the live website (kept in a separate folder) |
| Local stack | Docker Compose with PostgreSQL, Redis and a Celery worker |

On Vercel there is no Redis: refresh tokens, reset tokens, export jobs and caches live in a Postgres `kv_store` table
(migration 005).

## Project structure

```
backend/
  app/api/v1/        REST endpoints (auth, contracts, offers, trips, fuel, payments, bills, reports…)
  app/core/          scoping, redaction, rate limiting, errors, key-value store
  app/services/      business rules (trips and settlements, offers, billing, reports, email)
  app/models/        SQLAlchemy models
  migrations/        Alembic migrations (latest: 008)
  tests/             pytest suite (SQLite and PostgreSQL)
frontend/
  app/(auth)/        sign-in, access request (register), forgot / reset password
  app/(dashboard)/   role dashboards and every management page
  lib/i18n/ur.ts     Urdu dictionary
mobile/              earlier Flutter prototype (not used in production)
deploy-vercel.sh     publish backend + frontend to Vercel
```

## Run it locally

With Docker:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.local.example frontend/.env.local
docker compose up --build
```

- Frontend: http://localhost:3000
- API docs: http://localhost:8000/api/docs

On Windows, `.\start-stack.ps1` builds and starts everything and `.\stop-stack.ps1` stops it.

Demo seed data for local development only: `docker compose exec backend python -m app.seed.demo_data`.
Never run it against the production database.

## Tests and checks

```bash
cd backend && .venv/bin/pytest            # backend tests (SQLite and PostgreSQL)
cd frontend && npx tsc --noEmit && npx next build
```

## Deploy

`bash deploy-vercel.sh` applies database migrations to Neon (`alembic upgrade head`) and deploys the backend and
frontend to Vercel; `bash deploy-vercel.sh --skip-backend` deploys only the frontend. Secrets are read from
`backend/.env`, which is never committed.

## Changelog and credits

See [CHANGELOG.md](CHANGELOG.md). The first version was built by a previous developer; since October 2026 the platform
has been owned and extended by Hussain Hamza Khokhar — move to new infrastructure, the offer workflow and new roles
(migration 006), trip checks, deductions, email verification and Urdu (migration 007), and the Android app.
