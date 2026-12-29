#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker info >/dev/null || { echo 'Start Docker Desktop and enable Ubuntu WSL integration.'; exit 1; }
docker compose version
if [ ! -f .env ]; then
  umask 077
  printf 'ADMIN_PASSWORD=%s\nVIEW_PASSWORD=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" >.env
fi
docker compose build
docker compose run --rm --no-deps lab bash scripts/check.sh
docker compose up -d --wait --wait-timeout 120 || { docker compose logs --tail 50 lab; exit 1; }
docker compose ps
echo 'Open http://127.0.0.1:8080 and run cat .env locally to see the passwords.'
