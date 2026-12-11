"""Email alert to the owner for purchases that need attention (T057, NFR-006).

Owner decision of 2026-12-11: one email per purchase to ``ALERT_EMAIL``, without any
data of the buyer. Every value here is TEST DATA.
"""

from __future__ import annotations

import logging

import pytest
from sqlalchemy import select
from test_payment_flow import RecordingSender, deliver, reload, start
from test_reconciliation import expire_now, login

from src.config import ConfigurationError, load_settings
from src.models import EmailOutbox
from src.services.outbox import TEMPLATE_PURCHASE, TEMPLATE_REVIEW_ALERT, send_pending

OWNER = "owner@example.com"


@pytest.fixture
def alerts_on(shop):
    shop.app.state.settings.ALERT_EMAIL = OWNER
    return shop.app.state.settings


def alerts(db) -> list[EmailOutbox]:
    db.expire_all()
    return list(db.scalars(select(EmailOutbox).where(EmailOutbox.template == TEMPLATE_REVIEW_ALERT)))


def late(shop, db, event, provider):
    payment_id = start(shop, event)
    expire_now(db, payment_id)
    provider.set_payment("mp-late", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-late").status_code == 200
    return payment_id


def test_a_late_approval_alerts_once(shop, db_session, on_sale_event, fake_provider, alerts_on):
    payment_id = late(shop, db_session, on_sale_event, fake_provider)
    for _ in range(3):
        deliver(shop, "mp-late")
    (row,) = alerts(db_session)
    assert (row.payment_id, row.recipient, row.status) == (payment_id, OWNER, "pending")
    assert row.payload["reason"] == "LATE_APPROVAL"


def test_a_wrong_amount_alerts(shop, db_session, on_sale_event, fake_provider, alerts_on):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "1.00")
    deliver(shop, "mp-1")
    (row,) = alerts(db_session)
    assert row.payload["reason"] == "AMOUNT_MISMATCH"


def test_a_normal_purchase_does_not_alert(shop, db_session, on_sale_event, fake_provider, alerts_on):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    deliver(shop, "mp-1")
    assert alerts(db_session) == []
    assert db_session.scalars(select(EmailOutbox.template)).all() == [TEMPLATE_PURCHASE]


def test_without_alert_email_the_review_is_still_opened(shop, db_session, on_sale_event, fake_provider):
    payment_id = late(shop, db_session, on_sale_event, fake_provider)
    assert reload(db_session, payment_id).review_required is True
    assert alerts(db_session) == []


def test_a_second_problem_while_the_review_is_open_does_not_repeat_the_email(
    shop, db_session, on_sale_event, fake_provider, alerts_on
):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    deliver(shop, "mp-1")
    fake_provider.set_payment("mp-1", "in_mediation", payment_id, "2000.00")
    deliver(shop, "mp-1")
    alerts(db_session)[0].status = "sent"
    db_session.commit()
    fake_provider.set_payment("mp-1", "charged_back", payment_id, "2000.00")
    deliver(shop, "mp-1")
    (row,) = alerts(db_session)
    assert (row.status, row.payload["reason"]) == ("sent", "IN_MEDIATION")


def test_a_review_opened_again_after_closing_it_alerts_again(
    shop, db_session, on_sale_event, fake_provider, alerts_on
):
    payment_id = start(shop, on_sale_event)
    for status in ("approved", "in_mediation"):
        fake_provider.set_payment("mp-1", status, payment_id, "2000.00")
        deliver(shop, "mp-1")
    (row,) = alerts(db_session)
    row.status, row.attempts = "sent", 1
    db_session.commit()
    login(shop)
    closed = shop.post(
        f"/v1/admin/payments/{payment_id}/review", json={"action": "close_review", "reason": "Handled"}
    )
    assert closed.status_code == 200, closed.text
    fake_provider.set_payment("mp-1", "charged_back", payment_id, "2000.00")
    deliver(shop, "mp-1")
    (row,) = alerts(db_session)
    assert (row.status, row.attempts, row.payload["reason"]) == ("pending", 0, "CHARGEBACK")


def test_the_email_names_the_purchase_without_data_of_the_buyer(
    shop, db_session, on_sale_event, fake_provider, alerts_on
):
    from contextlib import nullcontext

    payment_id = late(shop, db_session, on_sale_event, fake_provider)
    sender = RecordingSender()
    send_pending(lambda: nullcontext(db_session), alerts_on, sender)
    (message,) = sender.messages
    assert message["To"] == OWNER
    text = message.as_string() + message.get_body(("plain",)).get_content()
    assert str(payment_id) in text and "https://shop.test.invalid/admin" in text
    assert on_sale_event.name in text
    for value in ("ana@example.com", "Ana", "2000"):
        assert value not in text


def test_an_email_that_can_never_be_delivered_is_logged(
    shop, db_session, on_sale_event, fake_provider, alerts_on, caplog
):
    from contextlib import nullcontext

    from src.services.outbox import PermanentEmailError

    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    deliver(shop, "mp-1")

    class Refusing:
        def send(self, message) -> None:
            raise PermanentEmailError("RECIPIENT_REFUSED")

    with caplog.at_level(logging.ERROR):
        send_pending(lambda: nullcontext(db_session), alerts_on, Refusing())
    assert str(payment_id) in caplog.text and "RECIPIENT_REFUSED" in caplog.text
    assert "ana@example.com" not in caplog.text


@pytest.mark.parametrize(("value", "expected"), [("", None), ("  ", None), (OWNER, OWNER)])
def test_alert_email_is_optional(monkeypatch, value, expected):
    monkeypatch.setenv("ALERT_EMAIL", value)
    assert load_settings(env_file=None).ALERT_EMAIL == expected


def test_a_malformed_alert_email_is_refused_without_showing_it(monkeypatch):
    monkeypatch.setenv("ALERT_EMAIL", "not-an-email")
    with pytest.raises(ConfigurationError) as error:
        load_settings(env_file=None)
    assert "ALERT_EMAIL" in str(error.value) and "not-an-email" not in str(error.value)
