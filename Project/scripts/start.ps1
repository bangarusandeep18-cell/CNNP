$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot/.."
docker info --format "{{.ServerVersion}}"
if ($LASTEXITCODE) { throw "Start Docker Desktop and wait for the engine" }
function New-LabPassword {
  $bytes = New-Object byte[] 20
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $rng.GetBytes($bytes)
  $rng.Dispose()
  return [BitConverter]::ToString($bytes).Replace("-","")
}
if (!(Test-Path .env)) {
  @("ADMIN_PASSWORD=$(New-LabPassword)","VIEW_PASSWORD=$(New-LabPassword)") | Set-Content -Encoding ASCII .env
}
docker compose build
if ($LASTEXITCODE) { throw "Build failed" }
docker compose run --rm --no-deps lab bash scripts/check.sh
if ($LASTEXITCODE) { throw "Check Linux kernel features" }
docker compose up -d --wait --wait-timeout 120
if ($LASTEXITCODE) { docker compose logs --tail 50 lab; throw "Check setup log" }
docker compose ps
Write-Output 'Open http://127.0.0.1:8080 and use Get-Content .env locally for passwords.'
