<#
.SYNOPSIS
Inicia Vite con pnpm y dependencias ya instaladas.
.DESCRIPTION
Requiere pnpm en PATH y Django activo. Restaura la carpeta original al terminar.
.PARAMETER Port
Puerto de desarrollo; por defecto 5173. Si cambia, autorizar su origen en
DJANGO_CSRF_TRUSTED_ORIGINS y ajustar E2E_BASE_URL para las pruebas.
.EXAMPLE
.\scripts\frontend.ps1 -Port 5173
#>
param([int]$Port = 5173)
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '../frontend')
try { pnpm dev --port $Port } finally { Pop-Location }
