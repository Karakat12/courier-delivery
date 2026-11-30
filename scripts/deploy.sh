#!/usr/bin/env bash
# Қосымшаны жинау және өрістету: ./scripts/deploy.sh [--monitoring]
source "$(dirname "$0")/common.sh"

command -v docker >/dev/null || { fail "Docker орнатылмаған"; exit 1; }
docker info >/dev/null 2>&1 || { fail "Docker daemon іске қосылмаған"; exit 1; }

PROFILE=()
[ "${1:-}" = "--monitoring" ] && PROFILE=(--profile monitoring)

log "1/4 Образды жинау (courier-delivery:${APP_VERSION})"
docker compose build app

log "2/4 Сервистерді іске қосу"
docker compose ${PROFILE[@]+"${PROFILE[@]}"} up -d

log "3/4 /health тексеру (60 с дейін күту)"
for i in $(seq 1 30); do
  if curl -fsS "$APP_URL/health" >/dev/null 2>&1; then
    ok "Қосымша дайын: $APP_URL ($((i * 2)) с)"
    break
  fi
  [ "$i" -eq 30 ] && { fail "Қосымша 60 с ішінде іске қосылмады"; docker compose logs --tail=30 app; exit 1; }
  sleep 2
done

log "4/4 Күй"
docker compose ${PROFILE[@]+"${PROFILE[@]}"} ps
curl -s "$APP_URL/health"; echo
