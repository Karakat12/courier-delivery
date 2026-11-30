"""Курьерлік жеткізу қызметінің REST API-і."""
import logging
import os
import sys
import time

from flask import Flask, g, jsonify, request

from app import db
from app.status import (
    FINAL_STATUSES,
    STATUSES,
    InvalidTransition,
    validate_transition,
)

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")

logging.basicConfig(
    stream=sys.stdout,
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("courier")

# Қарапайым Prometheus метрикалары (жадта)
METRICS = {"requests": {}, "errors": 0, "started": time.time()}


def create_app() -> Flask:
    app = Flask(__name__)
    app.json.ensure_ascii = False  # кирилл/қазақ әріптерін JSON-да оқылатындай шығару
    db.init_db()
    log.info("app started version=%s db=%s", APP_VERSION, "postgres" if db.is_postgres() else "sqlite")

    @app.before_request
    def _start():
        g.t0 = time.perf_counter()
        g.conn = None

    @app.after_request
    def _log(resp):
        ms = (time.perf_counter() - g.t0) * 1000
        key = (request.path if not request.path.startswith("/api/orders/") else "/api/orders/<id>", resp.status_code)
        METRICS["requests"][key] = METRICS["requests"].get(key, 0) + 1
        code = resp.status_code
        level = logging.ERROR if code >= 500 else logging.WARNING if code >= 400 else logging.INFO
        if request.path not in ("/health", "/metrics"):
            log.log(level, "%s %s status=%s duration_ms=%.1f", request.method, request.path, resp.status_code, ms)
        return resp

    @app.teardown_request
    def _close(exc):
        conn = g.pop("conn", None)
        if conn is not None:
            conn.close()

    def conn():
        if g.get("conn") is None:
            g.conn = db.connect()
        return g.conn

    def error(msg, code):
        if code >= 500:
            METRICS["errors"] += 1
        return jsonify({"error": msg}), code

    def body(*required):
        data = request.get_json(silent=True) or {}
        missing = [f for f in required if not str(data.get(f, "")).strip()]
        return data, missing

    def courier_out(c):
        c["is_available"] = bool(c["is_available"])
        return _ser(c)

    # ---------------- сервистік эндпоинттер ----------------
    @app.get("/health")
    def health():
        try:
            c = db.connect()
            db.fetch_one(c, "SELECT 1 AS ok")
            c.close()
            return jsonify({"status": "ok", "database": "up", "version": APP_VERSION})
        except Exception as e:  # noqa: BLE001
            log.error("health check failed: database unavailable: %s", e)
            METRICS["errors"] += 1
            return jsonify({"status": "error", "database": "down", "version": APP_VERSION}), 503

    @app.get("/metrics")
    def metrics():
        lines = [
            "# TYPE courier_http_requests_total counter",
            *[
                f'courier_http_requests_total{{path="{p}",status="{s}"}} {v}'
                for (p, s), v in sorted(METRICS["requests"].items())
            ],
            "# TYPE courier_errors_total counter",
            f"courier_errors_total {METRICS['errors']}",
            "# TYPE courier_uptime_seconds gauge",
            f"courier_uptime_seconds {time.time() - METRICS['started']:.0f}",
        ]
        return "\n".join(lines) + "\n", 200, {"Content-Type": "text/plain; version=0.0.4"}

    # ---------------- курьерлер ----------------
    @app.get("/api/couriers")
    def list_couriers():
        only_free = request.args.get("available") == "true"
        q = "SELECT * FROM couriers"
        if only_free:
            q += " WHERE is_available = %s"
        rows = db.fetch_all(conn(), q + " ORDER BY id", (True,) if only_free else ())
        return jsonify([courier_out(r) for r in rows])

    @app.post("/api/couriers")
    def create_courier():
        data, missing = body("name", "phone")
        if missing:
            return error(f"required fields: {', '.join(missing)}", 400)
        c = conn()
        if db.fetch_one(c, "SELECT id FROM couriers WHERE phone = %s", (data["phone"],)):
            return error("courier with this phone already exists", 409)
        row = db.fetch_one(
            c,
            "INSERT INTO couriers (name, phone, vehicle) VALUES (%s, %s, %s) RETURNING *",
            (data["name"].strip(), data["phone"].strip(), data.get("vehicle", "bike")),
        )
        c.commit()
        log.info("courier created id=%s", row["id"])
        return jsonify(courier_out(row)), 201

    # ---------------- тапсырыстар ----------------
    @app.get("/api/orders")
    def list_orders():
        status = request.args.get("status")
        if status and status not in STATUSES:
            return error(f"unknown status: {status}", 400)
        q, p = "SELECT * FROM orders", ()
        if status:
            q, p = q + " WHERE status = %s", (status,)
        return jsonify([_ser(r) for r in db.fetch_all(conn(), q + " ORDER BY id", p)])

    @app.post("/api/orders")
    def create_order():
        data, missing = body("customer_name", "customer_phone", "pickup_address", "delivery_address")
        if missing:
            return error(f"required fields: {', '.join(missing)}", 400)
        c = conn()
        row = db.fetch_one(
            c,
            "INSERT INTO orders (customer_name, customer_phone, pickup_address, delivery_address) "
            "VALUES (%s, %s, %s, %s) RETURNING *",
            tuple(data[k].strip() for k in ("customer_name", "customer_phone", "pickup_address", "delivery_address")),
        )
        db.execute(c, "INSERT INTO order_status_history (order_id, old_status, new_status) VALUES (%s, NULL, %s)",
                   (row["id"], "CREATED"))
        c.commit()
        log.info("order created id=%s", row["id"])
        return jsonify(_ser(row)), 201

    @app.get("/api/orders/<int:order_id>")
    def get_order(order_id):
        row = db.fetch_one(conn(), "SELECT * FROM orders WHERE id = %s", (order_id,))
        return jsonify(_ser(row)) if row else error("order not found", 404)

    @app.get("/api/orders/<int:order_id>/history")
    def order_history(order_id):
        c = conn()
        if not db.fetch_one(c, "SELECT id FROM orders WHERE id = %s", (order_id,)):
            return error("order not found", 404)
        rows = db.fetch_all(c, "SELECT old_status, new_status, changed_at FROM order_status_history "
                               "WHERE order_id = %s ORDER BY id", (order_id,))
        return jsonify([_ser(r) for r in rows])

    @app.post("/api/orders/<int:order_id>/assign")
    def assign_courier(order_id):
        data, missing = body("courier_id")
        if missing:
            return error("required fields: courier_id", 400)
        c = conn()
        order = db.fetch_one(c, "SELECT * FROM orders WHERE id = %s", (order_id,))
        if not order:
            return error("order not found", 404)
        courier = db.fetch_one(c, "SELECT * FROM couriers WHERE id = %s", (int(data["courier_id"]),))
        if not courier:
            return error("courier not found", 404)
        if not courier["is_available"]:
            return error("courier is busy", 409)
        try:
            validate_transition(order["status"], "ASSIGNED")
        except InvalidTransition as e:
            return error(str(e), 409)
        _change_status(c, order, "ASSIGNED", courier_id=courier["id"])
        db.execute(c, "UPDATE couriers SET is_available = %s WHERE id = %s", (False, courier["id"]))
        c.commit()
        log.info("order assigned id=%s courier_id=%s", order_id, courier["id"])
        return jsonify(_ser(db.fetch_one(c, "SELECT * FROM orders WHERE id = %s", (order_id,))))

    @app.post("/api/orders/<int:order_id>/status")
    def update_status(order_id):
        data, missing = body("status")
        if missing:
            return error("required fields: status", 400)
        new = data["status"].strip().upper()
        c = conn()
        order = db.fetch_one(c, "SELECT * FROM orders WHERE id = %s", (order_id,))
        if not order:
            return error("order not found", 404)
        if new == "ASSIGNED":
            return error("use /assign endpoint to assign a courier", 400)
        try:
            validate_transition(order["status"], new)
        except InvalidTransition as e:
            log.warning("invalid transition order=%s %s", order_id, e)
            return error(str(e), 409)
        _change_status(c, order, new)
        if new in FINAL_STATUSES and order["courier_id"]:
            db.execute(c, "UPDATE couriers SET is_available = %s WHERE id = %s", (True, order["courier_id"]))
        c.commit()
        log.info("order status changed id=%s %s->%s", order_id, order["status"], new)
        return jsonify(_ser(db.fetch_one(c, "SELECT * FROM orders WHERE id = %s", (order_id,))))

    @app.errorhandler(Exception)
    def unhandled(e):
        from werkzeug.exceptions import HTTPException

        if isinstance(e, HTTPException):
            return error(e.description, e.code)
        log.exception("unhandled error: %s", e)
        return error("internal server error", 500)

    return app


def _change_status(c, order, new, courier_id=None):
    if courier_id is not None:
        db.execute(c, "UPDATE orders SET status = %s, courier_id = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                   (new, courier_id, order["id"]))
    else:
        db.execute(c, "UPDATE orders SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                   (new, order["id"]))
    db.execute(c, "INSERT INTO order_status_history (order_id, old_status, new_status) VALUES (%s, %s, %s)",
               (order["id"], order["status"], new))


def _ser(row):
    """datetime → ISO жолына айналдыру."""
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in row.items()}


app = create_app() if os.getenv("APP_AUTOINIT", "1") == "1" else None
