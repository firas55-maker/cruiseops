# Creates .venv (Python 3.11, else 3.12) and installs pinned dependencies.
Set-Location $PSScriptRoot
$version = $null
foreach ($v in @("3.11", "3.12")) {
    & py "-$v" -c "import sys" 2>$null
    if ($LASTEXITCODE -eq 0) { $version = $v; break }
}
if (-not $version) {
    Write-Host "Python 3.11 or 3.12 is required (check with: py -0). Install it from python.org."
    exit 1
}
if (Test-Path .venv) {
    & .venv\Scripts\python -c "import sys; sys.exit(0 if sys.version_info[:2] in ((3,11),(3,12)) else 1)"
    if ($LASTEXITCODE -ne 0) { Write-Host "Delete the .venv folder (wrong Python) and run again."; exit 1 }
} else {
    & py "-$version" -m venv .venv
}
& .venv\Scripts\python -m pip install --upgrade pip
& .venv\Scripts\python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host "Installation failed."; exit 1 }
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Write-Host "Done. Fill .env, then run inspect.ps1, seed.ps1, run.ps1."
