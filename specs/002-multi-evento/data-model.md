# Data Model: Plataforma de Ticketing Multi-Evento

**Estado**: Modelo propuesto para revisión. No implementado. No ejecutar migraciones durante esta etapa.
**Base**: PostgreSQL 16 (versión fijada para desarrollo y despliegue; imagen `postgres:16-alpine` en `quickstart.md`).
**Principio**: base de datos **nueva** (sin importar datos del proyecto original), aislamiento por evento, relaciones inequívocas entre pagos, entradas y eventos, y ninguna decisión comercial tomada por el modelo. Las promociones (2x1, códigos, bonificadas) están **fuera del MVP**.
**Corrección**: ronda de actualización multi-evento (2026-10-30). Cambios principales: sin tabla ni columnas de promociones, esquema inicial desde cero (§6), sin backfill histórico (§3, §8), capacidad auditada. Tercera ronda (2026-11-06): autenticación administrativa resuelta (D-11, §3.9), `companion_name` y consulta de compradores. Revisión T009 (2026-11-08): verificación de snapshot en emisión tardía, cierre de revisión y semántica de `companion_names`. Cuarta ronda (2026-11-26): D-06, D-16, D-17, D-18 y B-08 resueltas; `occurrence_status` en `events` (suspendido/postergado), devolución confirmada como excepción explícita a B-04, `issue_tickets` no habilitada y acceso sin vencimiento por tiempo (D-16). Los puntos no definidos quedan en `decisions.md` §7.

## 1. Convenciones

| Tema | Decisión |
|---|---|
| Identificadores | UUID generados por la aplicación. |
| Timestamps técnicos | `TIMESTAMPTZ` en UTC. |
| Fecha del evento | `DATE` local + `TIME` local + `timezone` IANA. |
| Importes | `NUMERIC(12,2)`; `Decimal` en backend; nunca `float`. |
| Moneda | `CHAR(3)` a nivel evento; ARS para el objetivo inmediato. |
| Nombres | `snake_case`; tablas en plural. |
| Borrado | No se borran físicamente eventos, pagos, tickets, `payment_events`, `webhook_events`, `email_outbox` ni `event_audit_log`. Se usan estados. **Todas** las FKs entre estas tablas usan `ON DELETE RESTRICT`. |
| Auditoría | `event_audit_log` y `payment_events`; sin secretos ni PII innecesaria. |

## 2. Vista general de relaciones

```text
events (1) ───< payments
events (1) ───< tickets
payments (1) ───< tickets
payments (1) ───< payment_events
payments (1) ───< email_outbox
payments (1) ─── (0..1) refunds        (migración 0004)
payments (1) ─── (0..1) refund_links   (migración 0004)
events (1) ───< refunds
events (1) ───< event_audit_log
webhook_events ··· payments   (asociación lógica por external_reference; sin FK)
```

No existe tabla de promociones: el MVP no implementa promociones, códigos ni bonificaciones (D-05 y D-12 fuera del MVP).

## 3. Entidades

### 3.1 `events`

| Columna | Tipo | Nulo | Default | Descripción |
|---|---|---:|---|---|
| `id` | UUID | No | app | PK. |
| `slug` | VARCHAR(80) | No | — | UNIQUE. Regex `^[a-z0-9]+(-[a-z0-9]+)*$`. |
| `name` | VARCHAR(160) | Sí | NULL | Nombre comercial; obligatorio para publicar (§3.1.1). |
| `short_description` | VARCHAR(280) | Sí | NULL | — |
| `description` | TEXT | Sí | NULL | — |
| `event_date` | DATE | Sí | NULL | NULL = a confirmar. |
| `start_time` | TIME | Sí | NULL | NULL = a confirmar. |
| `timezone` | VARCHAR(64) | No | `America/Argentina/Buenos_Aires` | Zona IANA. |
| `venue_name` | VARCHAR(255) | Sí | NULL | NULL = pendiente; obligatorio para publicar. |
| `venue_address` | VARCHAR(255) | Sí | NULL | — |
| `city` | VARCHAR(120) | Sí | NULL | — |
| `capacity` | INTEGER | Sí | NULL | NULL = pendiente; nunca ilimitada. |
| `reserved_quantity` | INTEGER | No | 0 | Unidades de compras con `reservation_status = 'held'`. |
| `sold_quantity` | INTEGER | No | 0 | Unidades que consumen capacidad por venta (§5, invariante 14). |
| `price` | NUMERIC(12,2) | Sí | NULL | Precio unitario base vigente. NULL = pendiente; obligatorio para publicar. |
| `currency` | CHAR(3) | No | `ARS` | — |
| `max_tickets_per_purchase` | INTEGER | No | 5 | Máximo de `quantity` total por compra (FR-018). |
| `sales_status` | VARCHAR(20) | No | `draft` | `draft`, `scheduled`, `on_sale`, `paused`, `closed`, `cancelled`. **"Agotado" no se persiste**: se deriva (`available = 0`). |
| `occurrence_status` | VARCHAR(20) | No | `scheduled` | Estado de realización del evento (D-06): `scheduled` (previsto), `suspended` (suspendido), `postponed` (postergado). **Independiente** de `sales_status`: un evento puede estar `closed` y `suspended`. No existe `cancelled` aquí; el estado de venta `cancelled` es distinto: cancelar devuelve el dinero de cada compra automáticamente (D-29, §4.5). |
| `is_published` | BOOLEAN | No | `false` | `false` = no visible en ninguna API pública (FR-122). |
| `validation_enabled` | BOOLEAN | No | `false` | Habilita la validación de entradas en puerta, independiente de la venta (FR-121). |
| `sale_starts_at` | TIMESTAMPTZ | Sí | NULL | — |
| `sale_ends_at` | TIMESTAMPTZ | Sí | NULL | — |
| `hero_image_url` | TEXT | Sí | NULL | — |
| `theme_config` | JSONB | Sí | NULL | Configuración visual permitida. |
| `terms_text` | TEXT | Sí | NULL | — |
| `version` | INTEGER | No | 1 | Concurrencia optimista. |
| `created_at` | TIMESTAMPTZ | No | now() | — |
| `updated_at` | TIMESTAMPTZ | No | now() | — |

**Constraints**:
- `ck_events_slug_format`.
- `ck_events_price_positive`: `price IS NULL OR price > 0`.
- `ck_events_max_tickets_range`: `max_tickets_per_purchase BETWEEN 1 AND 20`.
- `ck_events_capacity_positive`: `capacity IS NULL OR capacity > 0`.
- `ck_events_reserved_non_negative`, `ck_events_sold_non_negative`.
- `ck_events_capacity_invariant`: `capacity IS NULL OR reserved_quantity + sold_quantity <= capacity`.
- `ck_events_sales_status_valid`.
- `ck_events_occurrence_status_valid`: `occurrence_status IN ('scheduled','suspended','postponed')`.
- `ck_events_sale_window`: `sale_starts_at IS NULL OR sale_ends_at IS NULL OR sale_starts_at < sale_ends_at`.
- `ck_events_published_requires_data`: si `is_published = true` entonces `name`, `slug`, `venue_name` no vacíos, `start_time`, `capacity` y `price` no nulos y `price > 0`; `event_date` no nulo salvo que `occurrence_status <> 'scheduled'` (migración `0003`, P-05: un evento postergado puede quedar "fecha a confirmar").
- `ck_events_on_sale_requires_published`: si `sales_status IN ('scheduled','on_sale','paused')` entonces `is_published = true`.
- ~~`ux_events_single_published`~~: eliminado por la migración `0002` (**D-24, 2026-11-30**). Pueden coexistir varios eventos publicados; "evento activo" equivale a `is_published = true` y `sales_status = 'on_sale'`.

Los eventos con `is_published = false` pueden tener `event_date`, `start_time` y `capacity` nulos; solo son accesibles por la API administrativa.

**Estado de realización (D-06)**: el administrador marca manualmente `occurrence_status = 'suspended'` o `'postponed'`; volver a `'scheduled'` requiere corrección auditada en `event_audit_log`. Un evento `suspended` habilita solicitudes de devolución (solo entradas no utilizadas, solo a quienes reclaman); un evento `postponed` conserva la validez de las entradas hasta la nueva fecha y también admite solicitudes de devolución. El sistema **no** inicia devoluciones masivas ni automáticas. Los efectos sobre tickets y capacidad se aplican **solo** cuando Mercado Pago confirma la devolución (§4.5). `occurrence_status` se agregó con la migración `0003` (`ck_events_occurrence_status_valid`). **P-05 resuelto (2026-12-11)**: se puede postergar sin fecha nueva (`event_date = NULL`, "fecha a confirmar"); las entradas siguen válidas y no vencen, y el evento no vende hasta que se cargue la fecha. Un evento `suspended` no vende (D-26). Volver a `scheduled` con el evento publicado exige `event_date`.

**Índices**: UNIQUE `(slug)`; INDEX `(is_published, sales_status)`; INDEX `(event_date)`.

**Base nueva**: la tabla `events` se crea vacía. El nombre comercial, la fecha, la hora, el lugar, el precio y la capacidad del evento inicial se cargan desde el panel cuando el propietario los confirme; mientras falten, el evento queda en `draft`, `is_published = false` y no se puede publicar ni vender (FR-004, FR-005). No se crea ni se migra ningún evento del proyecto original (D-10, D-13).

**Cambio de capacidad**: toda modificación de `capacity` se registra en `event_audit_log` con actor, fecha, valor anterior, valor nuevo y motivo, y se rechaza si `capacity < reserved_quantity + sold_quantity` (FR-013, invariante 2). Receta: `UPDATE events SET capacity = :nueva, version = version + 1 WHERE id = :id AND version = :if_match AND :nueva >= reserved_quantity + sold_quantity`; `rowcount = 0` → se distingue por lectura (`version` distinta → `409 VERSION_CONFLICT`; capacidad insuficiente o violación de `ck_events_capacity_invariant` → `409 CAPACITY_BELOW_COMMITTED`).

---

### 3.2 Promociones (retiradas del MVP)

**No existe tabla `promotions` en el MVP.** Las promociones, códigos, descuentos, 2x1 y entradas bonificadas están fuera del alcance (D-05 y D-12 no aprobadas). No se definen tablas, columnas, constraints, endpoints ni campos de API relacionados.

Si en el futuro el propietario aprueba promociones, se requerirá una nueva revisión del modelo y una migración propia; no se reutilizan los identificadores FR-028..FR-036.

---

### 3.3 `payments`

| Columna | Tipo | Nulo | Default | Descripción |
|---|---|---:|---|---|
| `id` | UUID | No | app | PK; `external_reference` en MP. |
| `event_id` | UUID | No | — | FK → `events.id` (RESTRICT). |
| `buyer_name` | VARCHAR(100) | No | — | — |
| `buyer_lastname` | VARCHAR(100) | No | — | — |
| `buyer_email` | VARCHAR(254) | No | — | Normalizado. |
| `quantity` | INTEGER | No | — | Cantidad total de entradas de la compra. |
| `companion_names` | JSONB | Sí | NULL | Snapshot de nombres opcionales (D-22). `NULL` si no se envió; si se envía, longitud exacta = `quantity` con `null` en las posiciones sin nombre. Se copia a `tickets.companion_name` al emitir. |
| `unit_price` | NUMERIC(12,2) | No | — | Snapshot. |
| `subtotal_amount` | NUMERIC(12,2) | No | — | `unit_price * quantity`. |
| `amount` | NUMERIC(12,2) | No | — | Total a cobrar = `unit_price * quantity`. |
| `currency` | CHAR(3) | No | `ARS` | — |
| `pricing_snapshot` | JSONB | No | — | Desglose y versión de cálculo. |
| `status` | VARCHAR(24) | No | `pending` | Ver §3.3.2. |
| `reservation_status` | VARCHAR(10) | No | `held` | `held`, `converted`, `released`. Transiciones válidas: `held → converted` (§4.3) y `held → released` (§4.4); ambas terminales. `released → converted` ya no ocurre porque `issue_tickets` no está habilitada (B-08 resuelta). `converted` es terminal (invariante 5). |
| `provider_status` | VARCHAR(30) | Sí | NULL | Último estado verificado del proveedor (valor crudo). |
| `provider_status_detail` | VARCHAR(120) | Sí | NULL | — |
| `merchant_payment_id` | VARCHAR(255) | Sí | NULL | ID del pago del proveedor que determinó el estado actual. UNIQUE. |
| `refunded_amount` | NUMERIC(12,2) | No | 0 | Importe devuelto informado por el proveedor. |
| `review_required` | BOOLEAN | No | `false` | — |
| `review_reason` | VARCHAR(40) | Sí | NULL | Motivo principal: `LATE_APPROVAL`, `DUPLICATE_CHARGE`, `AMOUNT_MISMATCH`, `CURRENCY_MISMATCH`, `REFERENCE_MISMATCH`, `FULL_REFUND`, `PARTIAL_REFUND`, `IN_MEDIATION`, `CHARGEBACK`, `UNKNOWN_PROVIDER_STATUS`, `PROVIDER_REGRESSION`, `UNMAPPED_TRANSITION`, `CAPACITY_UNAVAILABLE`, `REFUND_FAILED`, `EVENT_CANCELLED`, `DISPUTE_NOT_REFUNDED` (los tres últimos desde la migración 0004, D-29). |
| `review_flags` | JSONB | No | `'[]'` | Array de objetos `{"code": "<MOTIVO>"}`; los motivos secundarios acumulables cuando concurren varios se agregan como `{"code": "AMOUNT_MISMATCH"}`, etc. |
| `review_opened_at` | TIMESTAMPTZ | Sí | NULL | — |
| `review_resolved_at` | TIMESTAMPTZ | Sí | NULL | — |
| `review_resolution` | VARCHAR(40) | Sí | NULL | Acción administrativa aplicada (§4.8). Valores permitidos: `ISSUED`, `CLOSED`, `LATE_REFUNDED`. `ISSUED` se conserva por compatibilidad histórica y **no se produce** en el MVP: `issue_tickets` no está habilitada (B-08 resuelta). CHECK en la migración. |
| `preference_id` | VARCHAR(255) | Sí | NULL | — |
| `preference_expires_at` | TIMESTAMPTZ | Sí | NULL | Vigencia solicitada al proveedor (FR-118). |
| `idempotency_key` | UUID | No | — | UNIQUE global. |
| `idempotency_payload_hash` | VARCHAR(64) | No | — | SHA-256 canónico. |
| `expires_at` | TIMESTAMPTZ | No | — | Fin de la reserva. |
| `approved_at`, `expired_at`, `rejected_at`, `refunded_at`, `charged_back_at`, `late_approved_at` | TIMESTAMPTZ | Sí | NULL | Marcas de transición. |
| `last_reconciled_at` | TIMESTAMPTZ | Sí | NULL | — |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | now() | — |
| `version` | INTEGER | No | 1 | — |

**Constraints**:
- `ck_payments_quantity`: `quantity BETWEEN 1 AND 20`.
- `ck_payments_amounts`: `unit_price > 0 AND subtotal_amount > 0 AND amount > 0 AND subtotal_amount = amount`.
- `ck_payments_refunded_amount`: `refunded_amount >= 0 AND refunded_amount <= amount`.
- `ck_payments_currency`: `currency = 'ARS'` para el objetivo inmediato.
- `ck_payments_status_valid`: `status IN ('pending','in_process','approved','expired','rejected','late_approved','partially_refunded','refunded','in_mediation','charged_back')`.
- `ck_payments_reservation_status_valid`: `reservation_status IN ('held','converted','released')`.
- `ck_payments_reservation_coherence`: `status IN ('pending','in_process')` ⇔ `reservation_status = 'held'`; `status IN ('expired','rejected','late_approved')` ⇒ `reservation_status = 'released'`; `status IN ('approved','partially_refunded','refunded','in_mediation','charged_back')` ⇒ `reservation_status IN ('converted','released')` (`released` en esta familia solo proviene de un `late_approved` posteriormente devuelto o disputado).
- `ck_payments_review_reason`: `review_required = false OR review_reason IS NOT NULL`.
- `ck_payments_review_reason_valid`: `review_reason IS NULL OR review_reason IN ('LATE_APPROVAL','DUPLICATE_CHARGE','AMOUNT_MISMATCH','CURRENCY_MISMATCH','REFERENCE_MISMATCH','FULL_REFUND','PARTIAL_REFUND','IN_MEDIATION','CHARGEBACK','UNKNOWN_PROVIDER_STATUS','PROVIDER_REGRESSION','UNMAPPED_TRANSITION','CAPACITY_UNAVAILABLE','REFUND_FAILED','EVENT_CANCELLED','DISPUTE_NOT_REFUNDED')` (la migración 0004 reemplaza el CHECK).
- `ck_payments_review_resolution_valid`: `review_resolution IS NULL OR review_resolution IN ('ISSUED','CLOSED','LATE_REFUNDED')`.
- UNIQUE `idempotency_key`; UNIQUE `merchant_payment_id` (múltiples NULL).

**Nota sobre la representación de `status`**: la migración actual crea `VARCHAR(20)` (`alembic/versions/20260101_0001_initial.py:46`) y el modelo usa `SQLAlchemyEnum(..., create_type=False)` (`backend/src/models/payment.py:40-50`). Es una discrepancia **no verificada en PostgreSQL**. T004 inspecciona el tipo real; T014 adopta una sola representación (recomendada: `VARCHAR(24)` + CHECK) y prueba todos los estados. No se asume resultado sin evidencia (FR-109).

#### 3.3.1 Mapeo de estados del proveedor

Los valores del proveedor deben confirmarse en la documentación oficial vigente (verificación V-01 de `research.md` R19). Mientras no se confirme, esta tabla es el diseño propuesto. El backend **siempre** consulta el estado actual del proveedor; el orden de llegada de las notificaciones no determina el estado.

| Estado del proveedor | Interpretación local | Emite tickets |
|---|---|---|
| `pending`, `in_process`, `authorized` | Intento en curso, no acreditado. | Nunca. |
| `approved` | Cobro acreditado. Se aplica §4.3. | Solo según §4.3. |
| `rejected`, `cancelled` | Intento fallido. **No cierra la compra mientras la reserva esté `held`** (FR-114): puede haber un nuevo intento dentro de la misma preferencia (verificación V-04). | Nunca. |
| `refunded` | Devolución total. | No; ver §4.5. |
| `approved` con `transaction_amount_refunded > 0` y menor al total | Devolución parcial (campo a confirmar en V-01). | No; ver §4.5. |
| `in_mediation` | Disputa abierta. | No; ver §4.5. |
| `charged_back` | Contracargo. | No; ver §4.5. |
| Cualquier otro valor | Desconocido. | Nunca; `review_required = true`, `review_reason = UNKNOWN_PROVIDER_STATUS`, `review_opened_at = now()`. |

#### 3.3.2 Transiciones locales

| Desde | Evento verificado | Hacia | Efecto en reserva/capacidad | Tickets |
|---|---|---|---|---|
| `pending` | proveedor `pending`/`in_process`/`authorized` | `in_process` | Sin cambio (`held`). | — |
| `pending`/`in_process` | proveedor `rejected`/`cancelled` | sin cambio | Sin cambio; se registra el intento. | — |
| `pending`/`in_process` | proveedor `approved` + verificación OK + `reservation_status = held` | `approved` | `held → converted`: `reserved -= q`, `sold += q`. | Se emiten `q`. |
| `pending`/`in_process` | proveedor `approved` + verificación falla | sin cambio | Sin cambio (`held`). `review_required` con `AMOUNT_MISMATCH`/`CURRENCY_MISMATCH`/`REFERENCE_MISMATCH`. | — |
| `pending`/`in_process` | vencimiento (`now > expires_at`) por limpieza o al procesar | `expired` | `held → released`: `reserved -= q`. | — |
| `expired`/`rejected` | proveedor `approved` + verificación de snapshot OK (FR-051, FR-054) | `late_approved` | Sin cambio (ya `released`). `review_required`, `LATE_APPROVAL`, alerta. | **No** (FR-115). |
| `expired`/`rejected` | proveedor `approved` + verificación de snapshot falla | `late_approved` | Sin cambio (ya `released`). `review_required`, `LATE_APPROVAL` + `AMOUNT_MISMATCH`/`CURRENCY_MISMATCH`/`REFERENCE_MISMATCH`. La emisión no está habilitada (`issue_tickets`). | **No**. |
| `late_approved` | resolución administrativa `close_review` (B-08 resuelta: no se emite) | sin cambio | Sin cambio de reserva ni capacidad (`released`). `review_required = false`, `review_resolved_at = now()`, `review_resolution = 'CLOSED'`, motivo obligatorio. | **No**; `issue_tickets` queda no habilitada (§4.8). |
| `late_approved` | proveedor `refunded` | `refunded` | `refunded_amount = amount`, `refunded_at = now()`, `provider_status = 'refunded'`. Sin cambio de capacidad. Revisión cerrada automáticamente: `review_required = false`, `review_resolved_at = now()`, `review_resolution = 'LATE_REFUNDED'` (no hay tickets ni capacidad comprometida; `review_flags` se conserva como historial). | — |
| `approved`/`partially_refunded` | proveedor devolución parcial | `partially_refunded` | `refunded_amount = refunded_amount + :provider_refunded_amount` (acumulativo), `refunded_at = now()`. **Abre revisión** (FR-116): `review_required = true`, `review_opened_at = COALESCE(review_opened_at, now())`, `review_reason = 'PARTIAL_REFUND'`, `review_resolved_at = NULL`, `review_resolution = NULL`. | Sin cambio automático. |
| `approved`/`partially_refunded` | proveedor `refunded` (devolución confirmada por el proveedor) | `refunded` | `refunded_amount = amount`, `refunded_at = now()`, `provider_status = 'refunded'`. **Devolución confirmada (D-06)**: cancela los tickets `active` de la compra y libera su capacidad —excepción explícita a B-04— de forma idempotente (§4.5). Abre revisión solo como registro: `review_required = true`, `review_reason = 'FULL_REFUND'`, `review_opened_at = COALESCE(review_opened_at, now())`. Los tickets `used` **no** se tocan (P-06). | Se cancelan los tickets `active`; su QR deja de ser válido. |
| `approved`/`partially_refunded` | proveedor `in_mediation` | `in_mediation` | Sin cambio automático. `IN_MEDIATION`. Abre revisión: `review_required = true`, `review_opened_at = COALESCE(review_opened_at, now())`, `review_reason = 'IN_MEDIATION'`, `review_resolved_at = NULL`, `review_resolution = NULL`. | Sin cambio automático. |
| `approved`/`partially_refunded`/`in_mediation` | proveedor `charged_back` | `charged_back` | `charged_back_at = now()`. `CHARGEBACK`. Abre revisión: `review_required = true`, `review_opened_at = COALESCE(review_opened_at, now())`, `review_reason = 'CHARGEBACK'`, `review_resolved_at = NULL`, `review_resolution = NULL`. | Sin cambio automático. |
| `in_mediation`/`charged_back` | proveedor `refunded` (la disputa terminó en devolución) | `refunded` | `refunded_amount = amount`, `refunded_at = now()`, `provider_status = 'refunded'`. Aplica los efectos de la devolución confirmada (§4.5) una sola vez, igual que desde `approved` (FR-116). | Se cancelan los no utilizados (§4.5). |
| `late_approved` | proveedor devolución parcial | `partially_refunded` | `refunded_amount = :provider_refunded_amount`, `refunded_at = now()`. `PARTIAL_REFUND`; **abre revisión** con `review_required = true`, `review_opened_at = COALESCE(review_opened_at, now())`, `review_reason = 'PARTIAL_REFUND'`, `review_resolved_at = NULL`, `review_resolution = NULL`. | **No**. |
| `late_approved` | proveedor `in_mediation` o `charged_back` | `in_mediation` / `charged_back` | Sin cambio. `charged_back_at = now()` cuando corresponda; `review_required = true`, `review_opened_at = COALESCE(review_opened_at, now())`, `review_reason = 'IN_MEDIATION'` o `'CHARGEBACK'`, `review_resolved_at = NULL`, `review_resolution = NULL`; la emisión no está habilitada (`issue_tickets`). | **No**. |
| Par (desde, hacia) no listado en esta tabla | cualquier evento verificado | sin cambio | `payment_events` registra el par, alerta y abre revisión `review_required = true`, `review_opened_at = COALESCE(review_opened_at, now())`, `review_reason = 'UNMAPPED_TRANSITION'`; `review_flags` acumula `{"code": "UNMAPPED_TRANSITION", "from": ":desde", "to": ":hacia"}`. | Sin cambio. |
| `in_mediation` | proveedor `approved` (disputa resuelta a favor) | `approved` solo si `reservation_status = 'converted'` y hay tickets | Sin cambio de capacidad. `provider_status = 'approved'`; el pago vuelve a `approved` y se cierra la revisión de mediación (`review_required = false`, `review_resolved_at = now()`, `review_resolution = 'CLOSED'`). Si el origen es `late_approved` (sin tickets, `reservation_status = 'released'`), **se mantiene `late_approved`** con `provider_status = 'approved'`, `review_required = true` y `review_reason = 'LATE_APPROVAL'`; `issue_tickets` no está habilitada (B-08 resuelta) y la revisión se cierra con `close_review`. | Sin cambio. |
| `approved`/`partially_refunded`/`refunded`/`in_mediation`/`charged_back`/`late_approved` | proveedor `approved` con otro `merchant_payment_id` (cobro duplicado) | sin cambio | Sin cambio; `merchant_payment_id` original intacto y `provider_status` conserva el del pago original. El segundo cobro se registra en `payment_events` y se abre revisión `DUPLICATE_CHARGE` (no se sobrescribe un motivo previo). | No (la compra ya tiene sus tickets o su revisión). |
| Cualquier estado con tickets | proveedor informa un estado "anterior" (por ejemplo `in_process` tras `approved`) | sin cambio | Sin cambio de estado. `PROVIDER_REGRESSION` **marca revisión** (FR-055): `review_required = true`, `review_opened_at = COALESCE(review_opened_at, now())`, `review_reason = 'PROVIDER_REGRESSION'`, `review_resolved_at = NULL`, `review_resolution = NULL`, y alerta. No cancela tickets ni libera capacidad. | Sin cambio. |

**Regla global de §3.3.2**: toda fila que cambia de estado ejecuta `UPDATE payments SET status = :nuevo, provider_status = :estado_proveedor_que_la_causó, updated_at = now() WHERE id = :id`; las filas que no cambian de estado registran `payment_events` y solo actualizan `provider_status` cuando el evento aporta un estado verificado distinto (nunca en una regresión ni en el cobro duplicado). Excepción explícita: la fila «proveedor `approved` + verificación falla» actualiza `provider_status = 'approved'` aunque no cambie `status`. `merchant_payment_id` nunca se sobrescribe.

- `rejected` es un estado **histórico** conservado por compatibilidad de mapeo; equivale a `expired` a efectos de pago tardío. Las compras nuevas no pasan a `rejected`: al vencer pasan a `expired`. Por eso el estado público `rejected` solo aparece en pagos legados y el MVP nunca lo produce (T046 prueba el mapeo con una fila legada).
- `review_required` puede ser `true` en cualquier estado y **nunca habilita la emisión**.
- `refunded`, `charged_back` y `expired` no son "terminales" respecto de la conciliación: el sistema sigue registrando cambios verificados del proveedor. Sí son terminales respecto de la emisión automática.
- Con D-06 y B-08 resueltas (2026-11-26): una devolución **confirmada** por el proveedor sí cancela tickets `active` y libera capacidad (§4.5); una devolución **no confirmada**, una mediación, un contracargo y un cobro tardío **no** cambian tickets ni capacidad. La corrección manual usa §4.5 y T064.

**Índices**: INDEX `(event_id, status, created_at)`; INDEX `(reservation_status, expires_at)`; INDEX `(review_required, review_opened_at)`; UNIQUE `(idempotency_key)`; UNIQUE `(merchant_payment_id)`.

**Base nueva**: no hay backfill histórico. `payments` se crea vacía y solo recibe compras nuevas. No se importan pagos del proyecto original (D-10, D-13).

---

### 3.4 `tickets`

| Columna | Tipo | Nulo | Default | Descripción |
|---|---|---:|---|---|
| `id` | UUID | No | app | PK. Identificador interno; **no** es credencial. |
| `payment_id` | UUID | No | — | FK → `payments.id` (RESTRICT). |
| `event_id` | UUID | No | — | FK → `events.id` (RESTRICT). |
| `ticket_sequence` | INTEGER | No | — | 1..N dentro del pago. |
| `access_token` | UUID | No | app | UNIQUE; credencial de la vista y del QR. |
| `qr_token` | UUID | No | app | UNIQUE; solo dentro de la imagen QR. |
| `status` | VARCHAR(20) | No | `active` | `active`, `used`, `cancelled`. |
| `capacity_released` | BOOLEAN | No | `false` | Solo puede ser `true` si `status = 'cancelled'`. Indica si la cancelación devolvió la unidad a la capacidad. |
| `cancellation_reason` | VARCHAR(255) | Sí | NULL | — |
| `buyer_name`, `buyer_lastname` | VARCHAR(100) | No | — | Snapshot. |
| `buyer_email` | VARCHAR(254) | No | — | No se expone en APIs públicas. |
| `companion_name` | VARCHAR(100) | Sí | NULL | Nombre del acompañante (opcional, D-22). Snapshot; no se usa para identidad ni validación. |
| `used_at`, `cancelled_at` | TIMESTAMPTZ | Sí | NULL | — |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | now() | — |

**Constraints**: `ck_tickets_status_valid`; `ck_tickets_sequence_positive`; UNIQUE `(payment_id, ticket_sequence)`; UNIQUE `(access_token)`; UNIQUE `(qr_token)`; `ck_tickets_used_at`: `used_at IS NULL OR status IN ('used','cancelled')`; `ck_tickets_cancelled_at`: `cancelled_at IS NULL OR status = 'cancelled'`; `ck_tickets_capacity_released`: `capacity_released = false OR status = 'cancelled'`.

**Coherencia**: `ticket.event_id = payment.event_id` (servicio y, si es viable, trigger; PostgreSQL no permite CHECK entre tablas).

**Estados**: `active → used` (escaneo válido); `active → cancelled` por devolución **confirmada** por el proveedor (D-06, §4.5) y `active → cancelled` / `used → cancelled` solo por corrección administrativa auditada (§4.5, T064). No se permite volver a `active`.

**Acceso (D-16)**: `access_token` **no vence por tiempo** mientras el evento esté vigente; sobrevive a una postergación hasta la nueva fecha. Deja de permitir el acceso después de la fecha definitiva del evento y cuando el ticket está `cancelled` (incluida la devolución confirmada). **P-04 resuelto (2026-12-11)**: el acceso termina al **fin del día siguiente** a `event_date`, en la zona horaria del evento (`timezone`); en ese mismo instante se corta la compra. Con `event_date = NULL` (postergado sin fecha) el acceso sigue vigente.

**Base nueva**: `tickets` se crea vacía; no hay backfill ni tickets históricos.

---

### 3.5 `webhook_events`

Registro de notificaciones del proveedor con firma válida. Sirve para auditoría, conteo de intentos y para reconocer duplicados ya procesados. **No es la garantía de idempotencia del negocio**: esa garantía la dan el lock del pago, las transiciones condicionales y la unicidad de tickets (§4.3).

| Columna | Tipo | Nulo | Default | Descripción |
|---|---|---:|---|---|
| `id` | UUID | No | app | PK. |
| `provider` | VARCHAR(30) | No | `mercadopago` | — |
| `dedupe_key` | VARCHAR(300) | No | — | `id:<provider_event_id>` si existe; si no, `hash:<payload_hash>`. |
| `provider_event_id` | VARCHAR(255) | Sí | NULL | — |
| `event_type` | VARCHAR(60) | Sí | NULL | — |
| `data_id` | VARCHAR(255) | Sí | NULL | ID del recurso notificado. |
| `external_reference` | VARCHAR(255) | Sí | NULL | Se completa tras consultar al proveedor. |
| `payload_hash` | VARCHAR(64) | No | — | SHA-256 del payload canónico. |
| `result` | VARCHAR(20) | No | `received` | `received`, `processing`, `processed`, `ignored`, `error`. |
| `attempts` | INTEGER | No | 1 | Entregas recibidas con esta clave. |
| `error_code` | VARCHAR(60) | Sí | NULL | — |
| `received_at` | TIMESTAMPTZ | No | now() | Primera recepción. |
| `last_attempt_at` | TIMESTAMPTZ | No | now() | — |
| `processed_at` | TIMESTAMPTZ | Sí | NULL | — |

**Constraints**: UNIQUE `(provider, dedupe_key)`; INDEX `(external_reference)`; INDEX `(result, last_attempt_at)`.

**Reglas**:
- Las notificaciones con firma inválida **no** se registran aquí (solo en el log de seguridad, FR-061), para que no bloqueen una entrega válida posterior con el mismo contenido.
- Solo `processed` e `ignored` provocan la respuesta `duplicate` sin reprocesar.
- `received`, `processing` y `error` **se reprocesan** en una entrega posterior. Procesar dos veces es seguro porque el negocio es idempotente.
- `result = processed` se escribe **en la misma transacción** que los cambios de negocio (§4.9). Por lo tanto, `processed` existe solo si el negocio se confirmó.

---

### 3.6 `email_outbox`

| Columna | Tipo | Nulo | Default | Descripción |
|---|---|---:|---|---|
| `id` | UUID | No | app | PK. |
| `payment_id` | UUID | No | — | FK → `payments.id` (RESTRICT). |
| `event_id` | UUID | No | — | FK → `events.id` (RESTRICT). |
| `recipient` | VARCHAR(254) | No | — | — |
| `template` | VARCHAR(50) | No | `ticket_purchase` | `ticket_purchase` (entradas del comprador) o `review_alert` (aviso al propietario, D-28: una fila por compra; `recipient = ALERT_EMAIL`; el `payload` no lleva datos del comprador). |
| `payload` | JSONB | No | — | Datos renderizables del evento (nombre, fecha u hora o "a confirmar", lugar) y de los tickets (enlaces de acceso); sin secretos. |
| `status` | VARCHAR(20) | No | `pending` | `pending`, `sending`, `sent`, `failed`, `failed_permanent`. |
| `attempts` | INTEGER | No | 0 | — |
| `locked_until` | TIMESTAMPTZ | Sí | NULL | Lease del envío en curso. |
| `last_error` | TEXT | Sí | NULL | Sin PII. |
| `last_error_code` | VARCHAR(60) | Sí | NULL | — |
| `resent_count` | INTEGER | No | 0 | Reenvíos manuales. |
| `sent_by` | VARCHAR(80) | Sí | NULL | Actor del último reenvío manual. |
| `next_attempt_at` | TIMESTAMPTZ | Sí | NULL | Backoff. |
| `sent_at` | TIMESTAMPTZ | Sí | NULL | — |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | now() | — |

**Constraints**: UNIQUE `(payment_id, template)`; INDEX `(status, next_attempt_at)`; INDEX `(status, locked_until)`; `ck_email_outbox_attempts`; `ck_email_outbox_status_valid`; `ck_email_outbox_lease`: `status <> 'sending' OR locked_until IS NOT NULL`.

**Toma y recuperación (FR-120)**:

```sql
UPDATE email_outbox
SET status = 'sending',
    locked_until = now() + make_interval(secs => :lease_seconds),
    attempts = attempts + 1
WHERE id = (
  SELECT id FROM email_outbox
  WHERE (status IN ('pending','failed') AND (next_attempt_at IS NULL OR next_attempt_at <= now()))
     OR (status = 'sending' AND locked_until < now())
  ORDER BY created_at
  FOR UPDATE SKIP LOCKED
  LIMIT 1
)
RETURNING id;
```

- Un `sending` con lease vencido (proceso caído) vuelve a ser elegible.
- La entrega es **al menos una vez**: si el proceso cae después de que el proveedor de email aceptó el mensaje y antes de marcar `sent`, puede haber un duplicado. Se minimiza con el lease y marcando `sent` inmediatamente después de la aceptación. Nunca se emiten tickets nuevos.
- Errores permanentes → `failed_permanent` (sin reintento automático); reenvío manual auditado (FR-110).

---

### 3.7 `payment_events`

| Columna | Tipo | Nulo | Descripción |
|---|---|---:|---|
| `id` | UUID | No | PK. |
| `payment_id` | UUID | No | FK → `payments.id` (RESTRICT). |
| `from_status` | VARCHAR(24) | Sí | — |
| `to_status` | VARCHAR(24) | No | Igual a `from_status` si solo se registra un intento o una revisión. |
| `provider_status` | VARCHAR(30) | Sí | — |
| `merchant_payment_id` | VARCHAR(255) | Sí | — |
| `source` | VARCHAR(30) | No | `webhook`, `reconciliation`, `reconciliation_sweep`, `expiration`, `admin`, `system`. |
| `actor_label` | VARCHAR(80) | Sí | Para `admin`. |
| `reason` | VARCHAR(255) | Sí | Código o motivo. |
| `created_at` | TIMESTAMPTZ | No | — |

Solo inserción. INDEX `(payment_id, created_at)`.

### 3.7b `refunds` y `refund_links` (migración 0004; S1, S2, D-29, D-30)

`refunds`: la cola de devoluciones que el sistema pide a Mercado Pago, **una fila por pago** (`uq_refunds_payment_id`).

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | UUID PK | También es el `X-Idempotency-Key` del pedido a Mercado Pago. |
| `payment_id`, `event_id` | UUID FK `RESTRICT` | Compra y evento. |
| `origin` | VARCHAR(20) | `event_cancelled` o `buyer_request` (CHECK). |
| `amount` | NUMERIC(12,2) > 0 | Lo que quedaba por devolver al encolarla. |
| `status` | VARCHAR(20) | `pending` → `submitted` → `completed` o `failed` (CHECK). |
| `attempts`, `next_attempt_at`, `locked_until` | INTEGER ≥ 0, TIMESTAMPTZ | Reintentos con backoff y lease del worker. |
| `provider_refund_id`, `last_error_code` | VARCHAR | Id de la devolución en Mercado Pago y último error (código de Mercado Pago, `HTTP_<n>`, `PROVIDER_UNREACHABLE`, `REFUND_REJECTED`, `PAYMENT_NOT_REFUNDABLE`, `REFUND_NOT_CONFIRMED`). |
| `submitted_at`, `completed_at`, `created_at`, `updated_at` | TIMESTAMPTZ | |

Índices: `ix_refunds_status_next_attempt_at` (cola del worker) e `ix_refunds_event_id_status` (resumen del panel).

`refund_links`: el enlace de un solo uso del pedido del comprador, **uno por pago** (un pedido nuevo lo reemplaza). Guarda solo `token_hash` (SHA-256 hex, UNIQUE, CHECK de formato), `expires_at` y `used_at`; el token en claro nunca se guarda.

El `downgrade` de 0004 se niega mientras haya devoluciones `pending`/`submitted` o pagos con los motivos de revisión nuevos.

### 3.8 `event_audit_log`

| Columna | Tipo | Nulo | Descripción |
|---|---|---:|---|
| `id` | UUID | No | PK. |
| `event_id` | UUID | Sí | FK → `events.id` (RESTRICT). Nulo solo en acciones de autenticación (`admin.login`, `admin.logout`), que no pertenecen a un evento. |
| `actor_label` | VARCHAR(80) | No | Identificador del actor según D-11, sin secreto. Con un secreto compartido, identifica solo la credencial. |
| `action` | VARCHAR(60) | No | `event.update`, `event.publish`, `event.sales`, `event.validation`, `event.capacity`, `ticket.cancel`, `payment.review`, `buyer_email_revealed`, `admin.login`, `admin.logout`, etc. |
| `before`, `after` | JSONB | Sí | — |
| `reason` | VARCHAR(255) | No | Obligatorio; en acciones de autenticación se usa `authentication`. |
| `created_at` | TIMESTAMPTZ | No | — |

Solo inserción. INDEX `(event_id, created_at)`.

### 3.9 Autenticación administrativa (D-11 opción 1, resuelta)

El panel administrativo es de uso exclusivo del propietario. El mecanismo está aprobado (D-11, 2026-11-06): **credencial única**.

- **No se crea una tabla de credenciales ni de usuarios.** El hash de la contraseña vive en la configuración del servidor (`ADMIN_CREDENTIAL_HASH`), nunca en la base de datos ni en Git. `ADMIN_USER` identifica la credencial.
- La sesión es una **cookie firmada** (`HttpOnly`, `Secure`, `SameSite=Strict`) con expiración absoluta e inactividad; el identificador de sesión se renueva al autenticar. No se persiste una tabla de sesiones.
- `event_audit_log.actor_label` registra la credencial (`admin`), sin secretos.
- Sin cuentas de comprador ni RBAC. La auditoría identifica la credencial, no a una persona (limitación aceptada en D-11).

Los parámetros concretos (algoritmo de hash, duración de sesión, límite de intentos) están en `decisions.md` D-11 y `operations.md` §2. Este diseño es derivado de la decisión, no una decisión nueva.

## 4. Algoritmos de dominio

### 4.1 Cálculo de precio

```text
Entrada: event, quantity, now
1. Validar is_published, sales_status = 'on_sale', ventana y datos obligatorios.
2. Validar 1 <= quantity <= event.max_tickets_per_purchase.
3. unit_price = event.price
4. subtotal = unit_price * quantity
5. total = subtotal
```

No hay descuentos, promociones ni entradas bonificadas en el MVP. El importe a cobrar es siempre `unit_price * quantity`.

### 4.2 Reserva de capacidad (inicio de compra)

```sql
BEGIN;
UPDATE events
SET reserved_quantity = reserved_quantity + :quantity, updated_at = now()
WHERE id = :event_id
  AND is_published AND sales_status = 'on_sale'
  AND capacity IS NOT NULL
  AND (sale_starts_at IS NULL OR sale_starts_at <= now())
  AND (sale_ends_at IS NULL OR sale_ends_at > now())
  AND reserved_quantity + sold_quantity + :quantity <= capacity;
-- rowcount = 0 => EVENT_NOT_ON_SALE (con `details.reason` SALE_NOT_STARTED / SALE_ENDED / PAUSED / CLOSED),
-- SOLD_OUT o CAPACITY_EXCEEDED. La clasificación se decide por una lectura de `sales_status`
-- y `reserved_quantity + sold_quantity` en la MISMA sentencia posterior dentro de la transacción
-- (READ COMMITTED: la lectura ve el último commit, no el de la sentencia anterior);
-- no se asume un snapshot único ni un nivel de aislamiento distinto.
INSERT INTO payments (..., status = 'pending', reservation_status = 'held',
                      expires_at = now() + :reservation_ttl);
COMMIT;
-- Fuera de la transacción: crear la preferencia con vigencia hasta expires_at (FR-118),
-- guardar preference_id y preference_expires_at.
```

- Si la creación de la preferencia falla, el pago queda `pending`/`held`; un reintento con la misma `Idempotency-Key` intenta crear la preferencia de nuevo; si nadie reintenta, la reserva se libera al vencer.
- **Reserva de 15 minutos (B-08)**: `:reservation_ttl` = 15 minutos. Si el pago no se completa en ese plazo, la compra vence (§4.4) y el comprador debe iniciar una compra nueva.
- **Guardas previas (D-26, P-04, P-05)**: antes del `UPDATE` se rechaza con `EVENT_NOT_ON_SALE` un evento `suspended` (`SUSPENDED`), sin `event_date` (`POSTPONED`) o pasado el corte de acceso (`SALE_ENDED`).
- **Medios de pago (D-18, D-25)**: solo se habilitan medios de **acreditación inmediata**, configurados en `MP_ALLOWED_PAYMENT_TYPES` (recomendado `credit_card,debit_card,prepaid_card`); el dinero en cuenta de Mercado Pago siempre se acepta. La preferencia usa `binary_mode = true`.
- **Límite (D-17)**: el único límite es `max_tickets_per_purchase = 5` por compra; no hay límite acumulado por comprador ni por correo, ni verificación de identidad.

### 4.3 Procesamiento de un estado verificado del proveedor

Usado por el webhook, por la reconciliación administrativa y por el barrido (un único algoritmo, FR-101, FR-119):

```text
Pre: provider_payment ya consultado al proveedor (fuera de la transacción).
BEGIN;
SELECT * FROM payments WHERE id = :external_reference FOR UPDATE;
-- Si no existe: resultado 'ignored'.
registrar payment_events del estado observado (siempre).

según provider_payment.status y payments.status (tabla §3.3.2):

caso approved y status IN ('pending','in_process'):
  si now > expires_at: aplicar primero el vencimiento (§4.4) en esta misma transacción
      y continuar con el caso "approved y status IN ('expired','rejected')".
  verificar external_reference, transaction_amount, currency_id contra el snapshot (FR-051, R19).
  si falla: review_required = true, review_reason = *_MISMATCH, provider_status = 'approved',
           review_opened_at = COALESCE(review_opened_at, now()),
           review_resolved_at = NULL, review_resolution = NULL; COMMIT; fin.
  Cuando fallan varias verificaciones a la vez, `review_flags` contiene todos los
  motivos y `review_reason` guarda el primero por precedencia
  REFERENCE_MISMATCH > AMOUNT_MISMATCH > CURRENCY_MISMATCH; la emisión se rechaza
  por la unión de `review_reason` y `review_flags`.
  UPDATE payments SET status = 'approved', reservation_status = 'converted',
         merchant_payment_id = :mp_id, approved_at = now(), provider_status = 'approved'
   WHERE id = :id AND reservation_status = 'held';
  si rowcount = 0: COMMIT; fin (otro proceso ganó).
  UPDATE events SET reserved_quantity = reserved_quantity - :q, sold_quantity = sold_quantity + :q
   WHERE id = :event_id AND reserved_quantity >= :q;
  si rowcount = 0: ROLLBACK; registrar incidente crítico de contadores; responder error (no emitir).
  INSERT tickets 1..q (UNIQUE (payment_id, ticket_sequence)).
  INSERT email_outbox ON CONFLICT (payment_id, template) DO NOTHING.

caso approved y status IN ('expired','rejected'):
  verificar referencia/importe/moneda contra el snapshot (FR-051, FR-054).
  UPDATE payments SET status = 'late_approved', late_approved_at = now(),
         merchant_payment_id = :mp_id, provider_status = 'approved',
         review_required = true, review_reason = 'LATE_APPROVAL',
         review_flags = <todos los motivos fallidos como [{"code": "AMOUNT_MISMATCH"}, ...]>,
         review_opened_at = COALESCE(review_opened_at, now()),
         review_resolved_at = NULL, review_resolution = NULL
   WHERE id = :id AND status IN ('expired','rejected');
  (sin tickets, sin cambios de capacidad; alerta FR-115)

caso approved y merchant_payment_id IS NOT NULL y merchant_payment_id = :mp_id:
  sin cambios (mismo pago del proveedor ya registrado).
caso approved y merchant_payment_id IS NOT NULL y merchant_payment_id <> :mp_id
     y status IN ('approved','partially_refunded','refunded','in_mediation',
                  'charged_back','late_approved') (cobro duplicado):
  -- Ya hay un cobro registrado con otra identidad. No se sobrescribe
  -- payments.merchant_payment_id: sigue siendo el del pago que determinó el
  -- estado actual (UNIQUE) y es la identidad del pago original.
  -- El segundo cobro se registra en payment_events, que es la trazabilidad:
  INSERT INTO payment_events (payment_id, from_status = status, to_status = status,
         provider_status = 'approved', merchant_payment_id = :mp_id_nuevo,
         source = :source, reason = 'DUPLICATE_CHARGE')
    -- idempotente: si ya existe un payment_events con ese merchant_payment_id y
    -- reason = 'DUPLICATE_CHARGE' para este pago, no se inserta otro.
  -- Resolución: un webhook `refunded` cuyo merchant_payment_id coincide con un
  -- payment_events reason = 'DUPLICATE_CHARGE' sin un DUPLICATE_CHARGE_RESOLVED
  -- posterior inserta payment_events (source = :source, merchant_payment_id = ese id,
  -- reason = 'DUPLICATE_CHARGE_RESOLVED', from_status = to_status = status).
  -- No cambia status, capacidad ni tickets: solo habilita close_review.
  UPDATE payments SET review_required = true,
         review_opened_at = COALESCE(review_opened_at, now()),
         review_resolved_at = NULL, review_resolution = NULL,
         review_reason = CASE WHEN review_reason IS NULL THEN 'DUPLICATE_CHARGE'
                              ELSE review_reason END,
         review_flags = CASE WHEN review_flags @> '[{"code": "DUPLICATE_CHARGE"}]'::jsonb
                              THEN review_flags
                              ELSE review_flags || '[{"code": "DUPLICATE_CHARGE"}]'::jsonb END
   WHERE id = :id;
  sin tickets, sin cambios de capacidad, sin cambios de reservation_status y sin tocar
    refunded_amount (la devolución del segundo cobro se hace en el proveedor y no es
    un reembolso de esta compra); alerta operativa.

otros casos: si el estado del proveedor no está mapeado en §3.3.1, ejecutar
  UPDATE payments SET review_required = true,
         review_reason = 'UNKNOWN_PROVIDER_STATUS', provider_status = :raw_status,
         review_opened_at = COALESCE(review_opened_at, now()),
         review_resolved_at = NULL, review_resolution = NULL
   WHERE id = :id;
  si el par (desde, hacia) no está listado en §3.3.2, ejecutar
  UPDATE payments SET review_required = true,
         review_reason = 'UNMAPPED_TRANSITION', provider_status = :raw_status,
         review_flags = review_flags || jsonb_build_array(
           jsonb_build_object('code', 'UNMAPPED_TRANSITION', 'from', :status_actual, 'to', :provider_status)),
         review_opened_at = COALESCE(review_opened_at, now()),
         review_resolved_at = NULL, review_resolution = NULL
   WHERE id = :id;
  en el resto, aplicar la fila correspondiente de §3.3.2.
UPDATE webhook_events SET result = 'processed' ... (si la fuente es un webhook).
COMMIT;
```

- La exclusión mutua es el lock de la fila del pago; la correctitud no depende de la lectura previa sino de las actualizaciones condicionales sobre `reservation_status` y `status`.
- Ninguna llamada HTTP al proveedor ocurre mientras se mantiene el lock.

### 4.4 Vencimiento de reservas

```sql
BEGIN;
SELECT ... FROM payments WHERE id = :id FOR UPDATE SKIP LOCKED;
UPDATE payments SET status = 'expired', reservation_status = 'released', expired_at = now()
WHERE id = :id AND reservation_status = 'held' AND status IN ('pending','in_process')
  AND expires_at < now();
-- rowcount = 0 => nada que hacer
UPDATE events SET reserved_quantity = reserved_quantity - :q
WHERE id = :event_id AND reserved_quantity >= :q;
-- rowcount = 0 => ROLLBACK de la transacción y registro de incidente crítico de contadores
-- (mismo tratamiento que §4.3: nunca se marca `expired` con la capacidad descuadrada).
INSERT INTO payment_events (... source = 'expiration' ...);
COMMIT;
```

- La limpieza y el procesamiento del proveedor compiten por la misma fila y la misma condición `reservation_status = 'held'`: solo uno gana.
- Si un pago aprobado llega después, se aplica `late_approved` (§4.3). **La expiración nunca impide detectar un cobro**, pero la compra vencida **nunca** se aprueba normalmente ni emite tickets (B-08).
- **Prevención (B-08)**: además de no aprobar por una notificación tardía, el sistema consulta el estado real del pago en el proveedor; ignorar la notificación no alcanza. En la medida que permita la integración, se impide completar un cobro asociado a una reserva vencida (la vigencia de la preferencia se alinea con `expires_at`, FR-118).
- **Cobro confirmado sobre compra vencida (excepcional)**: queda `late_approved`, sin tickets, sin reocupar capacidad y sin segunda compra automática; el administrador gestiona la devolución, que se registra y sigue D-06.
- La limpieza se ejecuta como comando idempotente (T022); su frecuencia es una decisión operativa (`operations.md` §6). Además, cada inicio de compra y cada procesamiento del proveedor aplican el vencimiento del pago que tocan.

### 4.5 Cambios posteriores a la aprobación (reembolsos, mediación, contracargos)

**Política aprobada (D-06, 2026-11-26)**:

| Situación | Devolución | Efecto en tickets/capacidad |
|---|---|---|
| Evento realizado | No por inasistencia; el comprador puede transferir o vender **fuera de la plataforma** (el sistema no implementa transferencia ni reventa). | Ninguno. |
| Evento suspendido (`occurrence_status = 'suspended'`) | Solo si el comprador la solicita; solo entradas no utilizadas; **nunca** masiva ni automática. | Solo al confirmarse el reembolso. |
| Evento postergado (`occurrence_status = 'postponed'`) | Las entradas siguen válidas para la nueva fecha; el comprador puede solicitar devolución. | Solo al confirmarse el reembolso. |
| Devolución solicitada, **no confirmada** por el proveedor | En curso. | **Sin cambios**: el ticket sigue válido y la capacidad sigue ocupada. |
| Devolución **confirmada** por el proveedor (`refunded`) | Completada. | Cancela los tickets `active`, invalida su QR y libera la capacidad (excepción explícita a B-04). |
| Contracargo o disputa | Gestión **manual**; se registra y se alerta. | **Sin** cancelación ni liberación automática; se espera resolución confirmada. |

**Mecanismo técnico**: registrar el estado del proveedor (§3.3.2), `refunded_amount`, `refunded_at`, `charged_back_at`, `payment_events`, `review_required` con su motivo, `review_opened_at` y alerta (FR-116). Al reabrir una revisión se limpian `review_resolved_at` y `review_resolution`. Las devoluciones duplicadas se evitan con idempotencia y con `payment_events` (`REFUND_REQUESTED`, `REFUND_DETECTED`, `REFUND_EFFECTS_APPLIED`).

**Efectos de la devolución confirmada (idempotente)**:

```sql
BEGIN;
SELECT * FROM payments WHERE id = :id FOR UPDATE;
-- Solo si la devolución está confirmada (provider_status = 'refunded' o REFUND_DETECTED)
-- y no existe aún payment_events reason = 'REFUND_EFFECTS_APPLIED' para este pago.
UPDATE tickets
SET status = 'cancelled', cancellation_reason = 'REFUND_CONFIRMED',
    cancelled_at = now(), capacity_released = true
WHERE payment_id = :id AND status = 'active';
-- :n = rowcount
UPDATE events SET sold_quantity = sold_quantity - :n
WHERE id = :event_id AND sold_quantity >= :n;
-- rowcount = 0 -> ROLLBACK e incidente crítico de contadores
INSERT INTO payment_events (payment_id, from_status = status, to_status = status,
       source = :source, reason = 'REFUND_EFFECTS_APPLIED');
COMMIT;
```

Los tickets `used` **no** se cancelan aquí (P-06: comportamiento por defecto vigente). Una devolución **parcial** abre revisión y el administrador elige qué entrada cancelar con la corrección manual (P-01, resuelto 2026-12-11).

**Corrección manual (T064)**: un administrador puede cancelar tickets de una compra con `reason` obligatorio y una decisión explícita por ticket: `release_capacity = true|false`. En la misma transacción: `UPDATE tickets SET status = 'cancelled', cancellation_reason = :reason, cancelled_at = now() WHERE id = :ticket_id AND payment_id = :payment_id AND status <> 'cancelled'`; solo si rowcount = 1 se registra `capacity_released = :release_capacity` y, cuando `release_capacity = true`, se deriva `:e = (SELECT event_id FROM tickets WHERE id = :ticket_id)` y se ejecuta `UPDATE events SET sold_quantity = sold_quantity - 1 WHERE id = :e AND sold_quantity >= 1` (rowcount = 0 → rollback e incidente). Un ticket `used` puede cancelarse (corrección) pero el administrador decide si libera capacidad. Todo se audita.

**Devoluciones automáticas (D-29, D-30; 2026-12-12)**. D-29 modifica la fila "nunca masiva ni automática" de la tabla anterior **solo** para un evento cancelado:

- **Cancelación** (`sales_status = 'cancelled'`): en la misma transacción que la cancela, cada compra `approved`, `late_approved` o `partially_refunded` (por lo que quede) recibe su fila en `refunds` (`origin = 'event_cancelled'`) y `REFUND_REQUESTED`. Las compras en `in_mediation`/`charged_back` no se devuelven (Mercado Pago retiene el dinero): abren la revisión `DISPUTE_NOT_REFUNDED` con alerta. La cancelación bloquea las compras **antes** que la fila del evento (orden de locks: pago, tickets, evento).
- **Aprobación después de cancelar**: una reserva retenida se libera sin tickets y la compra queda `late_approved` con la revisión `EVENT_CANCELLED`; un pago tardío de un evento cancelado recibe la misma revisión. En ambos casos se encola la devolución.
- **Pedido del comprador** (evento suspendido o postergado): enlace por email, confirmación y devolución automática (`origin = 'buyer_request'`; `contracts.md` §3.8-§3.10).
- **Worker** (`operations.md` §6): reclama una devolución con lease (`FOR UPDATE SKIP LOCKED`), llama a `POST /v1/payments/{id}/refunds` sin locks tomados (cuerpo vacío = total; `amount` = lo que queda de una parcial) y consulta el pago enseguida. La devolución se completa solo cuando Mercado Pago informa el pago `refunded`, a través del procesador compartido (§4.3), que aplica los efectos de esta sección una sola vez. Una devolución que el sistema pidió no abre la revisión `FULL_REFUND`. Errores definitivos (2063, 2024, 15016, 3024, 4293) → `failed` con revisión `REFUND_FAILED` y alerta; 4296 (ya devuelto) → espera el estado del proveedor; el resto se reintenta hasta 10 veces y después falla igual. Sin confirmación en 7 días → `failed` (`REFUND_NOT_CONFIRMED`).
- **Red de seguridad**: cada 10 minutos el worker encola la devolución de toda compra cobrada de un evento cancelado que no tenga fila en `refunds` (por ejemplo, una mediación resuelta a favor del vendedor después de la cancelación).

Límites de Mercado Pago que el sistema no puede saltear: solo devuelve pagos aprobados hace menos de 180 días y el vendedor necesita saldo disponible. P-01 a P-07 están resueltas o conservan su comportamiento por defecto; ver `decisions.md` §7.

### 4.6 Validación de QR

```sql
BEGIN;
SELECT t.id, t.event_id, t.status FROM tickets t WHERE t.qr_token = :qr_token FOR UPDATE;
-- inexistente => NOT_FOUND
-- scanner_event.validation_enabled = false => 409 VALIDATION_NOT_ENABLED (antes de leer el ticket)
-- t.event_id <> :scanner_event_id => WRONG_EVENT, sin cambios
UPDATE tickets SET status = 'used', used_at = now()
WHERE qr_token = :qr_token AND status = 'active' AND event_id = :scanner_event_id
RETURNING id;
-- rowcount = 0 => ALREADY_USED o CANCELLED
COMMIT;
```

### 4.7 Reconciliación de un pago (administrativa y barrido)

1. Un operador autenticado (o el barrido, T049) selecciona un pago local en **cualquier estado**.
2. El backend obtiene del proveedor los pagos asociados al `external_reference` (o el `merchant_payment_id` conocido); el método de búsqueda debe confirmarse en la documentación oficial (V-05).
3. Para cada pago del proveedor encontrado, aplica §4.3 dentro de su propia transacción.
4. Registra `payment_events` con `source = 'reconciliation'` (o `reconciliation_sweep`), actor y motivo; actualiza `last_reconciled_at`.
5. Es idempotente: repetirla no duplica tickets ni libera capacidad dos veces.
6. Nunca usa el estado mostrado por el navegador.

### 4.8 Resolución administrativa de una revisión

Endpoint `POST /v1/admin/payments/{id}/review` (contratos §3.5). Acciones:

| Acción | Precondición | Efecto | Bloqueada por |
|---|---|---|---|
| `annotate` | `review_required = true` | Agrega motivo; no cambia estado. | — |
| `mark_refund_requested` | Primero: si ya existe `REFUND_REQUESTED` sin `REFUND_DETECTED` posterior → `200 {"changed": false}`. Si no: `late_approved`, o post-aprobación con `occurrence_status IN ('suspended','postponed')` y sin tickets `used` | Registra que el propietario inició una devolución en el proveedor; la devolución real se detecta por webhook/reconciliación. Bajo el lock del pago inserta `payment_events` con `reason = 'REFUND_REQUESTED'`; el webhook que informa la devolución inserta `REFUND_DETECTED` y acumula `refunded_amount`/`refunded_at`. No cancela tickets ni libera capacidad todavía (D-06). Si el evento no está suspendido/postergado o hay tickets `used` → `409 PAYMENT_STATE_CONFLICT`. | — (habilitada por D-06). |
| `issue_tickets` | — | **No habilitada.** Responde siempre `409 PAYMENT_STATE_CONFLICT`; no emite tickets ni modifica capacidad. B-08 resuelta **no** autoriza la emisión tardía. | **B-08 resuelta (acción no disponible).** |
| `close_review` | Primero: si ya está cerrada (`review_required = false` y `review_resolution IS NOT NULL`) → `200 {"changed": false}`; si está emitida (`ISSUED`) → `409 PAYMENT_STATE_CONFLICT`. Si no: `review_required = true` y sin `DUPLICATE_CHARGE` pendiente | `review_required = false`, `review_resolved_at = now()`, `review_resolution = 'CLOSED'`, motivo obligatorio. Si el cobro duplicado sigue sin resolver → `409 DUPLICATE_CHARGE_UNRESOLVED`. | — |

Son idempotentes por estado las acciones con transición: repetir `close_review` o `mark_refund_requested` ya aplicados responde `200` con `changed: false` y no produce efecto adicional; `409 PAYMENT_STATE_CONFLICT` solo cuando el estado no admite la acción. `issue_tickets` **no está habilitada** y siempre responde `409 PAYMENT_STATE_CONFLICT` (B-08 resuelta). `annotate` **no** es idempotente: agrega una fila en `payment_events` por llamada y no devuelve `changed: false`. Todas quedan auditadas.

Un `review_reason = DUPLICATE_CHARGE` no habilita `issue_tickets` (la compra ya tiene sus tickets): la revisión se cierra con `close_review` una vez devuelto el segundo cobro en el proveedor. **Marca de resolución**: cuando el webhook informa un `refunded` cuyo `merchant_payment_id` coincide con el de un `payment_events` marcado `DUPLICATE_CHARGE` sin un `DUPLICATE_CHARGE_RESOLVED` posterior, inserta `payment_events` con `reason = 'DUPLICATE_CHARGE_RESOLVED'`. `close_review` considera pendiente el duplicado si existe `DUPLICATE_CHARGE` sin `DUPLICATE_CHARGE_RESOLVED` posterior; el cierre se audita con el `merchant_payment_id` duplicado como referencia.

### 4.9 Orden de procesamiento de un webhook

1. Verificar firma (FR-049). Inválida → `400 INVALID_SIGNATURE`; se escribe una entrada estructurada en el log de seguridad (sink de solo anexado, JSON con `event`, `route`, `ip` truncada a /24, `received_at` y el motivo), con la retención de `operations.md` §8 (D-19).
2. Calcular `dedupe_key`. En una transacción corta: `INSERT ... ON CONFLICT (provider, dedupe_key) DO UPDATE SET attempts = attempts + 1, last_attempt_at = now() RETURNING result`.
3. Si `result IN ('processed','ignored')` → responder `200 {"status":"duplicate"}`.
4. Marcar `processing` (commit).
5. Consultar el pago al proveedor (sin transacción abierta). Falla → marcar `error` con `error_code` y responder `500`.
6. Ejecutar §4.3, que en la misma transacción marca `processed` (o `ignored` si el pago no es nuestro).
7. Error de base de datos → rollback; en transacción separada marcar `error`; responder `500`.
8. Responder `200` solo después del commit.

La recuperación **no depende** de que el proveedor reintente: las notificaciones en `error` y los pagos `pending`/`in_process`/`expired` recientes son recorridos por el barrido de reconciliación (T049) y pueden reconciliarse manualmente (T041). El comportamiento de reintentos del proveedor debe confirmarse en su documentación (V-06).

## 5. Invariantes de integridad

1. `events.reserved_quantity >= 0` y `events.sold_quantity >= 0`.
2. `reserved_quantity + sold_quantity <= capacity` cuando `capacity` no es nula.
3. `capacity IS NULL` impide iniciar compras.
4. `payments.amount = unit_price * quantity = subtotal_amount`.
5. `reservation_status` sigue exactamente estas transiciones: `held → converted` (§4.3) y `held → released` (§4.4). Ambas son terminales; no existe `converted → released`, `released → converted` ni ninguna otra transición (`released → converted` solo era posible con `issue_tickets`, que no está habilitada por B-08). Ninguna transición se repite.
6. `events.reserved_quantity` = suma de `quantity` de pagos con `reservation_status = 'held'` del evento.
7. Solo hay tickets para pagos que alcanzaron `approved` por §4.3. Un pago `late_approved`, `pending`, `in_process`, `expired` o `rejected` tiene cero tickets.
8. La cantidad de tickets de un pago con tickets es igual a `payments.quantity`.
9. Cada ticket pertenece a un pago y a un evento coherentes; secuencia única por pago.
10. Un ticket no vuelve a `active`.
11. Un ticket `cancelled` no se valida.
12. `review_required` puede ser `true` en cualquier estado y nunca habilita la emisión.
13. Una devolución **confirmada** por el proveedor cancela los tickets `active` y libera su capacidad exactamente una vez (idempotente, §4.5). Ningún otro cambio del proveedor —devolución parcial, mediación, contracargo o cobro tardío— cancela tickets ni libera capacidad automáticamente.
14. `events.sold_quantity` = tickets `active` + tickets `used` + tickets `cancelled` con `capacity_released = false`, por evento.
15. Todo cambio de `events.capacity` queda registrado en `event_audit_log` y respeta la invariante 2.
16. `payments.status` y `tickets.status` tienen la misma representación en modelo, esquema y migraciones.
17. No se eliminan físicamente las entidades con historial; todas las FKs usan `RESTRICT`.
18. `email_outbox`: una fila por `(payment_id, template)`; `sending` siempre tiene `locked_until`.
19. `webhook_events.result = 'processed'` implica que los cambios de negocio de esa notificación se confirmaron.
20. Los efectos de una devolución confirmada se registran una sola vez (`REFUND_EFFECTS_APPLIED`) y no se aplican a tickets `used`.

## 6. Esquema inicial (base nueva)

> **No ejecutar en esta etapa.** `plan.md` remite a esta sección; no hay otro orden.

La base de datos es **nueva**: no hay migración de datos del proyecto original, no hay renombrados ni backfill (D-10, D-13).

1. Verificar `alembic heads` (una sola) y que la base esté vacía (T004). Si hay datos o varias cabezas, abortar.
2. Crear `events` con §3.1 completo, incluida `capacity` nullable, `occurrence_status` (default `scheduled`) y todos sus CHECK.
3. Crear `payments` (§3.3, sin columnas de promociones), `tickets` (§3.4), `webhook_events` (§3.5), `email_outbox` (§3.6), `payment_events` (§3.7) y `event_audit_log` (§3.8). `refunds` y `refund_links` (§3.7b) llegan con la migración 0004.
4. Todas las FKs con `ON DELETE RESTRICT`; crear los UNIQUE e índices de §3.
5. `payments.status`: una sola representación en modelo, esquema y migración (`VARCHAR(24)` + CHECK recomendado). Verificar el tipo real en PostgreSQL (T004, T014).
5b. Habilitar las extensiones `unaccent` y `pg_trgm`; crear la función wrapper `IMMUTABLE` (`immutable_unaccent(text)`) y los índices de expresión sobre `payments`: `lower(immutable_unaccent(buyer_name))` y `lower(immutable_unaccent(buyer_lastname))` con GIN `gin_trgm_ops` para la búsqueda parcial `q` de `contracts.md` §7.9 (T014). El índice sobre `events.name` no participa de esa búsqueda.
6. El evento inicial se inserta en `draft` (`is_published = false`) solo cuando el propietario confirme sus datos. Sin datos confirmados no se inserta ni se publica.
7. Verificar las invariantes de §5 sobre la base vacía y con una compra de prueba; ejecutar `downgrade`/`upgrade` en base aislada; verificar una sola cabeza.

**Reglas**: no se importan datos del proyecto original; abortar si la base no está vacía o si `alembic heads` devuelve más de una cabeza; no ejecutar sobre producción durante el desarrollo.
## 7. Consultas clave

### Disponibilidad

```sql
SELECT capacity, reserved_quantity, sold_quantity,
       CASE WHEN capacity IS NULL THEN NULL
            ELSE capacity - reserved_quantity - sold_quantity END AS available
FROM events WHERE id = :event_id;
```

`available = 0` se presenta como "agotado"; no se persiste.

### Conciliación de capacidad

```sql
SELECT e.id, e.capacity, e.reserved_quantity, e.sold_quantity,
  (SELECT COALESCE(SUM(p.quantity),0) FROM payments p
    WHERE p.event_id = e.id AND p.reservation_status = 'held') AS held_units,
  (SELECT COUNT(*) FROM tickets t
    WHERE t.event_id = e.id
      AND (t.status IN ('active','used') OR (t.status = 'cancelled' AND NOT t.capacity_released))) AS sold_units
FROM events e;
```

`reserved_quantity` debe igualar `held_units` y `sold_quantity` debe igualar `sold_units`. Las diferencias son incidentes críticos.

### Revisiones abiertas

```sql
SELECT id, status, review_reason, review_opened_at FROM payments
WHERE review_required ORDER BY review_opened_at;
```

### Devoluciones solicitadas sin confirmar

```sql
SELECT p.id, p.status, p.refunded_amount, p.review_reason
FROM payments p
WHERE EXISTS (SELECT 1 FROM payment_events e
              WHERE e.payment_id = p.id AND e.reason = 'REFUND_REQUESTED')
  AND NOT EXISTS (SELECT 1 FROM payment_events e
                  WHERE e.payment_id = p.id AND e.reason = 'REFUND_DETECTED')
ORDER BY p.updated_at;
```

Mientras la devolución no esté confirmada, los tickets siguen `active` y la capacidad sigue ocupada (D-06).

### Compradores (panel administrativo, FR-127)

```sql
SELECT p.id AS payment_id, p.buyer_name, p.buyer_lastname, p.buyer_email,
       p.created_at, p.quantity, p.status AS payment_status,
       COUNT(*) FILTER (WHERE t.status = 'active')    AS active_tickets,
       COUNT(*) FILTER (WHERE t.status = 'used')      AS used_tickets,
       COUNT(*) FILTER (WHERE t.status = 'cancelled') AS cancelled_tickets
FROM payments p
LEFT JOIN tickets t ON t.payment_id = p.id
WHERE p.event_id = :event_id
GROUP BY p.id
ORDER BY p.created_at DESC
LIMIT :limit OFFSET :offset;
```

La API devuelve `buyer_email_masked` por defecto (FR-128). Con `reveal_email=true` y un `reason` no vacío, la **misma respuesta de listado** incluye `buyer_email` completo y se registra `buyer_email_revealed` en `event_audit_log`; no existe un endpoint de detalle separado.

## 8. Base nueva y compatibilidad

- La base de datos es nueva: no contiene eventos, pagos, tickets ni compradores del proyecto original (D-10).
- El proyecto original (Festival Wachín) permanece **intacto y separado**; no se modifica, no se migra y no se le retiran rutas (D-13).
- `001-compra-entrada` se conserva como registro histórico de solo lectura.
- No existen rutas legacy en la base nueva; las rutas del MVP se definen en `contracts.md`.
- El evento inicial no se crea con datos inventados: nombre, fecha, hora, lugar, precio y capacidad quedan pendientes hasta que el propietario los confirme.
## 9. Preguntas para el revisor

1. ¿El conjunto de estados de §3.3.2 cubre todas las transiciones necesarias? (El cobro duplicado quedó documentado en la fila correspondiente de §3.3.2 y en §4.3; `late_approved` en §4.3/§4.8. Se pide confirmación del revisor, no una decisión nueva.)
2. ¿La semántica "un intento rechazado no cierra la compra mientras la reserva esté retenida" es adecuada (V-04)?
3. ¿Hace falta una restricción entre tablas para `ticket.event_id = payment.event_id` o alcanza la verificación en el servicio? **Resuelto**: la base la impone con el trigger `trg_tickets_event_matches_payment` (migración `0001`).
4. ¿Es correcto que `webhook_events` no sea la garantía de idempotencia y que los estados `error`/`processing` se reprocesen?
5. ¿El lease del outbox y la semántica "al menos una vez" son aceptables?
6. Decisiones del propietario: D-06, D-16, D-17, D-18 y B-08 están **resueltas** (2026-11-26) y reflejadas aquí (§3.1, §3.4, §4.2, §4.5, §4.8). Los pendientes derivados de `decisions.md` §7 se resolvieron el 2026-12-11 y el 2026-12-12 (P-02 y P-03 con D-29 y D-30, reflejadas en §3.7b y §4.5). D-10, D-11 y D-13 están resueltas: base nueva sin importación, proyecto original intacto y credencial administrativa única (§3.9).
