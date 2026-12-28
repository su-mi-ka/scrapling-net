#!/bin/sh
set -e
cd "$(dirname "$0")"
uv sync --frozen

# ブラウザ本体。管理者の権限は要らない。
# The browser itself. No root needed.
uv run --frozen playwright install chromium

# ブラウザが使う OS の部品。sudo が要り、Debian / Ubuntu 以外では入らないことがある。
# System libraries for the browser. Needs sudo, and may not support every distribution.
if ! uv run --frozen scrapling install; then
  echo
  echo "注意: OS の部品は入りませんでした。普通のページは取れます。ブラウザが起きない時は、管理者で次を打ってください:"
  echo "Note: system libraries were not installed. Plain pages still work. If the browser does not start, run as an administrator:"
  echo "  sudo $(pwd)/.venv/bin/python -m playwright install-deps chromium"
  echo
fi

# act（ページの操作）だけが使う。無くてもページは取れる。
# Only `act` (page actions) needs this. Fetching works without it.
if ! command -v npm >/dev/null 2>&1; then
  echo "注意: npm が無いので agent-browser は入れていません（act は使えません）。"
  echo "Note: npm not found, so agent-browser was skipped (act is unavailable)."
elif ! npm install -g agent-browser@0.41.0; then
  echo "全体へ入れる権限が無いので ~/.local へ入れます。"
  echo "No permission for a global install; installing into ~/.local instead."
  npm install -g --prefix "$HOME/.local" agent-browser@0.41.0
  case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "~/.local/bin を PATH に足してください。 / Add ~/.local/bin to your PATH." ;;
  esac
fi

echo "済みました。 / Done."
