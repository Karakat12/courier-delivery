#!/usr/bin/env bash
# Жүйе күйін тексеру: контейнерлер, /health, ресурстар
source "$(dirname "$0")/common.sh"

log "Контейнерлер:"
docker compose ps --format "table {{.Service}}\t{{.Status}}\t{{.Ports}}"

log "Денсаулық (/health):"
code=$(curl -s -o /tmp/health.json -w "%{http_code}" "$APP_URL/health" || echo 000)
if [ "$code" = "200" ]; then ok "HTTP $code $(cat /tmp/health.json)"; else fail "HTTP $code $(cat /tmp/health.json 2>/dev/null)"; fi

log "Ресурстар (docker stats):"
docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}" \
  $(docker compose ps -q)

[ "$code" = "200" ]
