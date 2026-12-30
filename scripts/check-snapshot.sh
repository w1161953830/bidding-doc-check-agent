#!/bin/sh
# 在独立 Git 快照中运行，仅借用本项目运行时和离线缓存。
set -eu
root=$1
export PATH="$root/.tools/node/bin:$root/.tools/pnpm/node_modules/.bin:$HOME/.local/bin:$PATH"
export UV_CACHE_DIR="$root/.tools/uv-cache"
export LLM_API_KEY=""
export CI=true
test "$(node -p 'process.versions.node')" = "$(cat .node-version)" || {
    echo "Node 版本不匹配，请按开发指南初始化环境。" >&2
    exit 1
}
uv sync --directory backend --locked --offline --python "$root/backend/.venv/bin/python"
(
    cd backend
    .venv/bin/ruff check .
    .venv/bin/ruff format --check .
    .venv/bin/python -m pytest -q
    cp openapi.json ../expected-openapi.json
    .venv/bin/python export_schema.py
    cmp openapi.json ../expected-openapi.json
)
(
    cd frontend
    pnpm install --offline --frozen-lockfile --store-dir "$root/.tools/store"
    cp src/api/schema.d.ts ../expected-schema.d.ts
    pnpm api
    cmp src/api/schema.d.ts ../expected-schema.d.ts
    pnpm check
    pnpm test
    pnpm build
)
