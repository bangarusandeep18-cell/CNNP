#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p reports
docker compose run --rm --no-deps -T lab python3 -m unittest -v tests.test_app 2>&1 | tee reports/unit.log
docker run --rm --network none --cap-add SYS_ADMIN --cap-add NET_ADMIN --security-opt apparmor=unconfined --security-opt systempaths=unconfined netguard-lab:local bash -ec 'mkdir -p /data; bash scripts/init.sh; python3 -m tests.live' 2>&1 | tee reports/network.log
docker compose ps | tee reports/compose.log
