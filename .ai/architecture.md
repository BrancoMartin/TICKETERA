# Architecture (derived summary)

Resumen derivado; **no es fuente de verdad**. La arquitectura canónica está en `specs/002-multi-evento/plan.md` (arquitectura, componentes, flujos) y `specs/002-multi-evento/data-model.md` (entidades, invariantes, algoritmos).

## Forma del sistema

- Backend: Python 3.11 + FastAPI + SQLAlchemy + Alembic sobre PostgreSQL. Expone `/v1` (público, tickets, webhooks, administración).
- Frontend: Next.js (Pages Router) + TypeScript + Tailwind. Páginas públicas (evento, checkout, ticket), panel administrativo y scanner.
- Persistencia: una base PostgreSQL. Esquema creado desde cero con migraciones; sin importación del proyecto original (D-10, D-13).
- Integración externa: Mercado Pago (preferencia, webhook firmado, consulta de estado) y SMTP (outbox con lease).

## Flujo crítico

`POST /v1/payments/start` → reserva de capacidad + snapshot de precio en una transacción → preferencia del proveedor → webhook firmado → consulta del estado real → procesador de estados → emisión idempotente + encolado de email, todo en una transacción.

## Invariantes que gobiernan el diseño

1. `available = capacity - reserved_quantity - sold_quantity`; aprobar no libera capacidad.
2. Ninguna entrada se emite sin pago aprobado y verificado contra el proveedor.
3. Emisión, cambio de estado del pago, capacidad, email y marca de notificación ocurren en una sola transacción.
4. Toda compra, pago, entrada y auditoría pertenece a un evento identificable.
5. Los estados posteriores a la aprobación no alteran tickets ni capacidad automáticamente mientras D-06 siga abierta.

## Alcance de la fase inmediata

Un solo evento activo, sin promociones, sin cuentas de comprador. El scanner QR queda **postergado y no bloqueante** para el MVP (decisión del propietario, 2026-11-06); el modelo conserva `validation_enabled`, `qr_token` y el estado `used` para habilitarlo después.
