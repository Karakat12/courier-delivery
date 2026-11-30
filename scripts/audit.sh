#!/usr/bin/env bash
# Контейнерленген инфрақұрылымның базалық қауіпсіздік аудиті (DevSecOps)
source "$(dirname "$0")/common.sh"
score=0; total=0
check() { total=$((total + 1)); if eval "$2" >/dev/null 2>&1; then ok "$1"; score=$((score + 1)); else fail "$1"; fi; }

log "1. Құпиялар"
check ".env файлы .gitignore-да"                 "git check-ignore -q .env"
check ".env Git-те бақыланбайды"                  "! git ls-files --error-unmatch .env"
check ".env.example-да нақты құпия сөз жоқ"      "grep -q 'change_me' .env.example"
check "Құпия сөз әдепкі мәннен өзгертілген"      "! grep -q 'POSTGRES_PASSWORD=change_me' .env"

log "2. Пайдаланушылар (non-root)"
APP_UID=$(docker compose exec -T app id -u)
echo "  app UID = $APP_UID ($(docker compose exec -T app id -un))"
check "app контейнері root емес"                  "[ '$APP_UID' != '0' ]"
check "app файлдық жүйесі read-only"              "[ \"\$(docker inspect -f '{{.HostConfig.ReadonlyRootfs}}' \$(docker compose ps -q app))\" = true ]"
check "privileged режимі өшірулі"                 "[ \"\$(docker inspect -f '{{.HostConfig.Privileged}}' \$(docker compose ps -q app))\" = false ]"

log "3. Ашық порттар"
docker compose ps --format "  {{.Service}}: {{.Ports}}"
check "ДҚ порты хостқа ашылмаған"                 "[ -z \"\$(docker port \$(docker compose ps -q db))\" ]"
check "app тек 127.0.0.1-де тыңдайды"            "docker compose port app 8000 | grep -q '^127.0.0.1:'"
check "backend желісі internal (оқшауланған)"    "[ \"\$(docker network inspect -f '{{.Internal}}' courier-delivery_backend)\" = true ]"

log "4. Образ"
check "Базалық образдың нақты нұсқасы бекітілген" "grep -qE '^FROM python:[0-9]+\.[0-9]+\.[0-9]+' Dockerfile"
if command -v trivy >/dev/null; then
  log "Trivy (HIGH,CRITICAL):"
  trivy image --quiet --severity HIGH,CRITICAL --ignore-unfixed "courier-delivery:${APP_VERSION}" | tail -15 || true
fi

log "Нәтиже: $score / $total тексеру өтті"
