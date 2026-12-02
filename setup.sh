#!/bin/sh
set -e
cd "$(dirname "$0")"
uv sync --frozen
uv run --frozen scrapling install
npm install -g agent-browser@0.41.0
