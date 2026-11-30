#!/usr/bin/env bash
# ДҚ-ның SQL-дампы: backups/courier_YYYYMMDD_HHMMSS.sql.gz (соңғы 7 сақталады)
source "$(dirname "$0")/common.sh"
KEEP="${KEEP:-7}"
mkdir -p backups
FILE="backups/courier_$(date +%Y%m%d_%H%M%S).sql.gz"

log "Дамп жасалуда → $FILE"
docker compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner | gzip > "$FILE"

# Тұтастықты тексеру
gzip -t "$FILE" && [ "$(gunzip -c "$FILE" | grep -c 'CREATE TABLE')" -ge 3 ] \
  && ok "Бэкап дұрыс: $(du -h "$FILE" | cut -f1), кестелер: $(gunzip -c "$FILE" | grep -c 'CREATE TABLE')" \
  || { fail "Бэкап бүлінген"; rm -f "$FILE"; exit 1; }

# Ротация: тек соңғы $KEEP файл қалады
ls -1t backups/courier_*.sql.gz | tail -n +$((KEEP + 1)) | while read -r f; do rm -f "$f"; done
log "Сақталған бэкаптар:"; ls -lh backups/
