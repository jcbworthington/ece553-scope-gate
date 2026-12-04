#!/usr/bin/env bash
# Azure App Service startup. The portal Startup Command is: bash startup.sh
set -euo pipefail
exec gunicorn --bind="0.0.0.0:${PORT:-8000}" --timeout 600 "scopegate.web:create_app()"
