#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
while true; do
  docker compose ps --format '{{.State}} / {{.Health}}' lab | docker compose exec -T lab sh -c 'cat >/run/status.tmp; mv /run/status.tmp /run/status'
  sleep 10
done
