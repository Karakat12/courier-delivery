#!/usr/bin/env bash
# ДҚ-ны дамптан қалпына келтіру: ./scripts/restore.sh backups/<файл>.sql.gz [--yes]
source "$(dirname "$0")/common.sh"
FILE="${1:-$(ls -1t backups/courier_*.sql.gz 2>/dev/null | head -1)}"
[ -f "$FILE" ] || { fail "Бэкап файлы табылмады: $FILE"; exit 1; }

if [ "${2:-}" != "--yes" ]; then
  read -r -p "⚠️  '$POSTGRES_DB' деректері $FILE көшірмесімен ауыстырылады. Жалғастыру керек пе? [y/N] " ans
  [ "$ans" = "y" ] || { echo "Тоқтатылды"; exit 0; }
fi

log "Қалпына келтіру: $FILE"
gunzip -c "$FILE" | docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null
ok "Қалпына келтірілді"
docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c \
  "SELECT (SELECT count(*) FROM couriers) AS couriers, (SELECT count(*) FROM orders) AS orders,
          (SELECT count(*) FROM order_status_history) AS history;"
