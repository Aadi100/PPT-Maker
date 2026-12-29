#!/usr/bin/env bash
# Redeploy on the server: pull, install, restart, health check.   Run from ~/ppt-maker:  ./deploy.sh
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8030}"

git pull --ff-only
.venv/bin/pip install -q -r requirements.txt
sudo systemctl restart ppt-maker
for i in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null; then
    echo "OK: ppt-maker is up ($(git log --oneline -1))"; exit 0
  fi
  sleep 2
done
echo "FAILED: no health response. See: sudo journalctl -u ppt-maker -n 50 --no-pager" >&2
exit 1
