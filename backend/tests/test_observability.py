"""Structured logs without personal data or tokens (T055, T057; NFR-006, NFR-012).

Every value here is TEST DATA.
"""

from __future__ import annotations

import json
import logging
import uuid

import pytest
from test_payment_flow import deliver, start, tickets_of

from src.observability import JsonFormatter, configure_logging, describe_exception

EMAIL = "ana@example.com"


@pytest.fixture
def lines(caplog):
    """Every line rendered when it is written, exactly as production does."""
    caplog.set_level(logging.INFO)
    caplog.set_level(logging.WARNING, logger="httpx")  # the test client logs its own requests
    written: list[str] = []

    class Collector(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            written.append(self.format(record))

    collector = Collector()
    collector.setFormatter(JsonFormatter())
    logging.getLogger().addHandler(collector)
    yield lambda: written
    logging.getLogger().removeHandler(collector)


def access(lines) -> list[dict]:
    return [entry for entry in map(json.loads, lines()) if entry["logger"] == "access"]


def test_access_log_has_the_route_template_and_a_request_id(shop, on_sale_event, lines):
    response = shop.get(f"/v1/events/{on_sale_event.slug}", headers={"X-Forwarded-For": "ignored"})
    (entry,) = access(lines)
    assert entry["method"] == "GET"
    assert entry["route"] == "/v1/events/{slug}"
    assert entry["status"] == 200
    assert entry["duration_ms"] >= 0
    assert response.headers["x-request-id"] == entry["request_id"]


def test_tokens_and_searches_never_reach_the_logs(
    shop, db_session, on_sale_event, fake_provider, lines
):
    from test_reconciliation import login

    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    deliver(shop, "mp-1")
    ticket = tickets_of(db_session, payment_id)[0]
    shop.get(f"/v1/tickets/{ticket.access_token}")
    shop.get(f"/v1/tickets/{ticket.access_token}/qr.png")
    shop.post(f"/v1/events/{on_sale_event.slug}/tickets/{ticket.qr_token}/validate")
    login(shop)
    shop.get(
        f"/v1/admin/events/{on_sale_event.slug}/buyers",
        params={"q": EMAIL, "reveal_email": "true", "reason": "Support"},
    )
    shop.get(f"/missing/{ticket.access_token}")
    text = "\n".join(lines())
    for secret in (str(ticket.access_token), str(ticket.qr_token), EMAIL, "example.com"):
        assert secret not in text
    assert "/v1/tickets/{access_token}" in text


def test_exceptions_are_logged_by_type_and_place_only():
    def fail() -> None:
        raise ValueError(f"Failing row contains {EMAIL}")

    try:
        fail()
    except ValueError as exc:
        text = describe_exception(exc)
        record = logging.LogRecord("x", logging.ERROR, __file__, 1, "Boom", None, (type(exc), exc, exc.__traceback__))
    assert text.startswith("ValueError at test_observability.py:")
    assert "fail" in text and EMAIL not in text
    entry = json.loads(JsonFormatter().format(record))
    assert entry["message"] == "Boom" and entry["exception"] == text


def test_failed_processing_is_logged_without_the_message(
    shop, on_sale_event, fake_provider, monkeypatch, lines, caplog
):
    from src.services import webhooks

    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")

    def explode(*args, **kwargs):
        raise RuntimeError(f"Key (buyer_email)=({EMAIL}) already exists")

    monkeypatch.setattr(webhooks, "process_provider_payment", explode)
    assert deliver(shop, "mp-1").status_code == 500
    assert "RuntimeError at " in "\n".join(lines())
    assert EMAIL not in "\n".join(lines()) and EMAIL not in caplog.text


def test_unhandled_errors_answer_with_the_request_id(shop, on_sale_event, monkeypatch, lines):
    from src.api import public_events

    def explode(*args, **kwargs):
        raise RuntimeError(EMAIL)

    monkeypatch.setattr(public_events, "get_public_event", explode)
    response = shop.get(f"/v1/events/{on_sale_event.slug}")
    assert (response.status_code, response.json()["code"]) == (500, "INTERNAL_ERROR")
    entries = [json.loads(line) for line in lines()]
    (error,) = [entry for entry in entries if entry["message"].startswith("Unhandled")]
    assert error["request_id"] == response.headers["x-request-id"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert access(lines)[0]["status"] == 500
    assert EMAIL not in "\n".join(lines())


def test_configuration_replaces_the_server_access_log():
    root = logging.getLogger()
    names = ("uvicorn", "uvicorn.error", "uvicorn.access", "httpx")
    before = (root.handlers[:], root.level, {n: _state(n) for n in names})
    try:
        configure_logging()
        configure_logging()
        assert sum(isinstance(h.formatter, JsonFormatter) for h in root.handlers) == 1
        assert logging.getLogger("uvicorn.access").disabled
        assert logging.getLogger("uvicorn.error").handlers == []
        assert logging.getLogger("uvicorn").handlers == []
        assert logging.getLogger("httpx").level == logging.WARNING
    finally:
        root.handlers[:], root.level = before[0], before[1]
        for name, (handlers, level, propagate, disabled) in before[2].items():
            logger = logging.getLogger(name)
            logger.handlers[:], logger.level = handlers, level
            logger.propagate, logger.disabled = propagate, disabled


def _state(name: str):
    logger = logging.getLogger(name)
    return logger.handlers[:], logger.level, logger.propagate, logger.disabled


def test_the_database_engine_hides_the_parameters_of_failed_statements(monkeypatch):
    from src import database

    database.get_engine.cache_clear()
    try:
        assert database.get_engine().hide_parameters is True
    finally:
        database.get_engine.cache_clear()


def test_request_ids_are_unique(shop):
    first, second = (shop.get("/health").headers["x-request-id"] for _ in range(2))
    assert first != second
    assert uuid.UUID(first)
