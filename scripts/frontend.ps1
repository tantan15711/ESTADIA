param([int]$Port = 5173)
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '../frontend')
try { pnpm dev --port $Port } finally { Pop-Location }
