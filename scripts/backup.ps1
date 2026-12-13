param(
    [Parameter(Mandatory = $true)][string]$Database,
    [Parameter(Mandatory = $true)][string]$User,
    [string]$HostName = "localhost",
    [int]$Port = 5432,
    [string]$BackupDirectory = (Join-Path $env:LOCALAPPDATA "StudyPlannerBackups"),
    [string]$PostgresBin = "C:\Program Files\PostgreSQL\16\bin"
)

$ErrorActionPreference = "Stop"
$repository = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path.TrimEnd("\") + "\"
$resolvedBackup = [System.IO.Path]::GetFullPath($BackupDirectory)
if ($resolvedBackup.StartsWith($repository, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "A backup directory must be outside the repository."
}
if (-not $env:PGPASSWORD) {
    throw "Set PGPASSWORD in the current process environment; do not put it on the command line."
}
New-Item -ItemType Directory -Force -Path $resolvedBackup | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$output = Join-Path $resolvedBackup ("study-planner-{0}-{1}.dump" -f $Database, $stamp)
$pgDump = Join-Path $PostgresBin "pg_dump.exe"
if (-not (Test-Path $pgDump)) {
    throw "pg_dump.exe was not found in PostgresBin."
}
& $pgDump --format=custom --no-owner --host=$HostName --port=$Port --username=$User --dbname=$Database --file=$output
if ($LASTEXITCODE -ne 0) {
    Remove-Item -LiteralPath $output -ErrorAction SilentlyContinue
    throw "pg_dump failed with exit code $LASTEXITCODE."
}
Get-ChildItem -LiteralPath $resolvedBackup -Filter "study-planner-$Database-*.dump" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -Skip 3 |
    Remove-Item -Force
Write-Output "Backup created: $output"
