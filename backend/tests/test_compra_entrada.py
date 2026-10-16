import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from src.models import Event, Payment, Ticket
from src.services import mercadopago

SCANNER_AUTH = {"Authorization": "Bearer test-scanner-secret"}


@pytest.fixture
def mp_preference_ok(monkeypatch):
    async def fake_create_preference(**kwargs):
        return {
            "id": "pref-123",
            "init_point": "https://mp.example/checkout/pref-123",
        }

    monkeypatch.setattr(mercadopago, "create_preference", fake_create_preference)
    return fake_create_preference


@pytest.fixture
def mp_status(monkeypatch):
    state = {"status": "approved"}

    async def fake_get_payment(mp_id):
        return {"id": mp_id, "status": state["status"]}

    monkeypatch.setattr(mercadopago, "get_payment", fake_get_payment)
    return state


def start_payment(client, quantity=1, key=None, **overrides):
    payload = {
        "buyer_name": "Juan",
        "buyer_lastname": "Pérez",
        "buyer_email": "juan.perez@example.com",
        "quantity": quantity,
    }
    payload.update(overrides)
    headers = {"Idempotency-Key": key or str(uuid.uuid4())}
    return client.post("/v1/payments/start", json=payload, headers=headers)


def send_webhook(client, payment_id, merchant_id="mp-1"):
    return client.post(
        "/v1/webhooks/mercado-pago",
        json={
            "type": "payment",
            "data": {"id": merchant_id},
            "external_reference": str(payment_id),
        },
    )


# ---------------------------------------------------------------------------
# Payment start
# ---------------------------------------------------------------------------

def test_start_payment_success(client, db, mp_preference_ok):
    response = start_payment(client, quantity=2)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["quantity"] == 2
    assert data["total"] == 14000.00
    assert data["payment_url"].startswith("https://mp.example")

    event = db.query(Event).first()
    assert event.reserved_quantity == 2


def test_quantity_over_limit_returns_400(client, mp_preference_ok):
    response = start_payment(client, quantity=6)
    assert response.status_code == 400
    assert response.json()["code"] == "BAD_REQUEST"


@pytest.mark.parametrize("bad_name", ["Juan123", "Juan!"])
def test_invalid_name_returns_400(client, mp_preference_ok, bad_name):
    response = start_payment(client, quantity=1, buyer_name=bad_name)
    assert response.status_code == 400


def test_missing_idempotency_key_returns_400(client, mp_preference_ok):
    response = client.post(
        "/v1/payments/start",
        json={
            "buyer_name": "Juan",
            "buyer_lastname": "Pérez",
            "buyer_email": "juan.perez@example.com",
            "quantity": 1,
        },
    )
    assert response.status_code == 400


def test_capacity_limit(client, db, mp_preference_ok):
    event = db.query(Event).first()
    event.capacity = 5
    db.commit()

    assert start_payment(client, quantity=5).status_code == 200

    response = start_payment(client, quantity=1)
    assert response.status_code == 409
    assert response.json()["code"] == "CONFLICT"


def test_capacity_concurrency_never_exceeds(client, db, mp_preference_ok):
    event = db.query(Event).first()
    event.capacity = 5
    db.commit()
    db.close()

    def attempt():
        try:
            return start_payment(client, quantity=1).status_code
        except Exception:
            return 500

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(lambda _: attempt(), range(10)))

    successes = results.count(200)
    assert successes <= 5

    check = db.query(Event).first()
    assert check.reserved_quantity <= check.capacity
    assert check.reserved_quantity == successes


def test_idempotency_same_payload_reuses_payment(client, db, mp_preference_ok):
    key = str(uuid.uuid4())
    first = start_payment(client, quantity=2, key=key)
    second = start_payment(client, quantity=2, key=key)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["payment_id"] == second.json()["payment_id"]
    assert db.query(Payment).count() == 1


def test_idempotency_different_payload_conflicts(client, mp_preference_ok):
    key = str(uuid.uuid4())
    assert start_payment(client, quantity=2, key=key).status_code == 200

    response = start_payment(client, quantity=3, key=key)
    assert response.status_code == 409
    assert response.json()["code"] == "IDEMPOTENCY_CONFLICT"


def test_preference_failure_keeps_reservation(client, db, monkeypatch):
    async def failing_create_preference(**kwargs):
        raise mercadopago.MercadoPagoError("boom")

    monkeypatch.setattr(mercadopago, "create_preference", failing_create_preference)

    response = start_payment(client, quantity=2)
    assert response.status_code == 500

    payment = db.query(Payment).first()
    assert payment.status == "pending"

    event = db.query(Event).first()
    assert event.reserved_quantity == 2


# ---------------------------------------------------------------------------
# Webhook
# ---------------------------------------------------------------------------

def test_webhook_approved_generates_tickets(client, db, mp_preference_ok, mp_status):
    payment_id = start_payment(client, quantity=2).json()["payment_id"]

    response = send_webhook(client, payment_id)
    assert response.status_code == 200

    db.expire_all()
    payment = db.query(Payment).filter(Payment.id == uuid.UUID(payment_id)).first()
    assert payment.status == "approved"

    tickets = db.query(Ticket).filter(Ticket.payment_id == payment.id).all()
    assert len(tickets) == 2
    assert all(t.status == "active" for t in tickets)

    event = db.query(Event).first()
    assert event.reserved_quantity == 0


def test_webhook_rejected_releases_reservation(client, db, mp_preference_ok, mp_status):
    mp_status["status"] = "rejected"
    payment_id = start_payment(client, quantity=3).json()["payment_id"]

    assert send_webhook(client, payment_id).status_code == 200

    db.expire_all()
    payment = db.query(Payment).filter(Payment.id == uuid.UUID(payment_id)).first()
    assert payment.status == "rejected"
    assert db.query(Ticket).count() == 0
    assert db.query(Event).first().reserved_quantity == 0


def test_webhook_pending_leaves_state(client, db, mp_preference_ok, mp_status):
    mp_status["status"] = "pending"
    payment_id = start_payment(client, quantity=2).json()["payment_id"]

    assert send_webhook(client, payment_id).status_code == 200

    db.expire_all()
    payment = db.query(Payment).filter(Payment.id == uuid.UUID(payment_id)).first()
    assert payment.status == "pending"
    assert db.query(Event).first().reserved_quantity == 2


def test_webhook_duplicate_is_idempotent(client, db, mp_preference_ok, mp_status):
    payment_id = start_payment(client, quantity=2).json()["payment_id"]

    assert send_webhook(client, payment_id).status_code == 200
    assert send_webhook(client, payment_id).status_code == 200

    assert db.query(Ticket).count() == 2
    assert db.query(Event).first().reserved_quantity == 0


def test_webhook_expired_payment_rejects(client, db, mp_preference_ok, mp_status):
    payment_id = start_payment(client, quantity=2).json()["payment_id"]

    payment = db.query(Payment).filter(Payment.id == uuid.UUID(payment_id)).first()
    payment.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()

    assert send_webhook(client, payment_id).status_code == 200

    db.expire_all()
    payment = db.query(Payment).filter(Payment.id == uuid.UUID(payment_id)).first()
    assert payment.status == "rejected"
    assert db.query(Ticket).count() == 0
    assert db.query(Event).first().reserved_quantity == 0


def test_webhook_invalid_signature_rejected(client, monkeypatch):
    import src.api.webhooks as webhooks_module

    monkeypatch.setattr(
        webhooks_module.mercadopago, "verify_webhook_signature", lambda **kwargs: False
    )
    response = client.post(
        "/v1/webhooks/mercado-pago",
        json={"type": "payment", "data": {"id": "mp-1"}},
        headers={"x-signature": "ts=1,v1=invalid"},
    )
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# Ticket access
# ---------------------------------------------------------------------------

def approve_payment(client, db, mp_preference_ok, mp_status, quantity=1):
    payment_id = start_payment(client, quantity=quantity).json()["payment_id"]
    assert send_webhook(client, payment_id).status_code == 200
    db.expire_all()
    payment = db.query(Payment).filter(Payment.id == uuid.UUID(payment_id)).first()
    tickets = db.query(Ticket).filter(Ticket.payment_id == payment.id).all()
    return payment, tickets


def test_get_ticket_by_access_token(client, db, mp_preference_ok, mp_status):
    _, tickets = approve_payment(client, db, mp_preference_ok, mp_status, quantity=2)

    response = client.get(f"/v1/tickets/{tickets[0].access_token}")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "active"
    assert data["event"]["name"] == "Festival Wachín"
    assert data["event"]["location"] == "Villa Amelia"
    assert data["qr_code_url"].endswith(".png")
    assert "qr_token" not in data


def test_get_ticket_invalid_token(client):
    response = client.get("/v1/tickets/not-a-uuid")
    assert response.status_code == 400


def test_get_ticket_not_found(client):
    response = client.get(f"/v1/tickets/{uuid.uuid4()}")
    assert response.status_code == 404


def test_get_ticket_qr_png(client, db, mp_preference_ok, mp_status):
    _, tickets = approve_payment(client, db, mp_preference_ok, mp_status)

    response = client.get(f"/v1/tickets/qr/{tickets[0].qr_token}.png")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content[:8] == b"\x89PNG\r\n\x1a\n"


# ---------------------------------------------------------------------------
# Scanner
# ---------------------------------------------------------------------------

def test_scanner_validates_active_ticket(client, db, mp_preference_ok, mp_status):
    _, tickets = approve_payment(client, db, mp_preference_ok, mp_status)

    response = client.post(
        f"/v1/tickets/{tickets[0].qr_token}/validate", headers=SCANNER_AUTH
    )
    assert response.status_code == 200
    data = response.json()
    assert data["valid"] is True
    assert data["ticket_status"] == "used"

    db.expire_all()
    ticket = db.query(Ticket).filter(Ticket.id == tickets[0].id).first()
    assert ticket.status == "used"
    assert ticket.used_at is not None


def test_scanner_rejects_second_scan(client, db, mp_preference_ok, mp_status):
    _, tickets = approve_payment(client, db, mp_preference_ok, mp_status)

    client.post(f"/v1/tickets/{tickets[0].qr_token}/validate", headers=SCANNER_AUTH)
    response = client.post(
        f"/v1/tickets/{tickets[0].qr_token}/validate", headers=SCANNER_AUTH
    )
    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert response.json()["ticket_status"] == "used"


def test_scanner_unauthorized(client):
    response = client.post(f"/v1/tickets/{uuid.uuid4()}/validate")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_scanner_not_found(client):
    response = client.post(
        f"/v1/tickets/{uuid.uuid4()}/validate", headers=SCANNER_AUTH
    )
    assert response.status_code == 404
    assert response.json()["valid"] is False


def test_scanner_cancelled_ticket(client, db, mp_preference_ok, mp_status):
    _, tickets = approve_payment(client, db, mp_preference_ok, mp_status)
    ticket = db.query(Ticket).filter(Ticket.id == tickets[0].id).first()
    ticket.status = "cancelled"
    db.commit()

    response = client.post(
        f"/v1/tickets/{tickets[0].qr_token}/validate", headers=SCANNER_AUTH
    )
    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert response.json()["ticket_status"] == "cancelled"


def test_scanner_concurrent_single_winner(client, db, mp_preference_ok, mp_status):
    _, tickets = approve_payment(client, db, mp_preference_ok, mp_status)
    qr = str(tickets[0].qr_token)

    def scan():
        try:
            return client.post(
                f"/v1/tickets/{qr}/validate", headers=SCANNER_AUTH
            ).json()["valid"]
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda _: scan(), range(5)))

    assert results.count(True) == 1
