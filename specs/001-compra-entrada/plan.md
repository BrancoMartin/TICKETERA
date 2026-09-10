# Implementation Plan: Compra y emisión de entrada

**Branch**: `001-compra-entrada` | **Date**: 2026-09-04 | **Spec**: `specs/001-compra-entrada/spec.md`

**Input**: Feature specification from `specs/001-compra-entrada/spec.md`

## Summary

Sistema de venta de entradas para el Festival Wachín (único evento). Los compradores adquieren entradas mediante Mercado Pago, reciben un ticket digital con QR único, y pueden consultarlo desde la web. El personal del evento valida entradas mediante un scanner web mobile-first en `/admin/scanner`. La confirmación del pago depende exclusivamente del backend via webhook de Mercado Pago.

## Technical Context

**Language/Version**: Python 3.11 + FastAPI (backend), TypeScript + Next.js 14 (frontend)

**Primary Dependencies**:
- Backend: FastAPI, SQLAlchemy, Alembic, PostgreSQL, httpx (Mercado Pago API), qrcode (generación QR)
- Frontend: Next.js, Tailwind CSS

**Storage**: PostgreSQL (events, payments, tickets)

**Testing**: pytest (backend), jest/react-testing-library (frontend)

**Target Platform**: Linux VPS (production), Docker Compose (dev), Next.js Pages Router (frontend)

**Project Type**: Web service (mobile-first) with Next.js frontend + FastAPI backend

**Performance Goals**:
- Compra flow: < 2s page load (mobile-first metric)
- QR validation: < 500ms backend response
- Email delivery: < 5min from payment confirmation

**Constraints** (from Constitution):
- Mobile-first por defecto (Principio III)
- Backend como fuente de verdad (Principio IV)
- Pago confirmado antes de emitir (Principio V)
- Tickets de uso único con validación server-side (Principio VI)
- No almacenar secretos en repositorio (Principio VII)
- Idempotencia en pagos y webhooks (Principio VIII)
- Testing de flujos críticos antes de producción (Principio X)
- Simplicidad operativa sin infraestructura compleja (Principio XII)

**Scale/Scope**:
- Un solo evento: Festival Wachín (07/11/2026, 16:00, Villa Amelia)
- Capacidad: 150 personas, máximo 5 entradas por compra
- Precio: ARS 7.000
- Sin cuentas de comprador tradicionales (acceso por token en URL)
- Una única cuenta receptora de Mercado Pago
- No implementar Split Payments
- Scanner web mobile-first en `/admin/scanner`
- MVP para un evento único, escalabilidad post-MVP deferred

## Technical Decisions (from research.md)

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Capacity strategy | PostgreSQL `reserved_quantity` on events + `SELECT ... FOR UPDATE` | Reserve on start, consume on approval, release on rejection |
| Event model | Single `events` table, one record | Real entity, not a constant |
| Ticket duplication | No duplication, use `event_id` FK | Simplicity, auto-updates |
| Payment model | `merchant_payment_id` nullable, 1:N Ticket, no unit_price (computed from events.price) | MP ID comes later, one payment = many tickets, price always from events table |
| Webhook flow | Receive → validate → consult MP API → check expiration → update → generate | Authoritative status from MP, expired pending payments rejected lazily |
| Idempotency | Payment status guard + conditional UPDATE + transactional webhook | Payment + tickets + reservation in single TX |
| Payment Start Idempotency | `Idempotency-Key` header + unique constraint | Same key+same payload=reuse, same key+different payload=409 |
| Payment Expiration | `expires_at` = created_at + 15min, lazy check on webhook | No background jobs; expired pending payments rejected and reservation released on next webhook |
| Access token | Column on Ticket, UUID, never expires | Single mechanism, no separate table |
| QR token | Separate from access_token | Viewing vs validation are different operations |
| Concurrent QR | Atomic UPDATE ... WHERE status = 'active' RETURNING | Database-level atomicity |
| Recovery | None for MVP | Complexity not justified for 150 attendees |
| Database | PostgreSQL only | Single store, no Redis |

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Gates Passed** (original):
- ✅ I. Simplicidad y alcance controlado: Solo lo necesario para MVP, sin overengineering
- ✅ II. Spec-First: Esta spec fue generada vía `/speckit-specify` con spec.md definida
- ✅ III. Mobile-First: Flujo diseñado para teléfonos (comprador y scanner)
- ✅ IV. Backend como fuente de verdad: Toda validación pasa por backend; frontend nunca decide validez
- ✅ V. Pago confirmado antes de emitir: Nunca generar entrada sin confirmación real backend
- ✅ VI. Tickets de uso único: Estados active → used → cancelados; validación server-side
- ✅ VII. Seguridad por defecto: Sin secretos en repositorio; HTTPS en producción
- ✅ VIII. Idempotencia: Webhooks y pagos diseñados para evitar efectos duplicados
- ✅ IX. Contratos entre agentes: Backend/Frontend/Infraestructura respetan contratos explícitos
- ✅ X. Testing de flujos críticos: Flujo compra→pago→ticket→QR→validación cubierto
- ✅ XI. No asumir funcionalidades: Solo lo definido para Festival Wachín MVP
- ✅ XII. Simplicidad operativa: Sin Redis, K8s, Nginx vs Caddy, JWT vs sesiones posterior

**Gates Passed** (post-Phase 1 design):
- ✅ All original gates still pass
- ✅ Data model respects constitution: Payment states (pending/approved/rejected/refunded), Ticket states (active/used/cancelled)
- ✅ API contracts enforce backend-as-truth: No endpoint decide validity por sí mismo; todas validan contra BD
- ✅ Idempotencia webhook implementada en diseño (POST /webhooks/mercado-pago con merchant_payment_id key)
- ✅ Mobile-first maintained: QR access, email flow, toda la UI descrita thinking mobile-first
- ✅ No cuentas de comprador: Acceso por token en URL, sin auth requerido para GET /tickets/{token}
- ✅ Single event scope: Solo Festival Wachín, ningún múltiple organizador ni múltiple moneda en MVP
- ✅ Testing coverage: Flujo completo documentado en quickstart.md

**No violations detected**. All constitution principles respected and integrated into spec and implementation plan.

**GATE STATUS**: PASSED - Implementation plan complete and ready for tasks phase.

## Project Structure

### Documentation (this feature)

```text
specs/001-compra-entrada/
├── spec.md              # Feature specification
├── plan.md              # This file
├── research.md          # Phase 0 output (technical decisions)
├── data-model.md        # Phase 1 output (entities, relationships, indexes)
├── quickstart.md        # Phase 1 output (end-to-end validation guide)
├── contracts/           # Phase 1 output
│   └── contracts.md     # API contracts (all endpoints)
└── tasks.md             # Phase 2 output (NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
backend/
├── src/
│   ├── models/
│   │   ├── event.py
│   │   ├── payment.py
│   │   └── ticket.py
│   ├── api/
│   │   ├── payments.py
│   │   ├── tickets.py
│   │   ├── webhooks.py
│   │   ├── scanner.py
│   │   └── health.py
│   ├── services/
│   │   ├── mercadopago.py
│   │   ├── email.py
│   │   └── qr.py
│   └── main.py
└── tests/

frontend/
├── src/
│   ├── pages/
│   │   ├── index.tsx
│   │   ├── checkout.tsx
│   │   ├── ticket.tsx
│   │   └── admin/
│   │       └── scanner.tsx
│   ├── components/
│   └── services/
└── tests/
```

**Structure Decision**: Backend-for-Web application structure selected.
- Backend: `backend/src/` with models, api (routes), services
- Frontend: `frontend/src/` with pages, components, services
- Documentation: `specs/001-compra-entrada/`
- Chosen because:
  - Mobile-first requirement from Constitution Principio III
  - Single event MVP with simple data model
  - No need for native iOS/Android apps (out of scope)
  - Web approach aligns with mobile-first browser experience

**Key structural notes**:
- No `access_token.py` model — access_token is a column on Ticket
- 3 models only: Event, Payment, Ticket
- Scanner endpoint separate from ticket endpoints (different auth)
