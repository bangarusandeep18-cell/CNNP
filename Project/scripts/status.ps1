Set-Location "$PSScriptRoot/.."
while ($true) {
  docker compose ps --format '{{.State}} / {{.Health}}' lab | docker compose exec -T lab sh -c 'cat >/run/status.tmp; mv /run/status.tmp /run/status'
  if ($LASTEXITCODE) {break}
  Start-Sleep -Seconds 10
}
