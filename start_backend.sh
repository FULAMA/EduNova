#!/usr/bin/env bash
set -eo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$PROJECT_ROOT"

BACKEND_HOST="$EDUNOVA_BIND_HOST"
BACKEND_PORT="$EDUNOVA_PORT"
DATABASE_PATH="$EDUNOVA_DATABASE_PATH"
[[ -n "$BACKEND_HOST" ]] || BACKEND_HOST="127.0.0.1"
[[ -n "$BACKEND_PORT" ]] || BACKEND_PORT="8017"
[[ -n "$DATABASE_PATH" ]] || DATABASE_PATH="$PROJECT_ROOT/.local-data/edunova-dev.sqlite3"

case "$BACKEND_HOST" in
  127.0.0.1|localhost|::1) ;;
  *)
    if [[ "$EDUNOVA_ALLOW_NETWORK_BINDING" != "true" ]]; then
      echo "Network binding is disabled by default. Set EDUNOVA_ALLOW_NETWORK_BINDING=true only after network hardening." >&2
      exit 1
    fi
    if [[ "$EDUNOVA_DEV_SEED" == "true" ]]; then
      echo "Development seed is forbidden on a network interface." >&2
      exit 1
    fi
    ;;
esac

mkdir -p "$(dirname -- "$DATABASE_PATH")"
export EDUNOVA_ENVIRONMENT=development
export EDUNOVA_DATABASE_PATH="$DATABASE_PATH"
[[ -n "$EDUNOVA_ACCESS_TOKEN_EXPIRE_MINUTES" ]] || export EDUNOVA_ACCESS_TOKEN_EXPIRE_MINUTES=15
[[ -n "$EDUNOVA_REFRESH_TOKEN_EXPIRE_DAYS" ]] || export EDUNOVA_REFRESH_TOKEN_EXPIRE_DAYS=7
if [[ -z "$EDUNOVA_JWT_SECRET" || $(printf '%s' "$EDUNOVA_JWT_SECRET" | wc -c) -lt 32 ]]; then
  EDUNOVA_JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
  export EDUNOVA_JWT_SECRET
  echo "Generated ephemeral local JWT secret; sessions will be invalidated on restart."
fi

if [[ "$EDUNOVA_DEV_SEED" == "true" ]]; then
  if [[ "$BACKEND_HOST" != "127.0.0.1" && "$BACKEND_HOST" != "localhost" && "$BACKEND_HOST" != "::1" ]]; then
    echo "Development seed is allowed only on loopback." >&2
    exit 1
  fi
  if [[ -z "$EDUNOVA_DEV_SEED_EMAIL" || $(printf '%s' "$EDUNOVA_DEV_SEED_PASSWORD" | wc -c) -lt 16 ]]; then
    echo "Seed requires explicit EDUNOVA_DEV_SEED_EMAIL and a password of at least 16 characters." >&2
    exit 1
  fi
else
  export EDUNOVA_DEV_SEED=false
  unset EDUNOVA_DEV_SEED_EMAIL EDUNOVA_DEV_SEED_PASSWORD
fi

if [[ -x "$PROJECT_ROOT/.venv/bin/python" ]]; then
  exec "$PROJECT_ROOT/.venv/bin/python" -m uvicorn src.presentation.api.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT" --reload
fi
exec python -m uvicorn src.presentation.api.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT" --reload
