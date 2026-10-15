# Changelog

All notable changes to HDMC follow the remediation build phases.

## Phase 0 — Architecture Foundation

- PostgreSQL-only schema management (Alembic; removed SQLite `create_all` startup)
- Redis + Celery worker in Docker Compose
- Repository / service / core layering with role-based scoping
- JWT access (15 min) + refresh tokens (httpOnly cookie, Redis-backed)
- Standard paginated API responses and error shape
- Structured logging middleware, pytest infrastructure
- Project hygiene: `.gitignore`, updated README

## Phase 1 — Schema + Platform

- Migration 002: schema alignment (soft delete, Decimal money, builtys table, indexes)
- Role-specific dashboard endpoints with Redis KPI cache
- Frontend: design tokens, shadcn/ui, TanStack Query, cookie auth

## Phase 2 — Master Data

- Scoped paginated CRUD for all master entities
- Frontend DataTable with server pagination and mobile cards

## Phase 3 — Trips + Builty

- Trip aggregate API, builty sub-resource, state machine transitions
- TRP-{YYYY}-{000001} numbering
- Full trip detail UI

## Phase 4 — Financial Sub-records

- Measurement, royalty, fuel, commission nested APIs
- Calculation unit tests
- Measurements / royalty / fuel pages

## Phase 5 — Reaching + Payments

- Reaching confirmation, partial payments, idempotency keys

## Phase 6 — Reports

- 14 report types, Celery background Excel export

## Phase 7 — Polish

- Documents, global search, audit log UI, settings, print styles

## Fix — Login 500 on Vercel

- Refresh tokens, reset tokens, export jobs and caches now live in a Postgres `kv_store` table on Vercel (migration 005) instead of Redis; the free Redis Cloud database had been deleted, crashing every successful login. Docker Compose still uses Redis.

## Offer workflow, new roles, pay orders (migration 006)

- Roles: DRIVER, MATERIAL_PROVIDER, FUEL_PROVIDER added. Public sign-up is now an access request for any of the
  six non-admin roles; nobody gets access until a SUPER_ADMIN approves, assigns the role and links the login to its
  Adda / owner / driver / pump / material source (Access Requests page). Google sign-in (optional, needs
  GOOGLE_CLIENT_ID) only verifies identity, never grants a role.
- Contracts: contractors submit their own requests (royalty option A: HDMC pays / B: contractor pays). Only HDMC
  and the owning contractor can see a contract. HDMC reviews (approve with quoted fare / reject / ask for
  clarification) and publishes TransportOffers.
- Offers: sent to selected Addas / Dumper Owners, who accept (with dumper count) or decline. HDMC confirms
  allocations (partial allocation across recipients, never above the requirement). Recipients assign dumpers and
  drivers, which creates trips in the existing workflow with a dispatch code for the pump and the loading point.
  A dumper can't be on two in-progress trips (DB partial unique index).
- Fuel stations record fuel against dispatch codes (within the authorised litres); material sources record
  loadings. Receipts can be attached to fuel / royalty / material / payment records.
- Royalty is calculated from the material's rule (per dumper / per ton / fixed / custom) and never deducted from
  the dumper fare. Commission can be fixed or a percentage, set per offer. Payments validate amounts, add up
  partial payments, and the trip can only be COMPLETED once reached and fully paid.
- Bills & Pay Orders: consolidated payables/receivables with the paid / not-paid tick mark (audited).
- Role dashboards for all seven roles, each with an Excel export; in-app notifications (bell).
- Privacy: role-based field redaction on trips (contractors never see transporter fares/identities; transporters
  never see contractor identity); contractors/others can no longer list drivers, dumpers or other contractors.

## 2026-10-13 — Fresh start for live testing

- Login page: owner's photo as background (`frontend/public/login-bg.jpg`, `AuthSplitLayout photo`); demo quick-login buttons removed
- Live data wiped (backup JSON in ~/Desktop/HDMC-backups); kept materials, material rates, rate zones, settings and the admin account (new password)

## 2026-10-14 — Checks, deductions, Urdu, email verification

- **Money**: the transporter's settlement is now fare − commission − fuel − royalty − material
  (`royalty_deducted` / `material_deducted` on trips; per-record `deduct_from_fare`; a royalty the
  contractor pays directly is never deducted). Migration 007 recomputes existing trips.
- **Checks on every trip**: contract issued; petrol pump confirms fuel (`POST /fuel-records/{id}/confirm`);
  material source confirms loading (`POST /material-loadings/{id}/confirm`); contractor's delivery check —
  material OK + weight complete (`POST /trips/{id}/delivery-check`). Both ticked → trip moves to Payment
  Pending and the transporter's pay order is "ready"; paying it in full completes the trip automatically.
- Drivers / owners can record "Reached site". Printable settlement receipt at `/trips/{id}/receipt`.
- HDMC admin can move a trip to any timeline step (forward or back) by tapping the step.
- Contractor ↔ HDMC deal: amounts due / received per contract, two-sided payment ticks
  (`POST /contracts/{id}/payment-confirm`) and Excel export (`GET /contracts/export`).
- **Accounts**: one account per email, forever (Gmail dot/+tag variants count as the same; `users.email_key`);
  password rules (8+, letters and numbers, not the name/email, not common, not the old one);
  6-digit email verification code at sign-up when SMTP is configured (`/auth/verify-email`,
  `/auth/resend-code`); forgot-password emails a link. Fixed: Settings → change password did nothing.
- **Forms**: Pakistani phone / CNIC / vehicle number / name rules on every create/update form
  (`app/utils/validation.py`), duplicate CNIC check, readable validation messages, contract date order.
- **UI**: illustrated strip on every page (road, dumper, crusher, pump… per section), dashboard welcome
  banner, illustrated empty states, survey-grid background.
- **Urdu**: EN | اردو switch on every page (`contexts/LanguageContext.tsx`, dictionary `lib/i18n/ur.ts`).
