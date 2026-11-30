#!/usr/bin/env bash
# Барлық скрипттерге ортақ функциялар
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "❌ .env файлы жоқ. Алдымен: cp .env.example .env"; exit 1; }
set -a; source .env; set +a
APP_URL="http://localhost:${APP_PORT:-8080}"
log()  { echo "[$(date '+%F %T')] $*"; }
ok()   { echo "  ✅ $*"; }
fail() { echo "  ❌ $*"; }
