"""API автотесттері: курьерлер, тапсырыстар және мәртебелер ауысуы."""
import pytest

from app.status import TRANSITIONS, InvalidTransition, validate_transition


def make_courier(client, phone="+77010000001", name="Арман"):
    r = client.post("/api/couriers", json={"name": name, "phone": phone, "vehicle": "car"})
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def make_order(client):
    r = client.post("/api/orders", json={
        "customer_name": "Айгерім",
        "customer_phone": "+77771112233",
        "pickup_address": "Алматы, Абай 10",
        "delivery_address": "Алматы, Сәтпаев 22",
    })
    assert r.status_code == 201, r.get_json()
    return r.get_json()


# ---------- сервистік ----------
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json()["database"] == "up"


def test_metrics(client):
    client.get("/api/orders")
    body = client.get("/metrics").get_data(as_text=True)
    assert "courier_http_requests_total" in body


# ---------- курьерлер ----------
def test_create_and_list_courier(client):
    c = make_courier(client)
    assert c["is_available"] is True
    assert [x["id"] for x in client.get("/api/couriers").get_json()] == [c["id"]]


def test_courier_validation_and_duplicate(client):
    assert client.post("/api/couriers", json={"name": "Без телефона"}).status_code == 400
    make_courier(client)
    assert client.post("/api/couriers", json={"name": "Дубль", "phone": "+77010000001"}).status_code == 409


# ---------- тапсырыстар ----------
def test_create_order_defaults(client):
    o = make_order(client)
    assert o["status"] == "CREATED" and o["courier_id"] is None


def test_order_validation(client):
    r = client.post("/api/orders", json={"customer_name": "X"})
    assert r.status_code == 400
    assert "pickup_address" in r.get_json()["error"]


def test_order_not_found(client):
    assert client.get("/api/orders/999").status_code == 404


# ---------- мәртебелер ауысуы (нұсқаның негізгі талабы) ----------
def test_full_delivery_flow(client):
    c = make_courier(client)
    o = make_order(client)
    r = client.post(f"/api/orders/{o['id']}/assign", json={"courier_id": c["id"]})
    assert r.status_code == 200 and r.get_json()["status"] == "ASSIGNED"
    # тағайындалған курьер бос емес
    assert client.get("/api/couriers?available=true").get_json() == []
    for s in ("PICKED_UP", "IN_TRANSIT", "DELIVERED"):
        r = client.post(f"/api/orders/{o['id']}/status", json={"status": s})
        assert r.status_code == 200 and r.get_json()["status"] == s
    # жеткізгеннен кейін курьер қайта бос
    assert len(client.get("/api/couriers?available=true").get_json()) == 1
    hist = [h["new_status"] for h in client.get(f"/api/orders/{o['id']}/history").get_json()]
    assert hist == ["CREATED", "ASSIGNED", "PICKED_UP", "IN_TRANSIT", "DELIVERED"]


@pytest.mark.parametrize("bad", ["IN_TRANSIT", "DELIVERED", "PICKED_UP"])
def test_cannot_skip_statuses(client, bad):
    o = make_order(client)
    r = client.post(f"/api/orders/{o['id']}/status", json={"status": bad})
    assert r.status_code == 409
    assert "not allowed" in r.get_json()["error"]


def test_cannot_change_delivered_order(client):
    c = make_courier(client)
    o = make_order(client)
    client.post(f"/api/orders/{o['id']}/assign", json={"courier_id": c["id"]})
    for s in ("PICKED_UP", "IN_TRANSIT", "DELIVERED"):
        client.post(f"/api/orders/{o['id']}/status", json={"status": s})
    assert client.post(f"/api/orders/{o['id']}/status", json={"status": "CANCELLED"}).status_code == 409


def test_cancel_frees_courier(client):
    c = make_courier(client)
    o = make_order(client)
    client.post(f"/api/orders/{o['id']}/assign", json={"courier_id": c["id"]})
    r = client.post(f"/api/orders/{o['id']}/status", json={"status": "CANCELLED"})
    assert r.status_code == 200
    assert client.get("/api/couriers?available=true").get_json()[0]["id"] == c["id"]


def test_busy_courier_cannot_be_assigned(client):
    c = make_courier(client)
    o1, o2 = make_order(client), make_order(client)
    assert client.post(f"/api/orders/{o1['id']}/assign", json={"courier_id": c["id"]}).status_code == 200
    r = client.post(f"/api/orders/{o2['id']}/assign", json={"courier_id": c["id"]})
    assert r.status_code == 409 and "busy" in r.get_json()["error"]


def test_unknown_status_rejected(client):
    o = make_order(client)
    assert client.post(f"/api/orders/{o['id']}/status", json={"status": "LOST"}).status_code == 409


def test_filter_orders_by_status(client):
    make_order(client)
    assert len(client.get("/api/orders?status=CREATED").get_json()) == 1
    assert client.get("/api/orders?status=WRONG").status_code == 400


# ---------- күй машинасының unit-тесттері ----------
def test_state_machine_all_pairs():
    for cur, allowed in TRANSITIONS.items():
        for new in TRANSITIONS:
            if new in allowed:
                validate_transition(cur, new)
            else:
                with pytest.raises(InvalidTransition):
                    validate_transition(cur, new)
