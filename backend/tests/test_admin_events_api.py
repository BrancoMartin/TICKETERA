"""Administrative events API (T024, contracts.md §7.1-§7.5, §7.7, §7.8; SC-001, SC-002,
SC-005, SC-015; FR-002..FR-005, FR-008, FR-009, FR-013, FR-023, FR-112)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from conftest import ADMIN_TEST_USER
from factories import make_event, make_payment, make_ticket
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from src.api.errors import ApiError
from src.models import Event, EventAuditLog, Ticket
from src.services.capacity import reserve_capacity
from src.services.event_admin import guarded_event_update

COMPLETE = {
    "name": "Synthetic Test Event",
    "venue_name": "Test Venue",
    "event_date": "2030-01-15",
    "start_time": "20:00:00",
    "capacity": 100,
    "price": "1000.00",
}


def _audits(db: Session, event_id, action: str | None = None) -> list[EventAuditLog]:
    query = select(EventAuditLog).where(EventAuditLog.event_id == event_id)
    if action:
        query = query.where(EventAuditLog.action == action)
    return db.scalars(query.order_by(EventAuditLog.created_at, EventAuditLog.id)).all()


def _event(db: Session, slug: str) -> Event:
    db.expire_all()
    return db.scalars(select(Event).where(Event.slug == slug)).one()


def _create(admin, slug="synthetic-event", **fields):
    response = admin.post("/v1/admin/events", json={"slug": slug, "reason": "create", **fields})
    assert response.status_code == 201, response.text
    return response.json()


def _patch(admin, slug, version, body):
    return admin.patch(f"/v1/admin/events/{slug}", json=body, headers={"If-Match": str(version)})


def _publish(admin, slug, version, reason="publish"):
    return admin.post(
        f"/v1/admin/events/{slug}/publish", json={"reason": reason}, headers={"If-Match": str(version)}
    )


def _sales(admin, slug, action, **extra):
    return admin.post(
        f"/v1/admin/events/{slug}/sales", json={"action": action, "reason": "ops", **extra}
    )


def _published(admin, slug="synthetic-event", **fields) -> dict:
    created = _create(admin, slug, **{**COMPLETE, **fields})
    response = _publish(admin, slug, created["version"])
    assert response.status_code == 200, response.text
    return response.json()


def _error(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["code"] == code
    return response.json()


# --- Authentication guard -----------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/v1/admin/events"),
        ("post", "/v1/admin/events"),
        ("get", "/v1/admin/events/any"),
        ("patch", "/v1/admin/events/any"),
        ("post", "/v1/admin/events/any/publish"),
        ("post", "/v1/admin/events/any/unpublish"),
        ("post", "/v1/admin/events/any/sales"),
        ("post", "/v1/admin/events/any/validation"),
        ("get", "/v1/admin/events/any/audit"),
        ("get", "/v1/admin/events/any/capacity"),
    ],
)
def test_every_admin_route_requires_a_session(admin_client, method, path):
    response = getattr(admin_client, method)(path)

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


# --- Create and read (FR-001, FR-005) ----------------------------------------------


def test_create_draft_event_without_commercial_data(admin, db_session):
    body = _create(admin, "evento-inicial")

    assert body["slug"] == "evento-inicial"
    for field in ("name", "event_date", "start_time", "venue_name", "capacity", "price"):
        assert body[field] is None
    assert body["sales_status"] == "draft"
    assert body["is_published"] is False
    assert body["validation_enabled"] is False
    assert body["max_tickets_per_purchase"] == 5
    assert body["currency"] == "ARS"
    assert body["timezone"] == "America/Argentina/Buenos_Aires"
    assert body["version"] == 1
    assert body["available"] is None
    assert body["created_at"].endswith("Z")
    [audit] = _audits(db_session, _event(db_session, "evento-inicial").id)
    assert (audit.action, audit.actor_label, audit.reason) == ("event.create", ADMIN_TEST_USER, "create")
    assert audit.before is None
    assert audit.after["slug"] == "evento-inicial"


def test_create_requires_reason(admin, db_session):
    response = admin.post("/v1/admin/events", json={"slug": "no-reason"})

    _error(response, 400, "MISSING_REASON")
    assert db_session.scalars(select(Event).where(Event.slug == "no-reason")).first() is None


@pytest.mark.parametrize("slug", ["Upper-Case", "with space", "trailing-", "", "a" * 81])
def test_create_rejects_invalid_slug(admin, slug):
    response = admin.post("/v1/admin/events", json={"slug": slug, "reason": "create"})

    _error(response, 422, "INVALID_EVENT_DATA")


def test_create_rejects_duplicate_slug(admin):
    _create(admin, "taken")

    response = admin.post("/v1/admin/events", json={"slug": "taken", "reason": "again"})

    body = _error(response, 422, "INVALID_EVENT_DATA")
    assert body["details"] == {"field": "slug", "reason": "SLUG_TAKEN"}


def test_list_and_get_include_drafts(admin):
    _create(admin, "draft-one")

    listing = admin.get("/v1/admin/events")
    detail = admin.get("/v1/admin/events/draft-one")

    assert listing.status_code == 200
    assert [item["slug"] for item in listing.json()["items"]] == ["draft-one"]
    assert listing.json()["total"] == 1
    assert detail.status_code == 200
    assert detail.json()["reserved_quantity"] == 0
    assert detail.json()["sold_quantity"] == 0


def test_get_unknown_event_is_not_found(admin):
    _error(admin.get("/v1/admin/events/does-not-exist"), 404, "NOT_FOUND")


# --- PATCH (§7.2) ------------------------------------------------------------------


def test_patch_updates_fields_increments_version_and_audits(admin, db_session):
    created = _create(admin)

    response = _patch(admin, "synthetic-event", 1, {**COMPLETE, "reason": "owner confirmed data"})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["version"] == 2
    assert body["name"] == "Synthetic Test Event"
    assert body["price"] == "1000.00"
    assert body["event_date"] == "2030-01-15"
    assert body["start_time"] == "20:00:00"
    event_id = _event(db_session, "synthetic-event").id
    [update_audit] = _audits(db_session, event_id, "event.update")
    assert update_audit.reason == "owner confirmed data"
    assert update_audit.actor_label == ADMIN_TEST_USER
    assert update_audit.before["name"] is None
    assert update_audit.after["name"] == "Synthetic Test Event"
    assert update_audit.after["price"] == "1000.00"
    assert "capacity" not in update_audit.after
    [capacity_audit] = _audits(db_session, event_id, "event.capacity")
    assert (capacity_audit.before, capacity_audit.after) == ({"capacity": None}, {"capacity": 100})
    assert created["version"] == 1


def test_patch_without_if_match_is_bad_request(admin):
    _create(admin)

    response = admin.patch("/v1/admin/events/synthetic-event", json={"name": "x", "reason": "r"})

    _error(response, 400, "BAD_REQUEST")


def test_patch_with_stale_version_is_conflict_and_changes_nothing(admin, db_session):
    _create(admin)
    assert _patch(admin, "synthetic-event", 1, {"name": "First", "reason": "r"}).status_code == 200

    response = _patch(admin, "synthetic-event", 1, {"name": "Second", "reason": "r"})

    body = _error(response, 409, "VERSION_CONFLICT")
    assert body["details"] == {"current_version": 2}
    event = _event(db_session, "synthetic-event")
    assert (event.name, event.version) == ("First", 2)
    assert len(_audits(db_session, event.id, "event.update")) == 1


def test_patch_without_reason_is_missing_reason(admin, db_session):
    _create(admin)

    _error(_patch(admin, "synthetic-event", 1, {"name": "x"}), 400, "MISSING_REASON")
    assert _event(db_session, "synthetic-event").version == 1


@pytest.mark.parametrize("reason", ["", "   ", "r" * 256])
def test_patch_with_invalid_reason_is_rejected(admin, reason):
    _create(admin)

    _error(_patch(admin, "synthetic-event", 1, {"name": "x", "reason": reason}), 400, "INVALID_REASON")


@pytest.mark.parametrize(
    "field", ["reserved_quantity", "sold_quantity", "sales_status", "is_published", "validation_enabled"]
)
def test_patch_cannot_modify_fields_with_own_endpoints(admin, field):
    _create(admin)

    response = _patch(admin, "synthetic-event", 1, {field: 1, "reason": "r"})

    _error(response, 400, "BAD_REQUEST")


def test_patch_cannot_change_currency(admin):
    _create(admin)

    body = _error(
        _patch(admin, "synthetic-event", 1, {"currency": "USD", "reason": "r"}), 422, "INVALID_EVENT_DATA"
    )
    assert body["details"]["field"] == "currency"


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"price": "0.00"}, "price"),
        ({"price": "-1.00"}, "price"),
        ({"capacity": 0}, "capacity"),
        ({"max_tickets_per_purchase": 21}, "max_tickets_per_purchase"),
        ({"max_tickets_per_purchase": 0}, "max_tickets_per_purchase"),
        ({"timezone": "Mars/Olympus"}, "timezone"),
        ({"name": "  "}, "name"),
        ({"slug": "Bad Slug"}, "slug"),
        ({"theme_config": {"script": "alert(1)"}}, "theme_config"),
        ({"theme_config": {"primary_color": "red"}}, "theme_config"),
        (
            {"sale_starts_at": "2030-01-02T00:00:00Z", "sale_ends_at": "2030-01-01T00:00:00Z"},
            "sale_ends_at",
        ),
        ({"sale_starts_at": "2030-01-02T00:00:00"}, "sale_starts_at"),
    ],
)
def test_patch_rejects_invalid_values(admin, db_session, body, field):
    _create(admin)

    response = _patch(admin, "synthetic-event", 1, {**body, "reason": "r"})

    error = _error(response, 422, "INVALID_EVENT_DATA")
    assert error["details"]["field"] == field
    assert _event(db_session, "synthetic-event").version == 1


def test_patch_rejects_float_price(admin):
    _create(admin)

    _error(_patch(admin, "synthetic-event", 1, {"price": 10.5, "reason": "r"}), 400, "BAD_REQUEST")


def test_patch_with_no_editable_field_is_bad_request(admin):
    _create(admin)

    _error(_patch(admin, "synthetic-event", 1, {"reason": "r"}), 400, "BAD_REQUEST")


def test_published_event_cannot_lose_required_data(admin, db_session):
    published = _published(admin)

    response = _patch(admin, "synthetic-event", published["version"], {"name": None, "reason": "r"})

    body = _error(response, 422, "INVALID_EVENT_DATA")
    assert body["details"] == {"field": "name", "reason": "REQUIRED_WHEN_PUBLISHED"}
    assert _event(db_session, "synthetic-event").name == "Synthetic Test Event"


def test_slug_change_is_unique_and_audited(admin, db_session):
    _create(admin, "other-event")
    _create(admin, "old-slug")

    taken = _patch(admin, "old-slug", 1, {"slug": "other-event", "reason": "rename"})
    renamed = _patch(admin, "old-slug", 1, {"slug": "new-slug", "reason": "rename"})

    _error(taken, 422, "INVALID_EVENT_DATA")
    assert renamed.status_code == 200
    assert renamed.json()["slug"] == "new-slug"
    [audit] = _audits(db_session, _event(db_session, "new-slug").id, "event.update")
    assert (audit.before, audit.after) == ({"slug": "old-slug"}, {"slug": "new-slug"})
    _error(admin.get("/v1/admin/events/old-slug"), 404, "NOT_FOUND")


# --- Capacity (SC-005, FR-013, invariant 15) ---------------------------------------


def test_capacity_below_committed_is_rejected_without_changes(admin, db_session):
    published = _published(admin, capacity=10)
    assert _sales(admin, "synthetic-event", "open").status_code == 200
    event = _event(db_session, "synthetic-event")
    reserve_capacity(db_session, event.id, 3)
    db_session.execute(update(Event).where(Event.id == event.id).values(sold_quantity=4))
    version = _event(db_session, "synthetic-event").version

    response = _patch(admin, "synthetic-event", version, {"capacity": 6, "reason": "shrink"})

    body = _error(response, 409, "CAPACITY_BELOW_COMMITTED")
    assert body["details"] == {"capacity": 6, "committed": 7}
    event = _event(db_session, "synthetic-event")
    assert (event.capacity, event.reserved_quantity, event.sold_quantity) == (10, 3, 4)
    assert event.version == version
    assert _audits(db_session, event.id, "event.capacity") == []
    assert published["capacity"] == 10


def test_capacity_equal_to_committed_is_allowed_and_audited(admin, db_session):
    _published(admin, capacity=10)
    _sales(admin, "synthetic-event", "open")
    event = _event(db_session, "synthetic-event")
    reserve_capacity(db_session, event.id, 3)

    response = _patch(admin, "synthetic-event", event.version, {"capacity": 3, "reason": "venue change"})

    assert response.status_code == 200, response.text
    assert response.json()["capacity"] == 3
    assert response.json()["available"] == 0
    audit = _audits(db_session, event.id, "event.capacity")[-1]
    assert (audit.before, audit.after, audit.reason) == ({"capacity": 10}, {"capacity": 3}, "venue change")


def test_concurrent_constraint_violation_maps_to_capacity_below_committed(db_session):
    event = make_event(capacity=5, reserved_quantity=2, sold_quantity=2)
    db_session.add(event)
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        guarded_event_update(
            db_session, update(Event).where(Event.id == event.id).values(capacity=3)
        )

    assert (exc.value.status, exc.value.code) == (409, "CAPACITY_BELOW_COMMITTED")
    db_session.expire_all()
    assert db_session.scalar(select(Event.capacity).where(Event.id == event.id)) == 5


# --- Publish / unpublish (§7.3, FR-003, FR-004, SC-002) ----------------------------


def test_publish_with_missing_data_lists_missing_fields(admin, db_session):
    _create(admin, name="Only Name")

    response = _publish(admin, "synthetic-event", 1)

    body = _error(response, 422, "MISSING_EVENT_DATA")
    assert body["details"] == {
        "missing": ["venue_name", "event_date", "start_time", "capacity", "price"]
    }
    event = _event(db_session, "synthetic-event")
    assert (event.is_published, event.version) == (False, 1)


def test_publish_does_not_open_sales(admin, db_session):
    created = _create(admin, **COMPLETE)

    response = _publish(admin, "synthetic-event", created["version"], reason="go live")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["changed"] is True
    assert body["is_published"] is True
    assert body["sales_status"] == "draft"
    assert body["version"] == created["version"] + 1
    [audit] = _audits(db_session, _event(db_session, "synthetic-event").id, "event.publish")
    assert (audit.before, audit.after, audit.reason) == (
        {"is_published": False},
        {"is_published": True},
        "go live",
    )


def test_publish_again_is_idempotent(admin, db_session):
    published = _published(admin)

    response = _publish(admin, "synthetic-event", published["version"])

    assert response.status_code == 200
    assert response.json()["changed"] is False
    assert response.json()["version"] == published["version"]
    assert len(_audits(db_session, _event(db_session, "synthetic-event").id, "event.publish")) == 1


def test_second_event_can_be_published_alongside_the_first(admin, db_session):
    _published(admin, "first-event")
    created = _create(admin, "second-event", **COMPLETE)

    response = _publish(admin, "second-event", created["version"])

    assert response.status_code == 200
    assert response.json()["is_published"] is True
    assert _event(db_session, "first-event").is_published is True
    assert _event(db_session, "second-event").is_published is True


def test_publish_requires_if_match_and_reason(admin):
    created = _create(admin, **COMPLETE)

    no_header = admin.post("/v1/admin/events/synthetic-event/publish", json={"reason": "r"})
    stale = _publish(admin, "synthetic-event", created["version"] + 5)
    no_reason = admin.post(
        "/v1/admin/events/synthetic-event/publish", json={}, headers={"If-Match": "1"}
    )

    _error(no_header, 400, "BAD_REQUEST")
    _error(stale, 409, "VERSION_CONFLICT")
    _error(no_reason, 400, "MISSING_REASON")


def test_unpublish_draft_event(admin, db_session):
    published = _published(admin)

    response = admin.post(
        "/v1/admin/events/synthetic-event/unpublish",
        json={"reason": "hide"},
        headers={"If-Match": str(published["version"])},
    )

    assert response.status_code == 200, response.text
    assert response.json()["is_published"] is False
    assert response.json()["version"] == published["version"] + 1
    assert len(_audits(db_session, _event(db_session, "synthetic-event").id, "event.unpublish")) == 1


@pytest.mark.parametrize(
    ("action", "fields"),
    [("open", {}), ("schedule", {"sale_starts_at": "2099-01-01T00:00:00Z"})],
)
def test_unpublish_with_active_sales_status_is_conflict(admin, db_session, action, fields):
    _published(admin, **fields)
    assert _sales(admin, "synthetic-event", action).status_code == 200
    version = _event(db_session, "synthetic-event").version

    response = admin.post(
        "/v1/admin/events/synthetic-event/unpublish",
        json={"reason": "hide"},
        headers={"If-Match": str(version)},
    )

    _error(response, 409, "SALES_STATUS_CONFLICT")
    assert _event(db_session, "synthetic-event").is_published is True


# --- Sales transitions (§7.4, FR-003, FR-023) --------------------------------------


def test_open_pause_resume_close_transitions(admin, db_session):
    published = _published(admin)
    versions = [published["version"]]

    for action, expected in [
        ("open", "on_sale"),
        ("pause", "paused"),
        ("resume", "on_sale"),
        ("close", "closed"),
    ]:
        response = _sales(admin, "synthetic-event", action)
        assert response.status_code == 200, response.text
        assert response.json()["sales_status"] == expected
        assert response.json()["changed"] is True
        versions.append(response.json()["version"])

    assert versions == list(range(versions[0], versions[0] + 5))
    audits = _audits(db_session, _event(db_session, "synthetic-event").id, "event.sales")
    assert [(a.before, a.after) for a in audits] == [
        ({"sales_status": "draft"}, {"sales_status": "on_sale"}),
        ({"sales_status": "on_sale"}, {"sales_status": "paused"}),
        ({"sales_status": "paused"}, {"sales_status": "on_sale"}),
        ({"sales_status": "on_sale"}, {"sales_status": "closed"}),
    ]


def test_repeating_an_applied_action_is_idempotent(admin, db_session):
    _published(admin)
    first = _sales(admin, "synthetic-event", "open")

    second = _sales(admin, "synthetic-event", "open")

    assert second.status_code == 200
    assert second.json()["changed"] is False
    assert second.json()["version"] == first.json()["version"]
    assert len(_audits(db_session, _event(db_session, "synthetic-event").id, "event.sales")) == 1


def test_disallowed_transition_is_conflict(admin):
    _published(admin)

    body = _error(_sales(admin, "synthetic-event", "pause"), 409, "SALES_STATUS_CONFLICT")
    assert body["details"] == {"sales_status": "draft", "action": "pause"}


def test_opening_sales_requires_a_published_event(admin, db_session):
    """SC-002 / FR-004: an unpublished draft cannot be put on sale."""
    _create(admin)

    _error(_sales(admin, "synthetic-event", "open"), 409, "SALES_STATUS_CONFLICT")
    assert _event(db_session, "synthetic-event").sales_status == "draft"


def test_schedule_requires_sale_start(admin):
    _published(admin)

    body = _error(_sales(admin, "synthetic-event", "schedule"), 422, "MISSING_EVENT_DATA")
    assert body["details"] == {"missing": ["sale_starts_at"]}


def test_open_outside_the_sale_window_is_conflict(admin):
    past_start = (datetime.now(UTC) - timedelta(days=2)).isoformat().replace("+00:00", "Z")
    past_end = (datetime.now(UTC) - timedelta(days=1)).isoformat().replace("+00:00", "Z")
    _published(admin, sale_starts_at=past_start, sale_ends_at=past_end)

    body = _error(_sales(admin, "synthetic-event", "open"), 409, "SALES_STATUS_CONFLICT")
    assert body["details"]["reason"] == "SALE_ENDED"


def test_sales_action_requires_reason_and_known_action(admin):
    _published(admin)

    no_reason = admin.post("/v1/admin/events/synthetic-event/sales", json={"action": "open"})
    unknown = _sales(admin, "synthetic-event", "sold_out")

    _error(no_reason, 400, "MISSING_REASON")
    _error(unknown, 400, "BAD_REQUEST")


def test_cancel_requires_confirmation(admin, db_session):
    _published(admin)

    _error(_sales(admin, "synthetic-event", "cancel"), 400, "BAD_REQUEST")
    assert _event(db_session, "synthetic-event").sales_status == "draft"


def test_cancel_stops_sales_but_keeps_tickets_and_capacity(admin, db_session):
    _published(admin)
    _sales(admin, "synthetic-event", "open")
    event = _event(db_session, "synthetic-event")
    reserve_capacity(db_session, event.id, 1)
    db_session.execute(update(Event).where(Event.id == event.id).values(sold_quantity=2))
    payment = make_payment(event, quantity=2, status="approved", reservation_status="converted")
    db_session.add(payment)
    db_session.flush()
    db_session.add_all([make_ticket(payment), make_ticket(payment, ticket_sequence=2)])
    db_session.flush()

    response = _sales(admin, "synthetic-event", "cancel", confirm=True)

    assert response.status_code == 200, response.text
    assert response.json()["sales_status"] == "cancelled"
    event = _event(db_session, "synthetic-event")
    assert (event.reserved_quantity, event.sold_quantity) == (1, 2)
    statuses = db_session.scalars(select(Ticket.status).where(Ticket.event_id == event.id)).all()
    assert statuses == ["active", "active"]


def test_sales_with_stale_if_match_is_conflict(admin):
    published = _published(admin)

    response = admin.post(
        "/v1/admin/events/synthetic-event/sales",
        json={"action": "open", "reason": "r"},
        headers={"If-Match": str(published["version"] - 1)},
    )

    _error(response, 409, "VERSION_CONFLICT")


# --- Validation flag (§7.5) ----------------------------------------------------------


def test_validation_flag_is_independent_and_audited(admin, db_session):
    created = _create(admin)

    enabled = admin.post(
        "/v1/admin/events/synthetic-event/validation", json={"enabled": True, "reason": "doors"}
    )
    again = admin.post(
        "/v1/admin/events/synthetic-event/validation", json={"enabled": True, "reason": "doors"}
    )

    assert enabled.status_code == 200, enabled.text
    assert enabled.json()["validation_enabled"] is True
    assert enabled.json()["sales_status"] == "draft"
    assert enabled.json()["version"] == created["version"] + 1
    assert again.json()["changed"] is False
    [audit] = _audits(db_session, _event(db_session, "synthetic-event").id, "event.validation")
    assert (audit.before, audit.after, audit.reason) == (
        {"validation_enabled": False},
        {"validation_enabled": True},
        "doors",
    )


def test_validation_requires_reason(admin):
    _create(admin)

    response = admin.post("/v1/admin/events/synthetic-event/validation", json={"enabled": True})

    _error(response, 400, "MISSING_REASON")


# --- Audit listing (§7.7, SC-015) ----------------------------------------------------


def test_audit_listing_is_paginated_and_filterable(admin):
    _create(admin)
    _patch(admin, "synthetic-event", 1, {"name": "A", "reason": "first"})
    _patch(admin, "synthetic-event", 2, {"name": "B", "reason": "second"})

    page = admin.get("/v1/admin/events/synthetic-event/audit", params={"limit": 2})
    filtered = admin.get(
        "/v1/admin/events/synthetic-event/audit", params={"action": "event.update"}
    )

    assert page.status_code == 200
    assert page.json()["total"] == 3
    assert page.json()["limit"] == 2
    assert page.json()["offset"] == 0
    assert len(page.json()["items"]) == 2
    item = page.json()["items"][0]
    assert set(item) == {"id", "actor_label", "action", "before", "after", "reason", "created_at"}
    assert item["created_at"].endswith("Z")
    assert [i["reason"] for i in filtered.json()["items"]] == ["second", "first"]
    assert filtered.json()["items"][0]["before"] == {"name": "A"}
    assert filtered.json()["items"][0]["after"] == {"name": "B"}


def test_audit_listing_rejects_invalid_pagination(admin):
    _create(admin)

    _error(admin.get("/v1/admin/events/synthetic-event/audit", params={"limit": 0}), 400, "BAD_REQUEST")


# --- Capacity report (§7.8) ----------------------------------------------------------


def test_capacity_report_matches_reconciliation(admin, db_session):
    _published(admin, capacity=20)
    _sales(admin, "synthetic-event", "open")
    event = _event(db_session, "synthetic-event")
    reserve_capacity(db_session, event.id, 3)
    db_session.add(make_payment(event, quantity=3))
    db_session.execute(update(Event).where(Event.id == event.id).values(sold_quantity=2))
    sold = make_payment(
        event, quantity=2, status="approved", reservation_status="converted",
        review_required=True, review_reason="DUPLICATE_CHARGE",
    )
    db_session.add(sold)
    db_session.flush()
    db_session.add_all([make_ticket(sold), make_ticket(sold, ticket_sequence=2)])
    db_session.flush()

    response = admin.get("/v1/admin/events/synthetic-event/capacity")

    assert response.status_code == 200
    assert response.json() == {
        "capacity": 20,
        "reserved_quantity": 3,
        "sold_quantity": 2,
        "available": 15,
        "held_units": 3,
        "sold_units": 2,
        "open_reviews": 1,
        "used_quantity": 0,
        "consistent": True,
    }


def test_capacity_report_flags_counter_drift(admin, db_session):
    _published(admin, capacity=20)
    event = _event(db_session, "synthetic-event")
    db_session.execute(text("UPDATE events SET reserved_quantity = 4 WHERE id = :id"), {"id": event.id})

    body = admin.get("/v1/admin/events/synthetic-event/capacity").json()

    assert (body["reserved_quantity"], body["held_units"], body["consistent"]) == (4, 0, False)


# --- Promotions do not exist (§7.6) ---------------------------------------------------


def test_promotion_routes_do_not_exist(admin):
    _create(admin)

    _error(admin.get("/v1/admin/events/synthetic-event/promotions"), 404, "NOT_FOUND")


def test_admin_responses_are_not_cacheable(admin):
    response = admin.get("/v1/admin/events")

    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_decimal_price_round_trip(admin):
    created = _create(admin, price="1234.50")

    assert created["price"] == "1234.50"
    assert Decimal(created["price"]) == Decimal("1234.50")
