"""Public event detail (T026, T019; contracts.md §2.2; FR-122, SC-001, SC-023, FR-014, FR-022)."""

from __future__ import annotations

from datetime import UTC, date, datetime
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
    "occurrence_status",
    "sale_starts_at",
    "sale_ends_at",
    "hero_image_url",
    "theme",
    "terms_text",
    "refund_requests_open",
}

SUMMARY_FIELDS = {
    "slug",
    "name",
    "short_description",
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
    "occurrence_status",
    "sale_starts_at",
    "sale_ends_at",
    "hero_image_url",
    "refund_requests_open",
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

def test_public_listing_returns_only_published_events_with_public_fields(client, db_session):
    _add(
        db_session,
        slug="listed-event",
        is_published=True,
        sales_status="on_sale",
        capacity=30,
        reserved_quantity=2,
        sold_quantity=3,
        price=Decimal("1500.00"),
        description="Should not appear in the listing",
    )
    _add(db_session, slug="draft-event", price=Decimal("999.00"))

    response = client.get("/v1/events")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert set(item) == SUMMARY_FIELDS
    assert item["slug"] == "listed-event"
    assert item["price"] == "1500.00"
    assert item["available"] == 25
    assert "description" not in item
    assert "999" not in response.text


def test_public_listing_filters_by_sales_status(client, db_session):
    _add(db_session, slug="open-one", is_published=True, sales_status="on_sale")
    _add(db_session, slug="paused-one", is_published=True, sales_status="paused")

    on_sale = client.get("/v1/events", params={"sales_status": "on_sale"}).json()
    paused = client.get("/v1/events", params={"sales_status": "paused"}).json()

    assert [item["slug"] for item in on_sale["items"]] == ["open-one"]
    assert on_sale["total"] == 1
    assert [item["slug"] for item in paused["items"]] == ["paused-one"]
    assert paused["total"] == 1


def test_public_listing_orders_by_date_and_paginates(client, db_session):
    _add(db_session, slug="third", is_published=True, event_date=date(2030, 3, 1))
    _add(db_session, slug="first", is_published=True, event_date=date(2030, 1, 1))
    _add(db_session, slug="second", is_published=True, event_date=date(2030, 2, 1))

    page = client.get("/v1/events", params={"limit": 1, "offset": 1}).json()

    assert page["total"] == 3
    assert page["limit"] == 1
    assert page["offset"] == 1
    assert [item["slug"] for item in page["items"]] == ["second"]


def test_public_listing_rejects_out_of_range_query_values(client):
    # contracts.md §1.2: framework validation errors are normalized to 400 BAD_REQUEST.
    for params in ({"limit": 0}, {"limit": 51}, {"offset": -1}, {"sales_status": "bogus"}):
        response = client.get("/v1/events", params=params)
        assert response.status_code == 400
        assert response.json()["code"] == "BAD_REQUEST"
