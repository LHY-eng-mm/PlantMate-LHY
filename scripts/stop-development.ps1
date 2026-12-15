$ErrorActionPreference = 'Continue'
$projectRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$runtimeDir = Join-Path $projectRoot '.runtime'
foreach ($name in @('backend','admin-web')) {
    $pidFile = Join-Path $runtimeDir "$name.pid"
    if (Test-Path -LiteralPath $pidFile) {
        $processId = [int](Get-Content -LiteralPath $pidFile -Raw)
        Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
        Write-Host "Stopped $name (PID $processId)."
    }
}
