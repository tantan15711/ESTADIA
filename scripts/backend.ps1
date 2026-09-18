param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$backend = Join-Path $PSScriptRoot '../backend'
$python = Join-Path $backend '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Instala primero el entorno backend siguiendo README.md.' }
Push-Location $backend
try { & $python manage.py runserver "127.0.0.1:$Port" } finally { Pop-Location }
