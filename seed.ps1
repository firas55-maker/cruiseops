Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) { Write-Host "Run setup.ps1 first."; exit 1 }
.venv\Scripts\python scripts\seed_graph.py @args
