$ErrorActionPreference = 'Stop'

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
Set-Location $projectRoot

if (-not (Test-Path -LiteralPath '.env')) {
    throw 'Missing .env. Copy .env.example to .env and configure MySQL first.'
}

$preferredPython = 'D:\app\python\python.exe'
if (Test-Path -LiteralPath $preferredPython) {
    $python = $preferredPython
} else {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCommand) {
        throw 'Python not found. Install Python or check D:\app\python\python.exe.'
    }
    $python = $pythonCommand.Source
}

Write-Host 'Checking local administrator account...' -ForegroundColor Cyan
& $python -m backend.scripts.create_admin
if ($LASTEXITCODE -ne 0) {
    throw 'Administrator check failed. Verify that MySQL97 is running and .env is correct.'
}

Write-Host 'Starting PlantMate API: http://127.0.0.1:8100' -ForegroundColor Green
Write-Host 'API documentation: http://127.0.0.1:8100/docs' -ForegroundColor Green
& $python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8100
