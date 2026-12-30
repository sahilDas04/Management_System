<#
  Runs a private PostgreSQL instance for local development.
  It uses the PostgreSQL programs already installed on this computer but keeps
  its own data folder and port, so any other server you run is left alone.

    .\backend\scripts\dev-db.ps1          start (creates everything the first time)
    .\backend\scripts\dev-db.ps1 stop     stop
#>
param([ValidateSet("start", "stop", "status")][string]$Action = "start", [int]$Port = 5433)

$ErrorActionPreference = "Stop"
$root = Join-Path $env:LOCALAPPDATA "student-management"
$data = Join-Path $root "pgdata"
$log = Join-Path $root "postgres.log"
$envFile = Join-Path (Split-Path $PSScriptRoot) ".env"

$bin = Get-ChildItem "$env:ProgramFiles\PostgreSQL\*\bin\pg_ctl.exe" -ErrorAction SilentlyContinue |
    Sort-Object { [int]$_.Directory.Parent.Name } -Descending | Select-Object -First 1
if (-not $bin) { throw "PostgreSQL is not installed. Get it from https://www.postgresql.org/download/windows/" }
$bin = $bin.DirectoryName

if ($Action -eq "stop") { & "$bin\pg_ctl.exe" -D $data stop -m fast; exit $LASTEXITCODE }
if ($Action -eq "status") { & "$bin\pg_ctl.exe" -D $data status; exit $LASTEXITCODE }

function New-Secret([int]$Bytes) {
    $buffer = New-Object byte[] $Bytes
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buffer)
    -join ($buffer | ForEach-Object { $_.ToString("x2") })
}

$firstRun = -not (Test-Path (Join-Path $data "PG_VERSION"))
if ($firstRun) {
    if (Test-Path $envFile) { throw "$envFile exists but the database does not. Move it aside and run this again." }
    New-Item -ItemType Directory -Force $root | Out-Null
    $password = New-Secret 20
    $pwFile = Join-Path $root "initdb.pw"
    [IO.File]::WriteAllText($pwFile, $password)
    try {
        & "$bin\initdb.exe" -D $data -U sms --pwfile=$pwFile -A scram-sha-256 -E UTF8 --locale=C | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "initdb failed" }
    } finally { Remove-Item $pwFile -Force }
}

& "$bin\pg_ctl.exe" -D $data status | Out-Null
if ($LASTEXITCODE -ne 0) {
    # -Wait would also wait for the server itself, so wait for pg_ctl alone.
    $starter = Start-Process "$bin\pg_ctl.exe" -ArgumentList "-D", "`"$data`"", "-l", "`"$log`"", "-o", "`"-p $Port -c listen_addresses=127.0.0.1`"", "-w", "start" -WindowStyle Hidden -PassThru
    if (-not $starter.WaitForExit(60000)) { throw "PostgreSQL took too long to start. See $log" }
    & "$bin\pg_ctl.exe" -D $data status | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL did not start. See $log" }
}

if ($firstRun) {
    $env:PGPASSWORD = $password
    & "$bin\createdb.exe" -h 127.0.0.1 -p $Port -U sms sms
    & "$bin\createdb.exe" -h 127.0.0.1 -p $Port -U sms sms_test
    Remove-Item Env:PGPASSWORD
    $lines = @(
        "ENVIRONMENT=development",
        "DATABASE_URL=postgresql://sms:$password@127.0.0.1:$Port/sms",
        "TEST_DATABASE_URL=postgresql://sms:$password@127.0.0.1:$Port/sms_test"
    )
    [IO.File]::WriteAllLines($envFile, $lines)
    Write-Host "Created the database and wrote $envFile"
}
Write-Host "PostgreSQL is running on 127.0.0.1:$Port"
