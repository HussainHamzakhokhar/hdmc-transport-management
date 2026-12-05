# Changelog

All notable changes to HDMC follow the remediation build phases.

## 2026-12-05 — Jeevay Rana Brothers Stone Suppliers

- Rebranded everywhere people see it (website, Urdu text, notifications, emails, Excel, chatbot) from
  HDMC / Hussain Digital Material Carriage to **Jeevay Rana Brothers Stone Suppliers**. Internal codes
  (`HDMC` payer values, `HDMC-…` numbers, URLs) are unchanged.
- New logo text and new owner photo (`frontend/public/logo.png`, `owner-face.jpg`, `login-bg.jpg`).
- 6-digit email code at sign-up removed; admin approval still required.
- Footer on every page (`components/layout/SiteFooter.tsx`): Contact Us — CEO Rana Faisal Abbas, 0300 0071520 —
  and "Hussain Developers Company".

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

## 2026-11-24 — Live updates and Continue with Google

- **Live updates**: every successful write bumps a global data version (`app/core/live.py`, bumped in
  `RequestLoggingMiddleware`). Open screens poll `GET /api/v1/live` every 20 s while visible (and on return to the
  tab/app) via `components/layout/LiveUpdates.tsx`; when the version moves they quietly reload their own (still
  role-scoped) data — lists (`usePaginatedList`), dashboard, trip detail, offers, bills, payments, TanStack queries
  and the notification bell. Hook for new pages: `hooks/useLiveRefresh`.
- **Google sign-in switched on** (`GOOGLE_CLIENT_ID` in backend/.env). In the Android app (v1.2) the button uses
  native Google sign-in (`@capgo/capacitor-social-login`) because Google blocks web sign-in inside WebViews; older
  app versions simply don't show the button. Google sign-in still never grants a role — admin approval required.
- Tests no longer pick up the live Gmail settings from backend/.env.
- **Owner photo**: big sign-in background photo removed (plain HDMC layout); a small round face picture
  (`public/owner-face.jpg`, `components/brand/OwnerFace.tsx`) now sits next to the logo on the sign-in pages, in the
  left menu and in the phone top bar.

## 2026-11-24 — Security hardening (migration 008)

- **Libraries**: Next.js 14.2.16 → 15.5.29 + React 19.2.9 (critical Next.js advisories); FastAPI 0.162.2 /
  Starlette 1.10.0, python-multipart 0.0.33; python-jose (abandoned, CVEs) replaced by PyJWT 2.15.1; unused zod,
  react-hook-form, js-cookie removed. `pip-audit` and `npm audit` both report 0 known vulnerabilities.
- **Brute force**: login / Google / email-code / reset / sign-up / forgot-password counters live in the shared
  kv store (`app/core/security.py`), so they work across Vercel instances: 8 wrong passwords for an account or 30
  from one IP in 15 min → 15 min lock. Real visitor IP from Vercel's x-real-ip. Wrong-email logins take as long
  as wrong passwords (no account probing). Password-reset token is never logged any more.
- **Sessions**: tokens carry `typ=access` + `iat`; `users.tokens_valid_after` (migration 008) voids every older
  access/refresh token on password change, reset or admin password reset. Change-password returns a fresh
  session for the current device. Refresh refuses deleted accounts.
- **Server**: API docs hidden on Vercel; refuses to start with a weak SECRET_KEY; security headers (HSTS, nosniff,
  frame DENY, CSP, no-store on all API data); live CORS allows only the website (no localhost).
- **Files**: uploads must really be PDF/JPG/PNG (magic bytes); names sanitised; new receipts stored as Cloudinary
  "authenticated" assets, opened via signed links that expire after 1 hour (older uploads keep their old links).
- **Excel**: formula injection blocked (`app/utils/excel_safety.py`) in every export.
- **Website**: Content-Security-Policy and other security headers (`next.config.js`); unused API proxy removed.
- **Android app v1.3**: backups / device transfer off, cleartext off, WebView debugging off, download bridge only
  works for the HDMC site with safe file names and Excel/PDF/image types, FileProvider limited to app Downloads.
- **Receipt viewer** (`components/shared/ReceiptViewer.tsx`, provider in the dashboard layout): receipts open in an
  HDMC card (type, trip, upload date, file name) — photos shown, PDFs previewed on desktop / "Open PDF" on phones
  and in the app — with a Download button that saves e.g. "Fuel Receipt - TRP-2026-000012 - 2026-11-24.pdf"
  (old uploads used to download as a nameless file). Used on Receipts, trip page, Bills and Loadings.
- Receipt viewer: PDFs shown without the browser's edit/draw toolbar; HDMC admin can **Delete** a wrong upload
  (confirm first; removes the file from Cloudinary, unlinks it from its record, audit-logged).

## 2026-11-25 — HDMC Assistant (OpenAI chatbot)

- "Ask HDMC" button on every signed-in page (`components/layout/AssistantChat.tsx`): answers how-to questions from
  the HDMC guide (`backend/app/assistant/knowledge.py`) and the person's own data through read-only lookups
  (dashboard, trips, trip detail, contracts, offers, bills, payments, notifications).
- Lookups are GETs to HDMC's own API made in-process with the person's own token (`app/assistant/service.py`), so
  role scoping and redaction are identical to the website. Chat is read-only; it can't change anything.
- Limits: 30 questions/hour and 120/day per person, 1,000 characters per question; off (button hidden) unless
  `GEMINI_API_KEY` (Google AI Studio, free tier; model `gemini-3.5-flash`, backup `gemini-3.1-flash-lite` when
  Google is overloaded) or `OPENAI_API_KEY` is set in backend/.env. Conversation kept only in the browser tab,
  cleared on sign-out; nothing stored on the server.
