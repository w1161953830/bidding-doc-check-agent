# 在仓库根目录执行 source scripts/env.sh，仅影响当前 shell。
if [ ! -x "$PWD/.tools/node/bin/node" ] || [ ! -f "$PWD/.node-version" ]; then
    echo "请从仓库根目录运行，先安装 .node-version 指定的 Node 到 .tools/node。" >&2
    return 1
fi
export PATH="$PWD/.tools/node/bin:$PWD/.tools/pnpm/node_modules/.bin:$PWD/backend/.venv/bin:$HOME/.local/bin:$PATH"
export UV_CACHE_DIR="$PWD/.tools/uv-cache"
export npm_config_cache="$PWD/.tools/npm-cache"
