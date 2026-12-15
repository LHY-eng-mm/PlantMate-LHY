$ErrorActionPreference = 'Stop'

$serviceName = 'MySQL97'
$dataPath = 'C:\ProgramData\MySQL\MySQL Server 9.7\Data'
$configPath = 'C:\ProgramData\MySQL\MySQL Server 9.7\my.ini'
$fixedPath = 'D:\BigCompetition\PlantMate\mysql-my-fixed.ini'
$mysqldPath = 'C:\Program Files\MySQL\MySQL Server 9.7\bin\mysqld.exe'
$mysqlPath = 'C:\Program Files\MySQL\MySQL Server 9.7\bin\mysql.exe'

Write-Host 'PlantMate MySQL 9.7 repair and initialization' -ForegroundColor Cyan

$configurator = Get-Process -Name 'mysql_configurator' -ErrorAction SilentlyContinue
if ($configurator) {
    throw 'Close MySQL Configurator and run this script again.'
}

$requiredPaths = @($dataPath, $configPath, $fixedPath, $mysqldPath, $mysqlPath)
foreach ($requiredPath in $requiredPaths) {
    if (-not (Test-Path -LiteralPath $requiredPath)) {
        throw "Required path not found: $requiredPath"
    }
}

Stop-Service -Name $serviceName -ErrorAction SilentlyContinue

$entries = @(Get-ChildItem -LiteralPath $dataPath -Force)
if ($entries.Count -ne 0) {
    throw "Safety stop: Data directory is not empty. Item count: $($entries.Count)"
}

$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupPath = "$configPath.before-manual-init-$timestamp.bak"
Copy-Item -LiteralPath $configPath -Destination $backupPath -Force
Copy-Item -LiteralPath $fixedPath -Destination $configPath -Force

Write-Host "Config backup: $backupPath" -ForegroundColor Green
Write-Host 'Current log file settings:'
Select-String -LiteralPath $configPath -Pattern '^(general_log_file|slow_query_log_file|log-error|log-bin)='

& $mysqldPath --defaults-file=$configPath --initialize-insecure --console
if ($LASTEXITCODE -ne 0) {
    throw "MySQL initialization failed. Exit code: $LASTEXITCODE"
}

Start-Service -Name $serviceName
Start-Sleep -Seconds 3
$service = Get-Service -Name $serviceName
if ($service.Status -ne 'Running') {
    throw "Initialization finished but service did not start. Status: $($service.Status)"
}

Write-Host 'MySQL service is running. Testing root connection...' -ForegroundColor Green
& $mysqlPath -h 127.0.0.1 -P 3306 -u root --skip-password -e 'SELECT VERSION() AS version, @@port AS port;'
if ($LASTEXITCODE -ne 0) {
    throw 'Service is running, but root connection test failed.'
}

Write-Host ''
Write-Host 'SUCCESS. MySQL is initialized and running.' -ForegroundColor Green
Write-Host 'Set a root password before importing PlantMate data.' -ForegroundColor Yellow
