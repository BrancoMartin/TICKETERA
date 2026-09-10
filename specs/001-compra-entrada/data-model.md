# Data Model: Compra y emisión de entrada - Festival Wachín

## Overview

3 tables: `events`, `payments`, `tickets`. No access_tokens table (access_token is a column on Ticket).

---

## Entities

### Event

Represents the festival event. Single record in the table.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | UUID | NOT NULL | Primary key |
| `name` | VARCHAR(255) | NOT NULL | Event name (e.g., "Festival Wachín") |
| `date` | DATE | NOT NULL | Event date (e.g., 2026-11-07) |
| `time` | TIME | NOT NULL | Event time (e.g., 16:00) |
| `location` | VARCHAR(255) | NOT NULL | Venue (e.g., "Villa Amelia") |
| `capacity` | INTEGER | NOT NULL | Total tickets available (e.g., 150) |
| `reserved_quantity` | INTEGER | NOT NULL | Tickets reserved by pending payments (default 0) |
| `price` | NUMERIC(10,2) | NOT NULL | Unit price in ARS (e.g., 7000.00) |
| `created_at` | TIMESTAMP | NOT NULL | Record creation time |
| `updated_at` | TIMESTAMP | NOT NULL | Last update time |

**Constraints**:
- `capacity` > 0
- `reserved_quantity` >= 0
- `reserved_quantity` <= `capacity`
- `price` > 0

**Seed data**: Single record inserted via migration:
```sql
INSERT INTO events (id, name, date, time, location, capacity, reserved_quantity, price)
VALUES (
  'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
  'Festival Wachín',
  '2026-11-07',
  '16:00:00',
  'Villa Amelia',
  150,
  0,
  7000.00
);
```

---

### Payment

Represents a purchase transaction. Created when user initiates payment. Updated when Mercado Pago webhook arrives.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | UUID | NOT NULL | Primary key, used as `external_reference` in Mercado Pago |
| `buyer_name` | VARCHAR(100) | NOT NULL | Buyer's first name |
| `buyer_lastname` | VARCHAR(100) | NOT NULL | Buyer's last name |
| `buyer_email` | VARCHAR(255) | NOT NULL | Buyer's email address |
| `quantity` | INTEGER | NOT NULL | Number of tickets (1-5) |
| `amount` | NUMERIC(10,2) | NOT NULL | Total amount paid (quantity × event price) |
| `status` | ENUM | NOT NULL | One of: `pending`, `approved`, `rejected`, `refunded` |
| `merchant_payment_id` | VARCHAR(255) | NULLABLE | Mercado Pago's payment ID. NULL until webhook arrives. |
| `idempotency_key` | UUID | NOT NULL | Unique key from frontend `Idempotency-Key` header. Prevents duplicate payments. |
| `expires_at` | TIMESTAMP | NOT NULL | Expiration time for pending payments (= created_at + 15 minutes). Used for lazy expiration. |
| `created_at` | TIMESTAMP | NOT NULL | Record creation time |
| `updated_at` | TIMESTAMP | NOT NULL | Last update time |

**Constraints**:
- `quantity` BETWEEN 1 AND 5
- `amount` > 0
- `status` IN ('pending', 'approved', 'rejected', 'refunded')
- `idempotency_key` UNIQUE NOT NULL

**Relationships**:
- `event_id` is NOT on Payment. The payment is for the single event; no need to reference it since there's only one event.
- Payment → Ticket: 1:N (one payment generates up to 5 tickets)

**Status transitions**:
```
pending → approved (webhook confirms payment)
pending → rejected (webhook reports failure OR expiration)
approved → refunded (manual refund, future)
```

---

### Ticket

Represents an individual event ticket. Generated after payment is approved.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | UUID | NOT NULL | Primary key |
| `payment_id` | UUID | NOT NULL | FK → payments.id |
| `event_id` | UUID | NOT NULL | FK → events.id |
| `access_token` | UUID | NOT NULL | Unique token for web viewing (sent via email link) |
| `qr_token` | UUID | NOT NULL | Unique token for QR validation at door |
| `status` | ENUM | NOT NULL | One of: `active`, `used`, `cancelled` |
| `buyer_name` | VARCHAR(100) | NOT NULL | Snapshot from payment |
| `buyer_lastname` | VARCHAR(100) | NOT NULL | Snapshot from payment |
| `buyer_email` | VARCHAR(255) | NOT NULL | Snapshot from payment |
| `used_at` | TIMESTAMP | NULLABLE | When ticket was scanned at door |
| `created_at` | TIMESTAMP | NOT NULL | Record creation time |
| `updated_at` | TIMESTAMP | NOT NULL | Last update time |

**Constraints**:
- `access_token` UNIQUE NOT NULL
- `qr_token` UNIQUE NOT NULL
- `status` IN ('active', 'used', 'cancelled')

**Relationships**:
- `payment_id` → `payments.id` (which purchase generated this ticket)
- `event_id` → `events.id` (which event this ticket is for)

**Status transitions**:
```
active → used (scanned at door)
active → cancelled (refund or manual cancel)
```

**Why buyer data is snapshot on Ticket**: When a ticket is viewed or transferred, the buyer info travels with it. The Payment record is the financial record; the Ticket is the attendee record. They share buyer data at creation time but are independent after.

---

## Relationships Diagram

```
events (1) ──────< (N) tickets
                        │
                        │ payment_id
                        ▼
payments (1) ──────< (N) tickets
```

- Event 1:N Ticket (one event has many tickets)
- Payment 1:N Ticket (one payment generates many tickets)
- Ticket references both Event and Payment via FKs

---

## Indexes

### events
- `PRIMARY KEY` on `id`

### payments
- `PRIMARY KEY` on `id`
- `UNIQUE` on `merchant_payment_id` (for webhook lookup)
- `UNIQUE` on `idempotency_key` (for payment start dedup)
- `INDEX` on `status` (for capacity queries)

### tickets
- `PRIMARY KEY` on `id`
- `UNIQUE` on `access_token` (for web lookup)
- `UNIQUE` on `qr_token` (for validation lookup)
- `INDEX` on `payment_id` (for finding tickets by purchase)
- `INDEX` on `event_id` (for capacity counting)
- `INDEX` on `status` (for capacity counting and scan queries)

---

## Key Queries

### Count available capacity
```sql
SELECT e.capacity - e.reserved_quantity AS available
FROM events e
WHERE e.id = :event_id;
```

### Reserve capacity on payment start (in transaction)
```sql
BEGIN;
SELECT capacity, reserved_quantity FROM events WHERE id = :event_id FOR UPDATE;
-- Application checks: if capacity - reserved_quantity >= quantity
UPDATE events SET reserved_quantity = reserved_quantity + :quantity WHERE id = :event_id;
INSERT INTO payments (id, buyer_name, buyer_lastname, buyer_email, quantity, amount, status, idempotency_key, expires_at)
VALUES (:id, :name, :lastname, :email, :quantity, :amount, 'pending', :idempotency_key, NOW() + INTERVAL '15 minutes');
COMMIT;
```

### Consume reservation on payment approval (in transaction)
```sql
BEGIN;
UPDATE payments SET status = 'approved', merchant_payment_id = :mp_id
WHERE id = :payment_id AND status = 'pending'
RETURNING id, quantity;
-- If RETURNING has a row:
INSERT INTO tickets (id, payment_id, event_id, access_token, qr_token, status, buyer_name, buyer_lastname, buyer_email)
VALUES (:ticket_id, :payment_id, :event_id, :access_token, :qr_token, 'active', :name, :lastname, :email);
UPDATE events SET reserved_quantity = reserved_quantity - :quantity WHERE id = :event_id;
COMMIT;
```

### Release reservation on payment rejection (in transaction)
```sql
BEGIN;
UPDATE payments SET status = 'rejected'
WHERE id = :payment_id AND status = 'pending'
RETURNING id, quantity;
-- If RETURNING has a row:
UPDATE events SET reserved_quantity = reserved_quantity - :quantity WHERE id = :event_id;
COMMIT;
```

### Release reservation on expired pending payment (in transaction)
```sql
BEGIN;
UPDATE payments SET status = 'rejected'
WHERE id = :payment_id AND status = 'pending' AND NOW() > expires_at
RETURNING id, quantity;
-- If RETURNING has a row:
UPDATE events SET reserved_quantity = reserved_quantity - :quantity WHERE id = :event_id;
COMMIT;
```

### Atomic QR validation
```sql
UPDATE tickets SET status = 'used', used_at = NOW()
WHERE qr_token = :qr_token AND status = 'active'
RETURNING id;
```

### Find payment by external_reference (webhook)
```sql
SELECT * FROM payments WHERE id = :external_reference;
```

### Check if tickets already exist for payment
```sql
SELECT EXISTS(SELECT 1 FROM tickets WHERE payment_id = :payment_id);
```

---

## Migration Notes

1. Create `events` table first, seed with single record
2. Create `payments` table
3. Create `tickets` table with FKs to both `events` and `payments`
4. All UUIDs generated by application (not database default) for consistency
5. Use `gen_random_uuid()` as default where appropriate
