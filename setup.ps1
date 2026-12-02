$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
uv sync --frozen
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
uv run --frozen scrapling install
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
npm install -g agent-browser@0.41.0
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
