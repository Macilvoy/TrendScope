$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$hindsightExe = Join-Path $projectRoot '.hindsight-venv\Scripts\hindsight-local-mcp.exe'
$dataRoot = Join-Path $projectRoot '.hindsight-data'
$localHome = Join-Path $dataRoot 'home'
$codexHome = Join-Path $dataRoot 'codex'

if (-not (Test-Path -LiteralPath $hindsightExe)) {
    throw "Hindsight is not installed in the isolated environment: $hindsightExe"
}
if (-not (Test-Path -LiteralPath (Join-Path $codexHome 'auth.json'))) {
    throw "Hindsight needs its own Codex login. Run scripts/login_hindsight_codex.ps1 first."
}

New-Item -ItemType Directory -Force -Path $localHome, $codexHome, (Join-Path $dataRoot 'cache\huggingface'), (Join-Path $dataRoot 'appdata\roaming'), (Join-Path $dataRoot 'appdata\local') | Out-Null

# Keep Hindsight's home, embedded database, model cache, and isolated Codex auth in this project.
$env:USERPROFILE = $localHome
$env:HOME = $localHome
$env:APPDATA = Join-Path $dataRoot 'appdata\roaming'
$env:LOCALAPPDATA = Join-Path $dataRoot 'appdata\local'
$env:HF_HOME = Join-Path $dataRoot 'cache\huggingface'
$env:HUGGINGFACE_HUB_CACHE = Join-Path $dataRoot 'cache\huggingface\hub'
$env:CODEX_HOME = $codexHome
$env:HINDSIGHT_API_LLM_CODEX_HOME = $codexHome
$env:HINDSIGHT_API_LLM_PROVIDER = 'openai-codex'
$env:HINDSIGHT_API_HOST = '127.0.0.1'
$env:HINDSIGHT_API_PORT = '8888'

Write-Host 'Starting local Hindsight with the separate Codex login.'
Write-Host 'API/MCP: http://127.0.0.1:8888/mcp/trendscope-project/'
Write-Host 'Hindsight data, local embedding cache, and Codex auth stay under .hindsight-data\.'
Write-Host 'Stop with Ctrl+C.'
& $hindsightExe --host 127.0.0.1 --port 8888
