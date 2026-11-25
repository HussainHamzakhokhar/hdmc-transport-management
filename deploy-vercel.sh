#!/usr/bin/env bash
# Deploys HDMC (backend + frontend) to the Vercel account you're logged into.
# Reads the database/Cloudinary settings from backend/.env and never prints secrets.
# Usage:  bash deploy-vercel.sh                 (full deploy)
#         bash deploy-vercel.sh --skip-backend  (backend already deployed)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
VERCEL="npx -y vercel"

# Permanent production address of a project = shortest alias of its latest
# deployment. Retries because Vercel assigns aliases a few seconds after deploy.
prod_alias() {  # prod_alias <dir> <project>
  local url alias
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    url=$(cd "$1" && $VERCEL ls "$2" 2>/dev/null | grep -oE 'https://[a-z0-9-]+\.vercel\.app' | head -1 || true)
    if [ -n "$url" ]; then
      alias=$(cd "$1" && $VERCEL inspect "$url" 2>&1 | sed -n '/Aliases/,/Builds/p' \
        | grep -oE 'https://[a-z0-9-]+\.vercel\.app' | awk '{ print length, $0 }' | sort -n | head -1 | cut -d' ' -f2 || true)
      [ -n "$alias" ] && { echo "$alias"; return; }
    fi
    sleep 3
  done
  echo "  ✗ could not find the production address of $2" >&2; exit 1
}

set_env() {  # set_env <dir> <name> <value>
  (cd "$1" && printf '%s' "$3" | $VERCEL env add "$2" production --force >/dev/null 2>&1) \
    && echo "  ✓ $2" || { echo "  ✗ failed to set $2"; exit 1; }
}

echo "▶ Account: $($VERCEL whoami 2>/dev/null)"

if [ "${1:-}" != "--skip-backend" ]; then
echo "▶ Backend settings"
cd "$ROOT/backend"
eval "$(.venv/bin/python -W ignore -c "
import shlex, secrets
from app.config import settings
print('DBURL=' + shlex.quote(settings.DATABASE_URL))
print('CLOUD=' + shlex.quote(settings.CLOUDINARY_URL))
print('ATE=' + str(settings.ACCESS_TOKEN_EXPIRE_MINUTES))
print('SK=' + shlex.quote(secrets.token_urlsafe(48)))
")"
set_env "$ROOT/backend" DATABASE_URL "$DBURL"
set_env "$ROOT/backend" CLOUDINARY_URL "$CLOUD"
set_env "$ROOT/backend" SECRET_KEY "$SK"
set_env "$ROOT/backend" ALGORITHM HS256
set_env "$ROOT/backend" ACCESS_TOKEN_EXPIRE_MINUTES "$ATE"
set_env "$ROOT/backend" COOKIE_SECURE true
set_env "$ROOT/backend" DEBUG false
GCID=$(.venv/bin/python -W ignore -c "from app.config import settings; print(settings.GOOGLE_CLIENT_ID)")
if [ -n "$GCID" ]; then set_env "$ROOT/backend" GOOGLE_CLIENT_ID "$GCID"; fi
eval "$(.venv/bin/python -W ignore -c "
import shlex
from app.config import settings as s
print('OAK=' + shlex.quote(s.OPENAI_API_KEY)); print('OAM=' + shlex.quote(s.OPENAI_MODEL))
print('GAK=' + shlex.quote(s.GEMINI_API_KEY)); print('GAM=' + shlex.quote(s.GEMINI_MODEL))
")"
if [ -n "$GAK" ]; then set_env "$ROOT/backend" GEMINI_API_KEY "$GAK"; set_env "$ROOT/backend" GEMINI_MODEL "$GAM"; fi
if [ -n "$OAK" ]; then set_env "$ROOT/backend" OPENAI_API_KEY "$OAK"; set_env "$ROOT/backend" OPENAI_MODEL "$OAM"; fi
if [ -z "$GAK$OAK" ]; then echo "  · chatbot not set up yet (no GEMINI_API_KEY / OPENAI_API_KEY)"; fi
unset OAK OAM GAK GAM
eval "$(.venv/bin/python -W ignore -c "
import shlex
from app.config import settings as s
for k in ('SMTP_HOST', 'SMTP_PORT', 'SMTP_USER', 'SMTP_PASSWORD', 'SMTP_FROM'):
    print(k + '_V=' + shlex.quote(str(getattr(s, k) or '')))
")"
if [ -n "$SMTP_HOST_V" ] && [ -n "$SMTP_PASSWORD_V" ]; then
  set_env "$ROOT/backend" SMTP_HOST "$SMTP_HOST_V"
  set_env "$ROOT/backend" SMTP_PORT "$SMTP_PORT_V"
  set_env "$ROOT/backend" SMTP_USER "$SMTP_USER_V"
  set_env "$ROOT/backend" SMTP_PASSWORD "$SMTP_PASSWORD_V"
  [ -n "$SMTP_FROM_V" ] && set_env "$ROOT/backend" SMTP_FROM "$SMTP_FROM_V"
else
  echo "  · email not set up yet (sign-ups won't need an email code)"
fi
unset DBURL CLOUD SK GCID SMTP_HOST_V SMTP_PORT_V SMTP_USER_V SMTP_PASSWORD_V SMTP_FROM_V

echo "▶ Updating the database structure (migrations)…"
(cd "$ROOT/backend" && .venv/bin/alembic upgrade head 2>&1 | grep -E "Running upgrade|ERROR|Error" || true)
(cd "$ROOT/backend" && .venv/bin/alembic current 2>/dev/null | grep -q "(head)") \
  && echo "  ✓ database is up to date" || { echo "  ✗ database migration failed — nothing was deployed"; exit 1; }
fi

if [ "${1:-}" = "--skip-backend" ]; then
  echo "▶ Backend already deployed — skipping"
else
  echo "▶ Deploying backend (1–3 min)…"
  (cd "$ROOT/backend" && $VERCEL deploy --prod --yes >/dev/null 2>&1) || { echo "  ✗ backend deploy failed"; exit 1; }
fi
BACKEND=$(prod_alias "$ROOT/backend" hdmc-backend)
echo "  ✓ Backend: $BACKEND"

echo "▶ Frontend settings + deploy (2–4 min)…"
set_env "$ROOT/frontend" NEXT_PUBLIC_API_URL "$BACKEND"
(cd "$ROOT/frontend" && $VERCEL deploy --prod --yes >/dev/null 2>&1) || { echo "  ✗ frontend deploy failed — run: cd frontend && npx vercel deploy --prod"; exit 1; }
FRONTEND=$(prod_alias "$ROOT/frontend" hdmc-frontend)
echo "  ✓ Frontend: $FRONTEND"

echo "▶ Allowing the frontend to talk to the backend, redeploying backend…"
set_env "$ROOT/backend" BACKEND_CORS_ORIGINS "[\"$FRONTEND\"]"
(cd "$ROOT/backend" && $VERCEL deploy --prod --yes >/dev/null 2>&1) || { echo "  ✗ backend redeploy failed"; exit 1; }

echo "▶ Checking login endpoint…"
CODE=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BACKEND/api/v1/auth/login" \
  -H "Origin: $FRONTEND" -H 'Content-Type: application/x-www-form-urlencoded' \
  --data 'username=check%40example.com&password=x')
echo "  login with a fake account → HTTP $CODE (401 = backend is up and answering)"

echo
echo "DONE"
echo "BACKEND=$BACKEND"
echo "FRONTEND=$FRONTEND"
