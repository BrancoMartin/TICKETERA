"""Routes that read the raw body must not run the blocking work on the event loop.

The purchase start and the webhook call Mercado Pago and PostgreSQL synchronously; on
the event loop, one slow answer of the provider would freeze every other request.
Every value here is TEST DATA.
"""

from __future__ import annotations

import asyncio

import pytest
from test_payment_flow import deliver, start


def _on_event_loop() -> bool:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return False
    return True


@pytest.fixture
def seen(fake_provider, monkeypatch) -> dict[str, bool]:
    calls: dict[str, bool] = {}

    def watch(name: str) -> None:
        original = getattr(fake_provider, name)

        def wrapper(*args, **kwargs):
            calls[name] = _on_event_loop()
            return original(*args, **kwargs)

        monkeypatch.setattr(fake_provider, name, wrapper)

    watch("create_preference")
    watch("get_payment")
    return calls


def test_purchase_and_webhook_leave_the_event_loop_free(shop, on_sale_event, fake_provider, seen):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-1").json() == {"status": "success"}
    assert seen == {"create_preference": False, "get_payment": False}
