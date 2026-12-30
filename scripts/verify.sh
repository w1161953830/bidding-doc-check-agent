#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
. ./scripts/env.sh
export LLM_API_KEY=""
sh scripts/doctor.sh
.venv/bin/python run_tests.py
(
    cd backend
    .venv/bin/ruff check .
    .venv/bin/ruff format --check .
    .venv/bin/python -m pytest -q --cov=app --cov-report=term-missing
)
pnpm --dir frontend check
pnpm --dir frontend coverage
pnpm --dir frontend build
CHROME_CHANNEL="${CHROME_CHANNEL-chrome}" pnpm --dir frontend e2e
