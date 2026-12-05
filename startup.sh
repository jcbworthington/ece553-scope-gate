#!/usr/bin/env bash
# Azure App Service startup. The portal Startup Command is: bash startup.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}${PYTHONPATH:+:${PYTHONPATH}}"
# App Service sets PORT. Some images only set WEBSITES_PORT. Nginx expects this bind.
PORT_VALUE="${PORT:-${WEBSITES_PORT:-8000}}"
export PORT="$PORT_VALUE"
export PYTHONUNBUFFERED=1
exec python -m gunicorn \
  --chdir "$ROOT" \
  --bind="0.0.0.0:${PORT_VALUE}" \
  --timeout 600 \
  --access-logfile - \
  --error-logfile - \
  --capture-output \
  "scopegate.web:create_app()"
