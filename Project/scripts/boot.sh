set -eu
mkdir -p /data
bash scripts/init.sh > /run/setup 2>&1 || cat /run/setup
exec gunicorn --bind 0.0.0.0:8080 --workers 1 --threads 12 --timeout 120 backend.app:app
