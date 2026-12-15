$ErrorActionPreference = 'Stop'

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$runtimeDir = Join-Path $projectRoot '.runtime'
$backendPort = 8100
$adminPort = 5174
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
$npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $npmCommand) { $npmCommand = Get-Command npm -ErrorAction SilentlyContinue }

New-Item -ItemType Directory -Path $runtimeDir -Force | Out-Null
Set-Location $projectRoot

if (-not (Test-Path -LiteralPath '.env')) { throw 'Missing .env.' }
if (-not $pythonCommand) { throw 'Python not found. Install Python 3.12 and add it to PATH.' }
if (-not $npmCommand) { throw 'npm not found. Install Node.js 20 LTS and add it to PATH.' }
$python = $pythonCommand.Source
$npm = $npmCommand.Source
$adminDir = Join-Path $projectRoot 'admin-web'
if (-not (Test-Path -LiteralPath (Join-Path $adminDir 'node_modules'))) {
    Write-Host 'Installing admin dependencies...' -ForegroundColor Cyan
    Push-Location $adminDir
    & $npm install
    Pop-Location
    if ($LASTEXITCODE -ne 0) { throw 'Admin dependency installation failed.' }
}

foreach ($port in @($backendPort, $adminPort)) {
    $listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($listener) { throw "PlantMate port $port is already occupied by PID $($listener[0].OwningProcess)." }
}

Write-Host '[1/3] Checking administrator...' -ForegroundColor Cyan
& $python -m backend.scripts.create_admin
if ($LASTEXITCODE -ne 0) { throw 'Administrator check failed.' }

Write-Host '[2/3] Starting FastAPI on 8100...' -ForegroundColor Cyan
$backend = Start-Process -FilePath $python -ArgumentList '-m','uvicorn','backend.app.main:app','--host','127.0.0.1','--port','8100' -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runtimeDir 'backend.log') -RedirectStandardError (Join-Path $runtimeDir 'backend-error.log') -PassThru
$backend.Id | Set-Content -LiteralPath (Join-Path $runtimeDir 'backend.pid') -Encoding ASCII

Write-Host '[3/3] Starting Vue admin on 5174...' -ForegroundColor Cyan
$admin = Start-Process -FilePath $npm -ArgumentList 'run','dev','--','--host','127.0.0.1','--port','5174','--strictPort' -WorkingDirectory $adminDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runtimeDir 'admin-web.log') -RedirectStandardError (Join-Path $runtimeDir 'admin-web-error.log') -PassThru
$admin.Id | Set-Content -LiteralPath (Join-Path $runtimeDir 'admin-web.pid') -Encoding ASCII

$deadline = (Get-Date).AddSeconds(20)
do {
    Start-Sleep -Milliseconds 500
    try { $health = Invoke-RestMethod 'http://127.0.0.1:8100/api/v1/health' -TimeoutSec 2 } catch { $health = $null }
    try { $page = Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:5174' -TimeoutSec 2 } catch { $page = $null }
} until (($health -and $page.StatusCode -eq 200) -or (Get-Date) -gt $deadline)

if (-not $health) { throw 'Backend did not become healthy. See .runtime/backend-error.log.' }
if (-not $page -or $page.StatusCode -ne 200) { throw 'Admin website did not start. See .runtime/admin-web-error.log.' }

Write-Host ''
Write-Host 'PlantMate started successfully.' -ForegroundColor Green
Write-Host 'Admin website: http://127.0.0.1:5174' -ForegroundColor Green
Write-Host 'API docs:      http://127.0.0.1:8100/docs' -ForegroundColor Green
Write-Host 'Health check:  http://127.0.0.1:8100/api/v1/health' -ForegroundColor Green
Write-Host 'Admin login:   admin / PlantMate123!' -ForegroundColor Yellow
