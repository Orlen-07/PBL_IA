#!/usr/bin/env bash
# One-process demo: builds the SPA and serves it together with the API on http://127.0.0.1:8100
set -euo pipefail
cd "$(dirname "$0")"
(cd frontend && pnpm install --frozen-lockfile && pnpm build)
cd backend
# Secrets: generated once into backend/.env (git-ignored), never printed
touch .env && chmod 600 .env
for k in JWT_SECRET DEMO_ADMIN_PASSWORD DEMO_OPERATOR_PASSWORD DEMO_QUICK_PASSWORD; do
  grep -q "^$k=." .env || echo "$k=$(openssl rand -hex 32)" >> .env
done
set -a; . <(tr -d '\r' < .env); set +a
uv sync && exec uv run uvicorn app.main:app --host 127.0.0.1 --port "${PORT:-8100}"
