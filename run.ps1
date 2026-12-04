# Windows helper (PowerShell). Usage:  .\run.ps1 check | run | up | down | traffic | drift | sample | validate [file]
param([Parameter(Position=0)][string]$Task = "check", [Parameter(Position=1)][string]$Path = "")
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = "src"
function Run($cmd) { Write-Host ">> $cmd" -ForegroundColor Cyan; Invoke-Expression $cmd; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
switch ($Task) {
  "install" { Run "pip install -r requirements-dev.txt" }
  "check"   { Run "ruff check ."; Run "pytest"; Run "python -m ibl_forecast.train" }
  "run"     { Run "python -m ibl_forecast.train"; Run "uvicorn ibl_forecast.api:app --port 8000" }
  "up"      { Run "docker compose up --build -d" }
  "down"    { Run "docker compose down" }
  "traffic" { Run "python scripts/simulate_traffic.py --n 300" }
  "drift"   { Run "python scripts/simulate_traffic.py --n 300 --drift" }
  "sample"  { Run "python -m ibl_forecast.dataset sample data/sample_sales.csv" }
  "validate" { if (-not $Path) { $Path = "data/sales.csv" }; Run "python -m ibl_forecast.dataset validate $Path" }
  default   { Write-Host "Unknown task: $Task" }
}
