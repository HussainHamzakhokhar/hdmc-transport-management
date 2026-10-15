#!/usr/bin/env bash
# Points the live backend at the database/Cloudinary in ../../../new-accounts.env
# and redeploys it. Never prints the secrets.
# Usage:  bash switch-accounts.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
ENVFILE="$ROOT/../../../new-accounts.env"
VERCEL="npx -y vercel"
B=https://hdmc-backend.vercel.app

get() {  # get <KEY> — value from new-accounts.env, tolerating a pasted "DATABASE_URL=" / "CLOUDINARY_URL=" prefix
  "$ROOT/backend/.venv/bin/python" -I -c '
import sys
for line in open(sys.argv[1], encoding="utf-8"):
    line = line.strip()
    if line.startswith(sys.argv[2] + "="):
        v = line.split("=", 1)[1].strip()
        for p in ("DATABASE_URL=", "CLOUDINARY_URL="):
            if v.startswith(p): v = v[len(p):]
        print(v)' "$ENVFILE" "$1"
}

set_env() {  # set_env <name> <value>
  (cd "$ROOT/backend" && printf '%s' "$2" | $VERCEL env add "$1" production --force >/dev/null 2>&1) \
    && echo "  ✓ $1" || { echo "  ✗ failed to set $1"; exit 1; }
}

DB=$(get NEW_DATABASE_URL)
CL=$(get NEW_CLOUDINARY_URL)
case "$DB" in postgresql://*|postgres://*) ;; *) echo "✗ NEW_DATABASE_URL doesn't start with postgresql://"; exit 1;; esac

echo "▶ Account: $($VERCEL whoami 2>/dev/null)"
echo "▶ Updating backend settings"
set_env DATABASE_URL "$DB"
if [[ "$CL" == cloudinary://* && "$CL" != *'*'* ]]; then
  set_env CLOUDINARY_URL "$CL"
else
  echo "  – CLOUDINARY_URL skipped (missing or secret still hidden as ****) — keeping the current one"
fi
unset DB CL

echo "▶ Redeploying backend (1–3 min)…"
(cd "$ROOT/backend" && $VERCEL deploy --prod --yes >/dev/null 2>&1) || { echo "  ✗ deploy failed"; exit 1; }

echo "▶ Checking…"
sleep 5
CODE=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$B/api/v1/auth/login" \
  -H 'Content-Type: application/x-www-form-urlencoded' --data 'username=check%40example.com&password=x')
echo "  backend answers → HTTP $CODE (401 = OK)"
echo
echo "DONE"
