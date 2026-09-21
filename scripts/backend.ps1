<#
.SYNOPSIS
Inicia Django con el entorno virtual existente, solo en la interfaz local.
.DESCRIPTION
No instala paquetes ni aplica migraciones. Resuelve backend desde la ubicacion
del script y restaura la carpeta original al terminar.
.PARAMETER Port
Puerto HTTP de desarrollo; por defecto 8000. Ajustar VITE_BACKEND_TARGET si cambia.
.EXAMPLE
.\scripts\backend.ps1 -Port 8000
#>
param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$backend = Join-Path $PSScriptRoot '../backend'
$python = Join-Path $backend '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Instala primero el entorno backend siguiendo README.md.' }
Push-Location $backend
try { & $python manage.py runserver "127.0.0.1:$Port" } finally { Pop-Location }
