#!/usr/bin/env bash
# Демо деректер: 3 курьер, 4 тапсырыс, бір толық жеткізу циклі
source "$(dirname "$0")/common.sh"
post() { curl -s -X POST "$APP_URL$1" -H 'Content-Type: application/json' -d "$2"; echo; }

log "Курьерлер"
post /api/couriers '{"name":"Арман Сейітов","phone":"+77011110001","vehicle":"car"}'
post /api/couriers '{"name":"Дана Омарова","phone":"+77011110002","vehicle":"bike"}'
post /api/couriers '{"name":"Ерлан Қасым","phone":"+77011110003","vehicle":"scooter"}'

log "Тапсырыстар"
for i in 1 2 3 4; do
  post /api/orders "{\"customer_name\":\"Клиент $i\",\"customer_phone\":\"+7777000000$i\",\"pickup_address\":\"Алматы, Абай д. $i\",\"delivery_address\":\"Алматы, Сәтпаев к. 2$i\"}"
done

log "1-тапсырыс: толық жеткізу циклі"
post /api/orders/1/assign '{"courier_id":1}'
for s in PICKED_UP IN_TRANSIT DELIVERED; do post /api/orders/1/status "{\"status\":\"$s\"}"; done
log "2-тапсырыс: курьер тағайындалды"
post /api/orders/2/assign '{"courier_id":2}'
log "Қате ауысу (CREATED → DELIVERED) — 409 күтіледі"
post /api/orders/3/status '{"status":"DELIVERED"}'
