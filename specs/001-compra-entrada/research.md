# Research: Compra y emisión de entrada - Festival Wachín

## Context

Technical research to resolve the 15 ambiguity areas identified in the review. Every decision here must be consistent across spec.md, plan.md, data-model.md, contracts.md, and quickstart.md.

---

## R1. Capacity Strategy

**Problem**: Counting existing tickets is not sufficient because pending payments do not reserve capacity. Two concurrent purchases could both see 149 tickets, both succeed, and exceed 150.

**Decision**: Use a `reserved_quantity` field on the `events` table combined with `SELECT ... FOR UPDATE` row locking. Capacity is checked against `capacity - reserved_quantity`, not against ticket count.

**Pattern - when purchase starts**:

```sql
BEGIN;
SELECT capacity, reserved_quantity FROM events WHERE id = :event_id FOR UPDATE;
-- Application checks: if capacity - reserved_quantity >= quantity
UPDATE events SET reserved_quantity = reserved_quantity + :quantity WHERE id = :event_id;
INSERT INTO payments (...) VALUES (...);  -- status = pending
COMMIT;
```

**Pattern - when payment is approved (inside webhook transaction)**:

```sql
BEGIN;
-- Payment already updated to approved in same transaction
INSERT INTO tickets (...) VALUES (...);  -- quantity tickets
UPDATE events SET reserved_quantity = reserved_quantity - :quantity WHERE id = :event_id;
COMMIT;
```

**Pattern - when payment is rejected (inside webhook transaction)**:

```sql
BEGIN;
-- Payment already updated to rejected in same transaction
UPDATE events SET reserved_quantity = reserved_quantity - :quantity WHERE id = :event_id;
COMMIT;
```

**Invariant**: `reserved_quantity <= capacity` must always hold. The `SELECT ... FOR UPDATE` on the events row serializes all concurrent capacity checks, making this safe under any level of concurrency.

**Why**: This correctly handles the full lifecycle: reserve on purchase start, consume on approval, release on rejection. For an MVP with 150 tickets and 5 max per purchase, PostgreSQL row-level locking is sufficient.

**Not chosen**: Redis atomic counters (adds infrastructure complexity), database triggers (harder to maintain), distributed locks (overkill for single-server MVP), simple ticket counting (does not account for pending payments).

---

## R2. Event Model

**Problem**: The spec says "tablas" (plural) for Event but there is only one event. The plan says "puede ser tabla o constante". This is ambiguous.

**Decision**: Use a single `events` table with exactly one record. Not a constant, not a hardcoded value. A table.

**Why**: The Event is a real entity with real attributes (name, date, time, location, capacity, price). A table allows future flexibility (adding fields, admin edits) without code changes. Single record is fine.

**Ticket relationship**: Ticket has `event_id` FK → `events.id`. This is explicit, correct, and allows querying.

---

## R3. Ticket Duplicating Event Data

**Problem**: Ticket currently has `event_name`, `event_date`, `event_time`, `event_location`, `price` copied from Event. This creates redundancy and inconsistency risk.

**Decision**: Remove duplicated fields from Ticket. Ticket references `event_id` FK only. All event data is fetched via JOIN when needed.

**Why**: For a single-event MVP, duplication adds no value. If event details change (e.g., time update), all tickets automatically reflect the correct info via the FK join. If historical snapshots are needed later, that's a future enhancement.

---

## R4. Payment Model

**Problem**:

- `merchant_payment_id` is NOT available at payment creation time (it comes from Mercado Pago after processing).
- Payment 1:N Ticket relationship needs to be explicit.
- Redundant fields on Payment (event_name, event_date, etc.) should be removed.

**Decision**:

- `merchant_payment_id` is `NULL` initially, populated by webhook after Mercado Pago processes.
- Payment → Ticket is 1:N (one purchase generates up to 5 tickets).
- Remove all duplicated Event fields from Payment. Payment only stores purchase-specific data.
- `amount` on Payment is the total paid (quantity × event.price). No `unit_price` column needed: price is always fetched from the `events` table, which is the single source of truth for pricing.

**Payment fields**:

- `id` (UUID, PK)
- `buyer_name` (VARCHAR)
- `buyer_lastname` (VARCHAR)
- `buyer_email` (VARCHAR)
- `quantity` (INTEGER)
- `amount` (NUMERIC) — total paid (quantity × events.price)
- `status` (ENUM: pending, approved, rejected, refunded)
- `merchant_payment_id` (VARCHAR, nullable) — filled by webhook
- `idempotency_key` (UUID, unique, not null) — from Idempotency-Key header
- `expires_at` (TIMESTAMP, not null) — created_at + 15 minutes, used for lazy expiration of pending payments
- `created_at` (TIMESTAMP)
- `updated_at` (TIMESTAMP)

---

## R5. Webhook Flow

**Problem**: The current flow is: receive notification → validate → update → generate. Missing: consulting Mercado Pago API for real status.

**Decision**: Follow Mercado Pago best practice:

1. Receive webhook notification
2. Validate HMAC-SHA256 signature
3. Extract `external_reference` (= our payment_id)
4. **Consult Mercado Pago API** (`GET /payments/{merchant_payment_id}`) to get real status
5. Update our Payment record with real status and `merchant_payment_id`
6. If approved and no tickets exist → generate tickets
7. Send confirmation email
8. Return 200 OK

**Why**: Webhooks can be replayed, delayed, or forged. Consulting the API ensures we have the authoritative status. The API response includes the real `merchant_payment_id` which we store.

**Idempotency**: If Payment is already `approved` or `rejected`, return 200 OK without re-processing. Use a conditional UPDATE with `WHERE status = 'pending'` to atomically claim the payment. If 0 rows affected, payment was already processed → return 200 OK without re-generating tickets. If ticket generation fails after the UPDATE succeeds, the entire transaction rolls back, so the next webhook retry can attempt again safely.

**Expiration check**: When processing a webhook for a `pending` payment, check `expires_at`. If `NOW() > expires_at`, transition to `rejected` and release reservation in the same transaction. This handles: (a) webhooks arriving late for abandoned purchases, (b) MP preference creation failures that left the payment pending.

---

## R6. Idempotency

**Problem**: The same webhook could arrive multiple times. Without idempotency, tickets could be generated multiple times.

**Decision**: Use the Payment's `status` field as the idempotency guard, combined with a **transactional approach** that prevents partial failures:

- If Payment is `pending` → process normally inside a transaction
- If Payment is already `approved` → return 200 OK (tickets already generated)
- If Payment is already `rejected` → return 200 OK (no action)

**Transactional safety**: The payment update, ticket generation, and reservation adjustment MUST happen in the same database transaction:

```sql
BEGIN;
UPDATE payments SET status = 'approved', merchant_payment_id = :mp_id
WHERE id = :payment_id AND status = 'pending'
RETURNING id, quantity;
-- If RETURNING has a row:
--   1. INSERT N tickets
--   2. UPDATE events SET reserved_quantity = reserved_quantity - quantity
-- If RETURNING has 0 rows:
--   Payment already processed, do nothing
COMMIT;
```

**Failure recovery**: If the transaction fails (e.g., ticket generation error), the entire transaction rolls back. Payment remains `pending`, reservation is preserved, and the next webhook retry can attempt the full operation again. This prevents the scenario where payment is marked approved but tickets were never generated.

---

## R7. Access Token Mechanism

**Problem**: Multiple access mechanisms mentioned (access_token table, session, email link). Need ONE clear mechanism.

**Decision**: Single mechanism:

- Each Ticket has an `access_token` column (UUID, unique, not null)
- The access token is included in the email link: `https://festivalwachin.com/ticket/{access_token}`
- Opening this link shows the ticket (no login, no password)
- Viewing the ticket does NOT consume/expire the token
- Token never expires for MVP
- Token is not the same as `qr_token`

**No separate `access_tokens` table**. The column on Ticket is sufficient.

---

## R8. QR Token vs Access Token

**Problem**: Confusion between the token for viewing the ticket and the token for validating at the door.

**Decision**: Two distinct tokens per ticket:

- `access_token` (UUID): For web viewing. Included in email link. Does NOT change.
- `qr_token` (UUID): For QR validation at the door. Embedded in QR image. Changes status when used.

**QR image**: Generated from `qr_token`. The QR is a visual representation of the qr_token string.

**API separation**:

- `GET /tickets/{access_token}` — view ticket (uses access_token)
- `POST /tickets/{qr_token}/validate` — validate at door (uses qr_token)
- `GET /tickets/qr/{qr_token}.png` — QR image (uses qr_token)

---

## R9. Concurrent QR Validation

**Problem**: Two scanners could scan the same QR simultaneously, both seeing `active`, both succeeding.

**Decision**: Atomic PostgreSQL UPDATE with RETURNING:

```sql
UPDATE tickets SET status = 'used', used_at = NOW()
WHERE qr_token = :token AND status = 'active'
RETURNING id;
```

If `id` is returned → first scan wins, ticket is now `used`.
If 0 rows returned → second scan loses, ticket was already used.

**Why**: This is atomic at the database level. No application-level locking needed. The UPDATE + WHERE + RETURNING pattern is PostgreSQL's standard for this exact scenario.

---

## R10. Scanner Authentication

**Problem**: Scanner needs auth but "autenticación básica o token de administrador" is vague.

**Decision**: Single simple solution for MVP:

- Scanner requires a Bearer token in the `Authorization` header
- Token is a static secret stored in `SCANNER_SECRET` environment variable
- No user management, no RBAC, no login system
- The scanner web page prompts for the token once, stores in session/localStorage, sends with every request

**Why**: For a single scanner operated by the event organizer, a shared secret is sufficient. Adding user accounts, roles, and permissions is out of scope for this MVP.

---

## R11. Recovery by Email

**Problem**: The spec mentions "ingresa su email en el formulario de recuperación" which implies a recovery flow. This contradicts the simple "access via email link" design.

**Decision**: NO recovery by email for MVP. If a user loses their email link, they cannot access their ticket. This is acceptable for a small event with 150 attendees where the organizer can manually assist.

**Why**: Recovery by email requires: email validation, token generation, rate limiting, anti-abuse measures. This adds significant complexity for a rare edge case.

---

## R12. Scanner Web

**Problem**: Scanner needs to be defined. Mobile-first, web-based, no native app.

**Decision**:

- Scanner is a web page at `/admin/scanner`
- Mobile-first responsive design
- Uses device camera via `getUserMedia` API for QR scanning
- No native app, no install required
- Requires `SCANNER_SECRET` token to access
- Shows real-time scan results (green/red feedback)

---

## R13. Payment Creation Timing

**Problem**: When is the Payment record created? Before or after Mercado Pago redirect?

**Decision**: Payment is created BEFORE redirecting to Mercado Pago:

1. User fills form → POST /payments/start
2. Backend creates Payment record with `status = 'pending'`
3. Backend creates Mercado Pago preference
4. Backend returns `payment_url` to frontend
5. Frontend redirects user to Mercado Pago
6. Mercado Pago processes payment
7. Webhook arrives → Payment updated to `approved`/`rejected`

**Why**: Creating Payment first gives us the `payment_id` to use as `external_reference` in Mercado Pago. This links the Mercado Pago transaction back to our record.

---

## R14. Database Engine

**Problem**: No ambiguity here, but confirming scope.

**Decision**: PostgreSQL only. No Redis. No in-memory stores. All state in PostgreSQL.

**Why**: Single database simplifies deployment, monitoring, and backup. PostgreSQL handles concurrency well for this scale.

---

## R15. Email System

**Problem**: Email system needs to be defined for confirmation emails.

**Decision**:

- Use a simple SMTP-based email system
- Send confirmation email after payment is approved and tickets are generated
- Email contains: buyer name, event details, link to view ticket (`/ticket/{access_token}`)
- No email templates system needed for MVP — a single hardcoded template is fine
- Email failures should be logged but NOT block the payment flow (ticket generation is the priority)

**Why**: For 150 tickets, a simple SMTP sender is sufficient. No need for SendGrid, SES, or other services.

---

## R16. Payment Expiration

**Problem**: When a purchase starts, `reserved_quantity` is incremented and a Payment is created with status `pending`. If the buyer abandons the purchase (never completes Mercado Pago), the payment stays `pending` indefinitely, holding reserved capacity forever.

**Decision**: Add an `expires_at` timestamp to the Payment record (= `created_at` + 15 minutes). Use **lazy expiration**: check `expires_at` when the webhook arrives. If expired, transition to `rejected` and release reservation.

**Lazy expiration logic** (inside webhook transaction):

```sql
BEGIN;
UPDATE payments SET status = 'rejected'
WHERE id = :payment_id AND status = 'pending' AND NOW() > expires_at
RETURNING id, quantity;
-- If RETURNING has a row:
UPDATE events SET reserved_quantity = reserved_quantity - :quantity WHERE id = :event_id;
COMMIT;
```

**Why lazy**: No background jobs, no Redis, no cron. For an MVP with 150 tickets, evaluating expiration at webhook time is sufficient. If no webhook ever arrives, the reservation persists until the organizer manually intervenes or the event date passes. This is acceptable for a 150-person event with manual organizer oversight.

**Not chosen**: Background cleanup jobs (adds infrastructure complexity), Redis TTL (adds external dependency), aggressive client-side cleanup (unreliable).

---

## R17. Idempotency-Key for Payment Start

**Problem**: Client retries (network issues, double-click) could create duplicate Payments and duplicate reservations.

**Decision**: Use `Idempotency-Key` header (UUID v4 from frontend) + unique constraint on `payments.idempotency_key`.

**Behavior**:

- Same key + same payload → return existing Payment (reuse operation)
- Same key + different payload → return 409 Conflict (`IDEMPOTENCY_CONFLICT`)
- Database UNIQUE constraint prevents duplicate Payments at the storage level
- Safe for client retries: re-sending the same key returns the same result

**Why**: Simple, standard pattern. No external idempotency service needed. PostgreSQL unique constraint is the safety net.

---

## Summary of All Decisions

| Area                      | Decision                                                                                                          |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Capacity                  | PostgreSQL `reserved_quantity` on events + `SELECT ... FOR UPDATE`                                                |
| Event Model               | Single `events` table, one record                                                                                 |
| Ticket Duplicating Event  | Remove duplicates, use `event_id` FK only                                                                         |
| Payment Model             | `merchant_payment_id` nullable, 1:N Ticket, no Event duplication, no unit_price (computed from events.price)      |
| Webhook Flow              | Receive → validate → consult API → check expiration → update → generate → email                                   |
| Idempotency               | Payment status guard + conditional UPDATE + transactional webhook (payment + tickets + reservation in single TX)  |
| Access Token              | Column on Ticket, UUID, never expires, not consumed on view                                                       |
| QR Token                  | Separate from access_token, embedded in QR image                                                                  |
| Concurrent QR             | Atomic UPDATE ... WHERE status = 'active' RETURNING                                                               |
| Scanner Auth              | Bearer token from env var, no user management                                                                     |
| Recovery                  | None for MVP                                                                                                      |
| Scanner Web               | `/admin/scanner`, mobile-first, camera, Bearer token                                                              |
| Payment Timing            | Create before redirect, use as external_reference                                                                 |
| Database                  | PostgreSQL only                                                                                                   |
| Payment Start Idempotency | `Idempotency-Key` header + unique constraint (same key+same payload=reuse, same key+different payload=409)        |
| Payment Expiration        | `expires_at` = created_at + 15min, lazy check on webhook, reject expired pending payments and release reservation |
| Email                     | Simple SMTP, single template, non-blocking                                                                        |
