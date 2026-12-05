#!/usr/bin/env bash
# Azure App Service. Prefer portal: gunicorn --bind=0.0.0.0:8000 --timeout 600 app:app
# bash startup.sh is not wrapped by Oryx, so this script must activate antenv itself.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}${PYTHONPATH:+:${PYTHONPATH}}"
PORT_VALUE="${PORT:-${WEBSITES_PORT:-8000}}"
export PORT="$PORT_VALUE"
export PYTHONUNBUFFERED=1

_activate_antenv() {
  local candidate
  for candidate in \
    "/antenv/bin/activate" \
    "${HOME}/antenv/bin/activate" \
    "${ROOT}/antenv/bin/activate" \
    "/home/web_sierra/antenv/bin/activate" \
    "/home/web_sierra/wwwroot/antenv/bin/activate" \
    "${HOME}/site/wwwroot/antenv/bin/activate"
  do
    if [ -f "$candidate" ]; then
      # shellcheck disable=SC1090
      source "$candidate"
      return 0
    fi
  done
  return 1
}

_activate_antenv || true

GUNICORN="$(command -v gunicorn || true)"
if [ -z "$GUNICORN" ]; then
  for candidate in \
    "/antenv/bin/gunicorn" \
    "${HOME}/antenv/bin/gunicorn" \
    "${ROOT}/antenv/bin/gunicorn" \
    "/home/web_sierra/antenv/bin/gunicorn" \
    "/home/web_sierra/wwwroot/antenv/bin/gunicorn"
  do
    if [ -x "$candidate" ]; then
      GUNICORN="$candidate"
      break
    fi
  done
fi
if [ -z "$GUNICORN" ]; then
  echo "gunicorn not found after antenv activate. Install requirements.txt." >&2
  exit 1
fi

exec "$GUNICORN" \
  --chdir "$ROOT" \
  --bind="0.0.0.0:${PORT_VALUE}" \
  --timeout 600 \
  --access-logfile - \
  --error-logfile - \
  --capture-output \
  app:app
