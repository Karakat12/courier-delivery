#!/usr/bin/env bash
# Логтарды сүзу және талдау: ./scripts/logs.sh [уақыт, мыс. 30m]
source "$(dirname "$0")/common.sh"
SINCE="${1:-30m}"

LOGS=$(docker compose logs --no-color --since "$SINCE" app db)
log "Соңғы $SINCE ішіндегі логтар талдауы"
echo "  Барлық жол:     $(echo "$LOGS" | grep -c . || true)"
echo "  INFO:           $(echo "$LOGS" | grep -c ' INFO ' || true)"
echo "  WARNING:        $(echo "$LOGS" | grep -c ' WARNING ' || true)"
echo "  ERROR/FATAL:    $(echo "$LOGS" | grep -cE ' ERROR |FATAL' || true)"
echo "  HTTP 4xx:       $(echo "$LOGS" | grep -cE 'status=4[0-9]{2}' || true)"
echo "  HTTP 5xx:       $(echo "$LOGS" | grep -cE 'status=5[0-9]{2}' || true)"

log "Соңғы қателер мен ескертулер:"
echo "$LOGS" | grep -E ' (ERROR|WARNING) |FATAL' | tail -15 || echo "  қате жоқ"
