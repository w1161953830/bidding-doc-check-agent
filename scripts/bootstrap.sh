#!/bin/sh
# Node 运行时由开发者单独放置，避免改动系统默认版本。
set -eu
cd "$(dirname "$0")/.."
. ./scripts/env.sh
test "$(node -p 'process.versions.node')" = "$(cat .node-version)" || {
    echo "Node 版本与 .node-version 不匹配" >&2
    exit 1
}
npm install --prefix .tools/pnpm --no-audit --no-fund --ignore-scripts pnpm@10.32.1
uv sync --directory backend --locked
pnpm --dir frontend install --frozen-lockfile --store-dir "$PWD/.tools/store"
