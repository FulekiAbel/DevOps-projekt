param(
    [Parameter(Mandatory = $true)][string]$BackupFile,
    [Parameter(Mandatory = $true)][string]$Database,
    [Parameter(Mandatory = $true)][string]$User,
    [string]$HostName = "localhost",
    [int]$Port = 5432,
    [string]$PostgresBin = "C:\Program Files\PostgreSQL\16\bin",
    [switch]$ConfirmRestore
)

$ErrorActionPreference = "Stop"
if (-not $ConfirmRestore) {
    throw "Restore is destructive. Re-run with -ConfirmRestore after verifying the target database is empty."
}
if (-not $env:PGPASSWORD) {
    throw "Set PGPASSWORD in the current process environment; do not put it on the command line."
}
$resolvedBackup = (Resolve-Path -LiteralPath $BackupFile).Path
$pgRestore = Join-Path $PostgresBin "pg_restore.exe"
if (-not (Test-Path $pgRestore)) {
    throw "pg_restore.exe was not found in PostgresBin."
}
& $pgRestore --exit-on-error --no-owner --host=$HostName --port=$Port --username=$User --dbname=$Database $resolvedBackup
if ($LASTEXITCODE -ne 0) {
    throw "pg_restore failed with exit code $LASTEXITCODE."
}
Write-Output "Restore completed: $Database"
