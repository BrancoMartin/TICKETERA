"""Public event detail (T026, T019; contracts.md §2.2; FR-122, SC-001, SC-023, FR-014, FR-022)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from factories import make_event
from sqlalchemy import select

from src.models import Event
from src.services.catalog import available_quantity, get_admin_event, get_public_event

PUBLIC_FIELDS = {
    "slug",
    "name",
    "short_description",
    "description",
    "event_date",
    "start_time",
    "timezone",
    "venue",
    "price",
    "currency",
    "available",
    "sold_out",
    "max_tickets_per_purchase",
    "sales_status",
    "sale_starts_at",
    "sale_ends_at",
    "hero_image_url",
    "theme",
    "terms_text",
}


def _add(db, **overrides) -> Event:
    event = make_event(**overrides)
    db.add(event)
    db.flush()
    return event


def test_draft_event_is_not_found_and_leaks_nothing(client, db_session):
    _add(db_session, slug="secret-draft", price=Decimal("777.00"))

    draft = client.get("/v1/events/secret-draft")
    missing = client.get("/v1/events/never-existed")

    assert draft.status_code == missing.status_code == 404
    assert draft.json() == missing.json() == {"error": "Resource not found", "code": "NOT_FOUND"}
    assert "777" not in draft.text


def test_published_event_detail_exposes_only_public_fields(client, db_session):
    _add(
        db_session,
        slug="public-event",
        is_published=True,
        sales_status="on_sale",
        capacity=50,
        reserved_quantity=3,
        sold_quantity=7,
        price=Decimal("1000.00"),
        venue_address="Synthetic Street 123",
        city="Test City",
        description="Synthetic description",
        terms_text="Synthetic terms",
        theme_config={"primary_color": "#112233", "internal_note": "never public"},
        validation_enabled=True,
        sale_starts_at=datetime(2029, 12, 1, 3, 0, tzinfo=UTC),
    )

    response = client.get("/v1/events/public-event")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == PUBLIC_FIELDS
    assert body["price"] == "1000.00"
    assert body["currency"] == "ARS"
    assert body["available"] == 40
    assert body["sold_out"] is False
    assert body["venue"] == {"name": "Test Venue", "address": "Synthetic Street 123", "city": "Test City"}
    assert body["event_date"] == "2030-01-15"
    assert body["start_time"] == "20:00:00"
    assert body["sale_starts_at"] == "2029-12-01T03:00:00Z"
    assert body["theme"] == {"primary_color": "#112233"}
    assert body["sales_status"] == "on_sale"


def test_zero_availability_is_presented_as_sold_out(client, db_session):
    _add(db_session, slug="full-event", is_published=True, sales_status="on_sale", capacity=5, sold_quantity=5)

    body = client.get("/v1/events/full-event").json()

    assert (body["available"], body["sold_out"]) == (0, True)


def test_catalog_service_hides_unpublished_events_from_public_reads(db_session):
    draft = _add(db_session, slug="hidden")

    assert get_admin_event(db_session, "hidden").id == draft.id
    try:
        get_public_event(db_session, "hidden")
    except Exception as exc:  # ApiError
        assert getattr(exc, "code", None) == "NOT_FOUND"
    else:  # pragma: no cover - failure path
        raise AssertionError("draft event was publicly readable")


def test_available_quantity_is_capacity_minus_reserved_minus_sold():
    assert available_quantity(make_event(capacity=10, reserved_quantity=2, sold_quantity=3)) == 5
    assert available_quantity(make_event(capacity=None)) is None


def test_admin_changes_are_reflected_publicly_without_code_changes(admin, db_session):
    """SC-001: name, price, date, capacity and venue edits reach the public API."""
    created = admin.post(
        "/v1/admin/events",
        json={
            "slug": "live-config",
            "reason": "create",
            "name": "Synthetic Name",
            "venue_name": "Synthetic Venue",
            "event_date": "2030-02-01",
            "start_time": "21:00:00",
            "capacity": 10,
            "price": "500.00",
        },
    ).json()
    published = admin.post(
        "/v1/admin/events/live-config/publish",
        json={"reason": "go"},
        headers={"If-Match": str(created["version"])},
    ).json()

    patched = admin.patch(
        "/v1/admin/events/live-config",
        json={
            "name": "Renamed Synthetic",
            "price": "750.00",
            "event_date": "2030-03-01",
            "capacity": 20,
            "venue_name": "Other Venue",
            "reason": "owner update",
        },
        headers={"If-Match": str(published["version"])},
    )
    opened = admin.post(
        "/v1/admin/events/live-config/sales", json={"action": "open", "reason": "open"}
    )
    public = admin.get("/v1/events/live-config").json()

    assert patched.status_code == 200, patched.text
    assert opened.status_code == 200
    assert public["name"] == "Renamed Synthetic"
    assert public["price"] == "750.00"
    assert public["event_date"] == "2030-03-01"
    assert public["available"] == 20
    assert public["venue"]["name"] == "Other Venue"
    assert public["sales_status"] == "on_sale"
    assert db_session.scalar(select(Event.version).where(Event.slug == "live-config")) == 4
