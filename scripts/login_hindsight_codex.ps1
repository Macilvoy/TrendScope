$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$codexHome = Join-Path $projectRoot '.hindsight-data\codex'
$codex = Get-Command codex -ErrorAction SilentlyContinue

if (-not $codex) {
    throw 'Codex CLI was not found on PATH. Install/use the Codex CLI, then run this script again.'
}

New-Item -ItemType Directory -Force -Path $codexHome | Out-Null
$env:CODEX_HOME = $codexHome
Write-Host 'Signing Hindsight in with a separate Codex credential directory.'
Write-Host 'This does not read or reuse the regular Codex profile.'
& $codex.Source auth login
if ($LASTEXITCODE -ne 0) {
    throw "Codex login failed with exit code $LASTEXITCODE."
}
Write-Host 'Login command completed. The credential file is private and ignored under .hindsight-data\codex\.'
