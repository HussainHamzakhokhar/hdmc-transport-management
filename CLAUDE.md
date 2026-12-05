# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

HDMC, shown to users as **Jeevay Rana Brothers Stone Suppliers** since 2026-12-05 (keep internal `HDMC` enum values/IDs; user-facing text says Jeevay Rana Brothers; footer in `components/layout/SiteFooter.tsx`; no email code at sign-up) — construction-material transport management. FastAPI + SQLAlchemy 2 + Alembic backend (`backend/`), Next.js 15 App Router (React 19) + TypeScript + Tailwind frontend (`frontend/`). The Android app is a Capacitor WebView in `~/Desktop/HDMC/mobile` that loads the live website, so website changes reach the app without a rebuild.

## Owner
Non-developer owner: explain in plain language, step by step. Never ask for secrets in chat — have them pasted into a local file. Claude cannot run prod deploys / Vercel env writes; give the owner one `! bash ...` command to run.

## Live
- Website https://hdmc-frontend.vercel.app, backend https://hdmc-backend.vercel.app (owner's Vercel). DB: Neon Postgres; files: Cloudinary. Both URLs in `backend/.env`.
- Deploy: `bash deploy-vercel.sh` (runs `alembic upgrade head` on Neon, regenerates SECRET_KEY → logs everyone out); frontend only: `bash deploy-vercel.sh --skip-backend`.
- Live data was wiped 2026-10-13 for manual testing (only materials, material rates, rate zones, settings and `admin@hdmc.pk` kept). Admin password: `~/Desktop/HDMC-backups/ADMIN-LOGIN.txt`. Backups of old data are in that folder. Don't re-seed demo data (`backend/app/seed/demo_data.py`).

## Dev
- Backend venv: `backend/.venv` (Python 3.12). Tests: `cd backend && .venv/bin/pytest` (conftest disables the login rate limiter, Redis and Cloudinary).
- Frontend checks: `cd frontend && npx tsc --noEmit && npx next build`.
- New schema change = new Alembic migration in `backend/migrations/versions/` (latest: 008).
- Role privacy is enforced server-side: query scoping in `app/core/scoping.py`, field redaction in `app/core/redaction.py`. Contractors must not see transporter money/addas; addas/owners must not see contractor details.
- Avoid `useSearchParams` in pages (Suspense build error) — use `hooks/useQueryParam`.
- Record notable changes in `CHANGELOG.md`.
- Settlement = fare − commission − fuel − royalty − material (`recalculate_trip` in `services/trip_service.py`). Trip checks: `trip_checks()` in `api/v1/trips.py`.
- Form rules live in `backend/app/utils/validation.py` (server) and `frontend/lib/validation.ts` (browser hints) — keep them in step.
- Urdu: every new English label needs a line in `frontend/lib/i18n/ur.ts` (missing ones just stay English). Wrap user data that must never be translated in `data-no-translate`.
- Email (verification codes, reset links) is on only when SMTP_* is set in `backend/.env` (Gmail App Password); deploy-vercel.sh copies it to Vercel.
- Live updates: screens reload when `GET /live` reports a new data version (bumped after every write). New pages that load data by hand should call `useLiveRefresh(quietReload)` — never let a quiet reload wipe a form someone is typing in.
- Google sign-in: web client ID in `backend/.env`; Android app uses native sign-in (plugin in `~/Desktop/HDMC/mobile`, Android OAuth client = package `pk.hdmc.app` + debug-keystore SHA-1).
- Security: throttles/lockouts in `app/core/security.py` (shared kv store — slowapi alone is per-instance on Vercel); password changes must call `revoke_all_sessions(user)`; uploads go through `storage_service.upload` (magic-byte check, private Cloudinary); every Excel export must call `neutralize_formulas(wb)` before saving; website CSP lives in `frontend/next.config.js` — add any new outside script/API host there. Keep `pip-audit -r requirements.txt` and `npm audit --omit=dev` at 0.
- Chatbot: `app/assistant/` — help text in `knowledge.py` (update it when workflows change); new lookups must go through `_api_caller` (user's own token), never direct DB queries. Uses Gemini via its OpenAI-compatible endpoint when `GEMINI_API_KEY` is set (new AI Studio keys start `AQ.`), else `OPENAI_API_KEY`; both copied by deploy-vercel.sh.
