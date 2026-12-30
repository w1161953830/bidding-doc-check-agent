#!/bin/sh
# 仅报告环境，不加载项目配置，便于核实终端实际使用的解释器。
set -eu
for tool in node npm pnpm python uv; do
    printf '%s  ' "$(command -v "$tool")"
    "$tool" --version
done
test "$(command -v node)" = "$PWD/.tools/node/bin/node"
test "$(command -v npm)" = "$PWD/.tools/node/bin/npm"
test "$(command -v pnpm)" = "$PWD/.tools/pnpm/node_modules/.bin/pnpm"
test "$(node -p 'process.versions.node')" = "$(cat .node-version)"
test "$(pnpm --version)" = "10.32.1"
python -c 'import sys,pathlib; assert pathlib.Path(sys.prefix) == pathlib.Path.cwd() / "backend/.venv"'
echo "Project environment OK"
