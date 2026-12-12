# API Contracts: Plataforma de Ticketing Multi-Evento

**Estado**: Contratos propuestos para revisión (segunda corrección, 2026-10-27; revisión T009 2026-11-08). No implementados.
**Base URL**: `/v1`
**Formato**: JSON UTF-8, salvo imágenes PNG.
**Autoridad**: este documento define el contrato esperado; el código actual no lo cumple todavía. Los nombres de campos de la API pueden diferir de las columnas de `data-model.md`; la correspondencia está en §1.8.

## 1. Convenciones

### 1.1 Identificadores y fechas

- UUID en formato canónico.
- Fechas de evento: `YYYY-MM-DD`. Horas: `HH:MM:SS`. Solo pueden ser `null` en la API administrativa (los eventos públicos siempre las tienen, FR-122).
- Zona horaria: nombre IANA.
- Timestamps técnicos: ISO 8601 UTC con sufijo `Z`.
- Importes: **cadena decimal** con dos decimales (`"10000.00"`). Los valores de los ejemplos son ilustrativos; ARS 10.000 es solo un valor de referencia provisional (D-03).
- Moneda: ISO 4217, `"ARS"` para el objetivo inmediato.

### 1.2 Envelope de error

```json
{
  "error": "La cantidad supera el máximo permitido",
  "code": "INVALID_QUANTITY",
  "details": {
    "max_tickets_per_purchase": 5
  }
}
```

- `error`: mensaje apto para el usuario, sin PII ni secretos.
- `code`: código estable.
- `details`: opcional; nunca incluye secretos.

Los errores de validación de FastAPI se normalizan a `400 BAD_REQUEST` con el mismo envelope.

### 1.3 Códigos de error

| HTTP | Código | Cuándo |
|---:|---|---|
| 400 | `BAD_REQUEST` | JSON inválido, UUID inválido, validación general, campos prohibidos (`price`, `total`). |
| 400 | `INVALID_QUANTITY` | Cantidad fuera de rango. |
| 400 | `INVALID_NAME` | Nombre/apellido vacío tras el recorte o con caracteres no permitidos. |
| 400 | `INVALID_EMAIL` | Email inválido. |
| 400 | `INVALID_SIGNATURE` | Firma de webhook ausente o inválida. |
| 400 | `MISSING_REASON` | Operación con `reason` obligatorio que no lo incluye: `reveal_email=true` (§7.9), `PATCH` (§7.2), acciones de revisión (§3.5) y cancelación de tickets (§3.7). |
| 400 | `INVALID_REASON` | `reason` vacío o mayor a 255 caracteres en cualquiera de esas operaciones. |
| 401 | `UNAUTHORIZED` | Falta credencial o es inválida. |
| 401 | `INVALID_CREDENTIALS` | Credencial administrativa incorrecta en `POST /v1/admin/session` (respuesta uniforme, sin distinguir usuario de contraseña). |
| 403 | `FORBIDDEN` | Credencial válida sin permiso. |
| 404 | `NOT_FOUND` | Evento inexistente o no publicado (rutas públicas), pago o ticket inexistente. |
| 409 | `IDEMPOTENCY_CONFLICT` | Misma clave, payload distinto. |
| 409 | `PAYMENT_EXPIRED` | La clave corresponde a una compra cuya reserva ya no está retenida. |
| 409 | `EVENT_REQUIRED` | Falta `event_slug` y no hay exactamente un evento `on_sale` publicado (MVP). |
| 409 | `EVENT_CONTEXT_REQUIRED` | Scanner sin contexto de evento. |
| 409 | `VALIDATION_NOT_ENABLED` | El evento del scanner no tiene `validation_enabled = true`. |
| 409 | `EVENT_NOT_ON_SALE` | Evento no en venta, pausado, cerrado o fuera de ventana (`details.reason` = `PAUSED`, `SALE_NOT_STARTED`, `SALE_ENDED`, `CLOSED`, `CANCELLED` (evento cancelado: las devoluciones son automáticas, D-29), `SUSPENDED` (evento suspendido, D-26) o `POSTPONED` (postergado sin fecha nueva, P-05)). Pasado el corte de acceso (P-04) también responde `SALE_ENDED`. |
| 409 | `CAPACITY_EXCEEDED` | No hay disponibilidad suficiente. |
| 409 | `SOLD_OUT` | Disponibilidad cero. |
| 409 | `VERSION_CONFLICT` | Edición concurrente de configuración. |
| 409 | `SALES_STATUS_CONFLICT` | Acción de publicación incompatible con el `sales_status` actual (§7.3). |
| 409 | `PAYMENT_STATE_CONFLICT` | Acción no permitida para el estado actual del pago, incluida `issue_tickets` (no habilitada por B-08) y una devolución no elegible. |
| 409 | `REVIEW_POLICY_PENDING` | **No se produce en el MVP**: D-06 y B-08 están resueltas (2026-11-26). Se conserva el código por compatibilidad; ninguna acción lo devuelve. |
| 409 | `DUPLICATE_CHARGE_UNRESOLVED` | `close_review` sobre una revisión con `DUPLICATE_CHARGE` sin resolver (FR-115). |
| 409 | `EMAIL_IN_PROGRESS` | Reenvío solicitado mientras hay un envío con lease vigente. |
| 409 | `EMAIL_ALREADY_SENT` | Reenvío sobre un envío ya entregado sin `force: true`. |
| 409 | `CAPACITY_BELOW_COMMITTED` | La capacidad nueva sería menor que `reserved_quantity + sold_quantity`. |
| 409 | `EVENT_ALREADY_PUBLISHED` | Reservado, sin uso desde D-24 (2026-11-30): se admiten varios eventos publicados. |
| 409 | `REFUNDS_NOT_OPEN` | Pedido de devolución sobre un evento que no está suspendido ni postergado, está cancelado o ya pasó el corte de acceso (§3.8). |
| 409 | `REFUND_NOT_ELIGIBLE` | Confirmación de un enlace de devolución cuya compra ya no se puede devolver (§3.10): `details.reason` = `TICKETS_USED`, `EVENT_NOT_ELIGIBLE`, `ACCESS_ENDED` o `PAYMENT_NOT_REFUNDABLE`. |
| 405 | `METHOD_NOT_ALLOWED` | Método HTTP no admitido por una ruta existente. |
| 410 | `REFUND_LINK_EXPIRED` | Enlace de devolución vencido (§3.9, §3.10). |
| 410 | `TICKET_ACCESS_ENDED` | Vista o QR de un ticket que ya no da acceso (§5.1): `details.reason` = `EVENT_ENDED` (pasó el fin del día siguiente al evento, P-04) o `REFUNDED` (cancelado por devolución confirmada). |
| 422 | `MISSING_EVENT_DATA` | Faltan datos para publicar o abrir venta. |
| 422 | `INVALID_EVENT_DATA` | Dato inválido en una actualización administrativa. |
| 422 | `PAYMENT_VERIFICATION_FAILED` | Referencia, importe o moneda no coinciden con el snapshot al intentar emitir. |
| 429 | `RATE_LIMITED` | Límite de tasa excedido. |
| 500 | `INTERNAL_ERROR` | Error no controlado. |
| 502 | `PAYMENT_PROVIDER_ERROR` | Falla de Mercado Pago. |

**Precedencia en el inicio de compra** (se evalúa en este orden y se devuelve el primer fallo): `401`/`403` de sesión → `404 NOT_FOUND` de evento → `400` de validación de payload (`BAD_REQUEST`, `INVALID_QUANTITY`, `INVALID_NAME`, `INVALID_EMAIL`) → `409 IDEMPOTENCY_CONFLICT` → `409 EVENT_NOT_ON_SALE` → `409 PAYMENT_EXPIRED` de preferencia/ventana → `SOLD_OUT` si la disponibilidad es exactamente 0 → `CAPACITY_EXCEEDED` si es mayor que 0 pero menor que la cantidad solicitada. Nunca se devuelven `SOLD_OUT` y `CAPACITY_EXCEEDED` juntos.

### 1.4 Idempotencia de inicio de compra

- Header obligatorio: `Idempotency-Key: <UUID>`; clave **global y única**.
- Misma clave + mismo payload canónico (`event_slug`, nombre, apellido, email normalizado, cantidad, `companion_names` si se enviaron —mismos elementos en el mismo orden, incluidos los `null`—):
  - reserva retenida (`held`): devuelve el mismo pago; reutiliza la preferencia si existe y está vigente; si no existe, la crea desde el snapshot con vigencia hasta `expires_at`;
  - reserva no retenida: `409 PAYMENT_EXPIRED` (el cliente inicia un intento nuevo con otra clave).
- Misma clave + payload distinto: `409 IDEMPOTENCY_CONFLICT`.
- El backend guarda `idempotency_payload_hash`. Una violación de unicidad concurrente se traduce en la respuesta idempotente, no en `500`.

#### 1.4.1 Persistencia de la clave en el cliente

La clave identifica **un intento lógico de compra**. Se reutiliza en dobles clics, reintentos de red y recargas dentro del mismo intento.

| Opción | Ventajas | Riesgos | Recomendación |
|---|---|---|---|
| `sessionStorage` | Persiste recargas de la pestaña; se limpia al cerrar. | No cubre otra pestaña. | **Recomendada** para el MVP, junto con bloqueo de doble clic. |
| `localStorage` con TTL | Cubre cierre y varias pestañas. | Persistencia más larga; riesgo de reutilización errónea. | Válida si se asocia a `event_slug` + hash del carrito y se invalida al completar o al cambiar el carrito. |
| Estado en memoria | Privacidad. | Se pierde al recargar. | Insuficiente sola. |

Reglas: clave nueva al iniciar un intento explícito o cambiar el carrito; no se persisten datos personales junto con la clave; ante `IDEMPOTENCY_CONFLICT` o `PAYMENT_EXPIRED` el cliente inicia un intento nuevo.

### 1.5 Autenticación

| Contexto | Transporte | Mecanismo |
|---|---|---|
| Público | — | Sin autenticación. |
| Scanner | `Authorization: Bearer <credencial-scanner>` | `SCANNER_SECRET`. |
| Administración | Cookie de sesión firmada | **D-11 resuelta (2026-11-06)**: credencial única (`ADMIN_USER` + `ADMIN_CREDENTIAL_HASH`); cookie `HttpOnly`, `Secure`, `SameSite=Strict`, expiración absoluta ≤ 12 h e inactividad ≤ 30 min; renovación del identificador al autenticar. |
| Webhook | Firma del proveedor | Sin Bearer. |

- Comparación en tiempo constante.
- La autenticación administrativa (usuario y contraseña con hash) es distinta de la del scanner; no se acepta la credencial del scanner en rutas administrativas.
- En `staging`/`production` no se aceptan valores vacíos ni de ejemplo (FR-124).

### 1.6 Rate limiting

| Endpoint | Límite propuesto |
|---|---|
| `POST /v1/payments/start` | 60/min por IP + 5/min por email (`RATE_LIMIT_PURCHASE_IP`, `RATE_LIMIT_PURCHASE_EMAIL`). |
| `GET /v1/payments/{id}/status` | 300/min por IP (`RATE_LIMIT_PUBLIC_IP`). |
| `POST /v1/events/{slug}/tickets/{qr_token}/validate` | 120/min por credencial (`RATE_LIMIT_SCANNER`). |
| `POST /v1/tickets/{qr_token}/validate` sin `event_slug` | Sin límite propio: responde siempre `409 EVENT_CONTEXT_REQUIRED` sin leer la base. |
| `/v1/admin/...` | 60/min por sesión (`RATE_LIMIT_ADMIN`). |
| `GET /v1/tickets/{access_token}` y `/qr.png` | 300/min por IP (`RATE_LIMIT_PUBLIC_IP`). |
| `POST /v1/events/{slug}/refund-requests` | 5/min por IP + 3/**hora** por email (`RATE_LIMIT_REFUND_REQUEST_IP`, `RATE_LIMIT_REFUND_REQUEST_EMAIL`; A6). |
| `GET /v1/refund-requests/{token}` y `/confirm` | 30/min por IP, un contador compartido (`RATE_LIMIT_REFUND_CONFIRM_IP`). |

Respuesta `429` con `RATE_LIMITED` y `Retry-After` (segundos). Valores aprobados por el propietario el 2026-12-11 (D-27) y configurables. La vista del ticket y el estado del pago usan 300/min porque muchos teléfonos comparten la IP pública del lugar o de la red móvil. Los contadores viven en cada proceso: con dos procesos de la API el límite efectivo puede duplicarse. La IP del cliente se toma de `X-Forwarded-For` solo cuando la conexión viene de un proxy de confianza (Caddy en la red privada). Sin Redis ni API gateway obligatorios.

### 1.7 Headers de seguridad y caché

- Respuestas con PII o tokens: `Cache-Control: no-store`, `Pragma: no-cache`.
- Vista de ticket y QR: `Referrer-Policy: no-referrer`.
- `X-Content-Type-Options: nosniff`.
- Toda respuesta lleva `X-Request-ID`, generado por el servidor; el mismo valor figura en los logs de esa solicitud para soporte.
- No registrar `qr_token`, `access_token`, emails completos ni secretos en logs (incluidos logs de acceso; las rutas con `access_token` deben enmascararse).

### 1.8 Correspondencia API ↔ modelo

| Campo API | Columna |
|---|---|
| `subtotal` | `payments.subtotal_amount` |
| `total` | `payments.amount` |
| `venue.name` / `venue.address` / `venue.city` (público) | `events.venue_name` / `venue_address` / `city` |
| `theme` (público) | `events.theme_config` (subconjunto permitido) |
| `available` | `capacity - reserved_quantity - sold_quantity` |
| `sold_out` | `available = 0` (derivado) |

La API administrativa usa los nombres de columna.

---

## 2. Catálogo público de eventos

### 2.1 `GET /v1/events`

Lista eventos con `is_published = true`. Forma parte del MVP (US6, T080). Desde D-24 (2026-11-30) puede devolver varios eventos publicados, ordenados por `event_date`, `start_time` y `slug`. La respuesta incluye además `limit` y `offset`.

**Query**: `limit` (1..50, default 20), `offset` (>= 0), `sales_status` (`on_sale`, `paused`, `closed`).

**Respuesta `200`** (ejemplo con datos sintéticos de un evento publicado; no son datos comerciales confirmados):

```json
{
  "items": [
    {
      "slug": "evento-ejemplo",
      "name": "Evento de ejemplo",
      "short_description": null,
      "event_date": "2026-12-12",
      "start_time": "20:00:00",
      "timezone": "America/Argentina/Buenos_Aires",
      "venue": {"name": "Lugar de ejemplo", "address": null, "city": null},
      "price": "10000.00",
      "currency": "ARS",
      "available": 120,
      "sold_out": false,
      "max_tickets_per_purchase": 5,
      "sales_status": "on_sale",
      "sale_starts_at": null,
      "sale_ends_at": null,
      "hero_image_url": null,
      "refund_requests_open": false
    }
  ],
  "total": 1
}
```

- `refund_requests_open` es `true` cuando el evento está suspendido o postergado (con o sin fecha nueva), no está cancelado y no pasó el corte de acceso (P-04). Con `true`, la ticketera muestra a todos el botón para pedir la devolución (S2, D-30). Un evento cancelado devuelve el dinero automáticamente y no lo muestra (S1, D-29).
- No incluye `capacity`, `reserved_quantity`, `sold_quantity`, `version` ni `validation_enabled`.
- No existe campo `promotion`: el MVP no implementa promociones (D-05, D-12 fuera del MVP).

### 2.2 `GET /v1/events/{slug}`

Detalle de un evento publicado. Mismos campos que §2.1 más `description`, `theme`, `terms_text`.

- `404 NOT_FOUND` si el evento no existe **o no está publicado** (FR-122). No se distingue entre ambos casos.

### 2.3 Ruta raíz `GET /`

En el MVP, `GET /` muestra el evento publicado o un estado "sin eventos publicados". La ruta estable es `/events/{slug}`.

---

## 3. Compra y pagos

### 3.1 `POST /v1/payments/start`

**Headers**: `Content-Type: application/json`; `Idempotency-Key` (obligatorio).

**Request**:

```json
{
  "event_slug": "evento-ejemplo",
  "buyer_name": "Ana",
  "buyer_lastname": "Pérez",
  "buyer_email": "ana@example.com",
  "quantity": 2,
  "companion_names": ["Juan", null]
}
```

| Campo | Obligatorio | Reglas |
|---|---|---|
| `event_slug` | Opcional en el MVP: si falta y hay exactamente un evento `on_sale` y publicado, se usa ese; si no, `409 EVENT_REQUIRED`. | Evento publicado y en venta (`on_sale`). |
| `buyer_name`, `buyer_lastname` | Sí | Se recortan antes de validar; 1..100; letras y espacios; no vacíos. |
| `buyer_email` | Sí | Email válido, máx. 254, normalizado a minúsculas. |
| `quantity` | Sí | 1..`max_tickets_per_purchase` (FR-018). |
| `companion_names` | No | Opcional (D-22). Si se envía, debe tener exactamente `quantity` elementos; cada elemento es `null` o un nombre de 1..100. Se asigna por `ticket_sequence`. |

- `price` o `total` en el body → `400 BAD_REQUEST`. Otros campos desconocidos se ignoran.

**Respuesta `200`** (también para reintento idempotente con reserva retenida):

```json
{
  "payment_id": "1b4e28ba-2fa1-4d3b-a3f5-ef19b7f3a0c2",
  "preference_id": "1234567890",
  "payment_url": "https://www.mercadopago.com.ar/checkout/v1/redirect?pref_id=...",
  "quantity": 2,
  "unit_price": "10000.00",
  "subtotal": "20000.00",
  "total": "20000.00",
  "currency": "ARS",
  "expires_at": "2026-10-25T18:45:00Z"
}
```

- La preferencia se crea con el snapshot, con vigencia que no excede `expires_at` y con los medios de pago configurados (FR-118, D-18).

**Errores**: `400 INVALID_QUANTITY | INVALID_NAME | INVALID_EMAIL | BAD_REQUEST`; `404 NOT_FOUND`; `409 EVENT_NOT_ON_SALE | CAPACITY_EXCEEDED | SOLD_OUT | IDEMPOTENCY_CONFLICT | PAYMENT_EXPIRED | EVENT_REQUIRED`; `429`; `502 PAYMENT_PROVIDER_ERROR`.

**Efecto transaccional** (`data-model.md` §4.2): reserva y pago `pending`/`held` en una transacción; preferencia fuera de ella. Si la preferencia falla: `502`, la reserva sigue retenida hasta reintento o vencimiento. No se emiten tickets.

### 3.2 `GET /v1/payments/{payment_id}/status`

Lee el **estado local**. No consulta al proveedor ni aprueba nada.

**Respuesta `200`**:

```json
{
  "payment_id": "1b4e28ba-2fa1-4d3b-a3f5-ef19b7f3a0c2",
  "status": "processing",
  "quantity": 2,
  "total": "20000.00",
  "currency": "ARS",
  "created_at": "2026-10-25T18:30:00Z",
  "expires_at": "2026-10-25T18:45:00Z",
  "approved_at": null
}
```

`status` público (sin exponer estados internos):

| Público | Estados locales |
|---|---|
| `under_review` | `late_approved`, o cualquier estado con `review_required = true` y sin tickets (**precede a las filas siguientes**) |
| `pending` | `pending` sin `review_required` |
| `processing` | `in_process` |
| `approved` | `approved` |
| `rejected` | `rejected` |
| `expired` | `expired` |
| `error` | error interno de verificación o de webhook, reintentable; se deriva cuando el pago está en `pending`/`in_process` y el último `webhook_events` con `external_reference = payments.id::text` (no nulo) tiene `result = 'error'` (`ORDER BY last_attempt_at DESC LIMIT 1`) y no existe un `payment_events` con `created_at > ese last_attempt_at` para el mismo `payment_id` (ningún estado verificado posterior al último intento fallido). **Precede a `pending` y `processing`.** No hay estado nuevo en `payments`. |
| `refunded` | `partially_refunded`, `refunded`, `in_mediation`, `charged_back` |

- Orden de evaluación: `under_review` → `error` → `refunded` → `approved` → `processing` → `pending`. Un pago `pending` o `in_process` con `review_required = true` y sin tickets se muestra siempre como `under_review`, nunca como `pending`, `processing` ni `error`. Caso de prueba obligatorio: un `late_approved` que pasa a `in_mediation` (cero tickets) se muestra `under_review`, nunca `refunded`; al cerrarse la revisión sin emisión (`close_review`) sigue sin ser `approved`.

- `under_review` se muestra con un mensaje del estilo "Estamos verificando tu pago; te contactaremos" (FR-046), sin prometer entradas ni devolución.
- No incluye email, nombre, tokens, `preference_id` ni motivos de revisión.
- `404` si no existe; `429` si se excede el límite.

### 3.3 `POST /v1/admin/payments/{payment_id}/reconcile`

**Auth**: credencial de administración (D-11).

**Request**: `{"reason": "Webhook no recibido; verificación solicitada"}`.

**Reglas**:
- Admite pagos en **cualquier estado** (FR-101). No hay `409` por estado.
- Consulta al proveedor los pagos asociados a la compra (método a confirmar, V-05) y aplica `data-model.md` §4.3 a cada uno.
- Idempotente: repetir no duplica tickets ni libera capacidad dos veces.
- Registra `payment_events` con `source = 'reconciliation'`, actor y motivo.
- `502 PAYMENT_PROVIDER_ERROR` si el proveedor no responde.

**Respuesta `200`**:

```json
{
  "payment_id": "1b4e28ba-2fa1-4d3b-a3f5-ef19b7f3a0c2",
  "status": "late_approved",
  "provider_status": "approved",
  "review_required": true,
  "review_reason": "LATE_APPROVAL",
  "tickets_issued": 0,
  "changed": true,
  "reconciled_at": "2026-10-25T19:10:00Z"
}
```

### 3.4 `POST /v1/admin/payments/{payment_id}/resend-email`

**Auth**: sesión de administrador (D-11).

**Request**: `{"reason": "El comprador informó que no recibió el email", "force": false}`.

| Estado del outbox | Resultado |
|---|---|
| `pending` (sin envío en curso) | No-op idempotente: `200` con `email_status = "pending"` y `changed: false`; no se audita como reenvío ni se incrementa `resent_count` |
| `sending` con lease vigente | `409 EMAIL_IN_PROGRESS` (envío en curso) |
| `sending` con lease vencido | Se reencola (`pending`) y se audita |
| `failed`, `failed_permanent` | Se reencola, se audita, `resent_count += 1` |
| `sent` sin `force: true` | `409 EMAIL_ALREADY_SENT` |
| `sent` con `force: true` | Se reencola, se audita, `resent_count += 1` |
| Pago sin tickets | `409 PAYMENT_STATE_CONFLICT` |

- El email se arma de nuevo con los datos actuales del evento y solo con las entradas que siguen válidas; si no queda ninguna, responde `409 PAYMENT_STATE_CONFLICT`.
- No emite tickets ni crea filas nuevas de outbox (reutiliza la fila `(payment_id, template)`). Al reencolar reinicia `attempts`, el backoff y el último error (un `failed_permanent` vuelve a tener todos sus intentos) y registra `payment_events` con `reason = 'EMAIL_RESENT: <motivo>'`, `source = 'admin'` y actor.
- Anotar (`annotate`) y registrar una devolución solicitada (`mark_refund_requested`) se persisten como filas de `payment_events` con actor y motivo.
- El destinatario se toma del pago, no del request.
- La respuesta nunca revela el destinatario ni el contenido del mensaje.

**Respuesta `200`**: `{"payment_id": "...", "email_status": "pending", "changed": true, "requeued_at": "2026-10-25T19:20:00Z"}`. En el caso `pending` sin envío en curso: `{"payment_id": "...", "email_status": "pending", "changed": false}` (sin `requeued_at`).

### 3.5 `POST /v1/admin/payments/{payment_id}/review`

Resolución administrativa de revisiones (`data-model.md` §4.8).

**Auth**: sesión de administrador (D-11).

**Request**:

```json
{
  "action": "close_review",
  "reason": "Pago tardío; se gestiona devolución"
}
```

| `action` | Precondición | Resultado |
|---|---|---|
| `annotate` | `review_required = true` | `200`; agrega nota. |
| `mark_refund_requested` | Primero la rama idempotente: `REFUND_REQUESTED` sin `REFUND_DETECTED` posterior → `200 {"changed": false}`. Si no: `late_approved`, o post-aprobación con `occurrence_status IN ('suspended','postponed')` y sin tickets `used` | `200`; registra el inicio de una devolución en el proveedor. No cancela tickets ni libera capacidad todavía. Si el evento no está suspendido/postergado o hay tickets `used` → `409 PAYMENT_STATE_CONFLICT`. |
| `issue_tickets` | — | **No habilitada.** Responde siempre `409 PAYMENT_STATE_CONFLICT`; no emite ni modifica capacidad (B-08 resuelta). |
| `close_review` | Primero la rama idempotente: ya cerrada (`review_required = false` y `review_resolution` no nula) → `200 {"changed": false}`; emitida (`ISSUED`) → `409 PAYMENT_STATE_CONFLICT`. Si no: `review_required = true` y sin `DUPLICATE_CHARGE` pendiente | `200`; cierra con motivo, limpia `review_required` y fija `review_resolved_at`/`review_resolution`. Si el cobro duplicado sigue sin resolver (no hay `DUPLICATE_CHARGE_RESOLVED` posterior al `DUPLICATE_CHARGE`) → `409 DUPLICATE_CHARGE_UNRESOLVED`. |

- `annotate` **no** es idempotente por estado: cada llamada agrega una nota; no responde `changed: false`. Repetir `close_review` o `mark_refund_requested` ya aplicados responde `200` con `changed: false`.
- `reason` es obligatorio en todas las acciones (`400 MISSING_REASON`); una acción desconocida responde `400 BAD_REQUEST`. Registro en `payment_events` (`source = 'admin'`, actor): `NOTE: <motivo>`, `REVIEW_CLOSED: <motivo>`, y para `mark_refund_requested` una fila `REFUND_REQUESTED` (código exacto que el procesador empareja con `REFUND_DETECTED`) más una fila `NOTE: <motivo>`.
- Hasta que exista `occurrence_status` (T110) todo evento se considera `scheduled`: `mark_refund_requested` sobre un pago con tickets responde `409 PAYMENT_STATE_CONFLICT`.
- **Respuesta `200`**: `{"payment_id", "action", "changed", "status", "review_required", "review_reason", "review_resolution", "review_resolved_at"}`.

### 3.6 `GET /v1/admin/payments?review_required=true`

Lista paginada (`limit` 1..100, `offset`; respuesta `{items, total, limit, offset}`) de pagos filtrados por `review_required` (sin el parámetro, todos), ordenada por `review_opened_at`: `payment_id`, `event_slug`, `status`, `provider_status`, `review_reason`, `review_flags`, `review_resolution` (si ya se cerró), `review_opened_at`, `review_resolved_at`, `quantity`, `amount`, `refunded_amount`, `refunded_at`, `charged_back_at`. Sin email, nombre ni tokens.

`review_flags` es un array de objetos con `code` obligatorio y claves adicionales opcionales según el motivo: `[{"code": "AMOUNT_MISMATCH"}, {"code": "UNMAPPED_TRANSITION", "from": "approved", "to": "in_process"}]` (`data-model.md` §3.3).

### 3.7 `POST /v1/admin/tickets/cancel`

Corrección administrativa (FR-021, `data-model.md` §4.5).

**Request**:

```json
{
  "payment_id": "1b4e28ba-2fa1-4d3b-a3f5-ef19b7f3a0c2",
  "tickets": [
    {"ticket_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "release_capacity": false}
  ],
  "reason": "Corrección por contracargo revisado"
}
```

- Cada ticket debe pertenecer al pago (si no, `400 BAD_REQUEST` sin cambios) y no estar `cancelled` (si ya lo está, se ignora sin error). Entre 1 y 20 tickets, sin repetidos.
- `release_capacity` es obligatorio por ticket: no hay valor por defecto (la decisión es humana).
- Una sola transacción: estado, `capacity_released`, `sold_quantity` y auditoría.
- Respuesta `200`: `{"payment_id", "cancelled": [{"ticket_id", "ticket_sequence", "capacity_released"}], "released_units", "cancelled_at", "cancellation_reason"}`; si no se canceló nada, `cancelled: []` y `cancelled_at: null`.
- Se audita en `event_audit_log` con `action = 'tickets.cancel'`, actor y motivo, sin tokens. Un incidente de contadores revierte todo y responde `500 INTERNAL_ERROR`.

### 3.8 `POST /v1/events/{slug}/refund-requests`

Pedido de devolución del comprador (S2, D-30; A1, A6, A7). Body: `{"email": "..."}`.

- Responde **siempre** `202 {"status": "accepted"}`, compre o no ese email: la respuesta no revela si existe la compra.
- Cada compra `approved` de ese email para ese evento, sin entradas usadas y sin devolución en curso, recibe por email un enlace de un solo uso que vence a las `REFUND_LINK_TTL_HOURS` (24 h por defecto). Solo se guarda el SHA-256 del token; el token en claro vive en el email encolado y se borra del outbox cuando el mensaje sale. Un pedido nuevo reemplaza el enlace anterior, que deja de funcionar.
- Errores: `400 INVALID_EMAIL` (email ausente o inválido), `404 NOT_FOUND` (evento inexistente o no publicado), `409 REFUNDS_NOT_OPEN` (`refund_requests_open = false`), `429 RATE_LIMITED`.

### 3.9 `GET /v1/refund-requests/{token}`

Lo que muestra el enlace, sin datos del comprador:

```json
{
  "event": {"slug": "festival-wachin", "name": "Festival Wachín", "event_date": "2027-02-27", "start_time": "20:00:00", "timezone": "America/Argentina/Buenos_Aires"},
  "quantity": 2,
  "amount": "16000.00",
  "currency": "ARS",
  "status": "awaiting_confirmation"
}
```

- `status`: `awaiting_confirmation`, `requested` (devolución en cola o pedida a Mercado Pago), `refunded` (Mercado Pago la confirmó) o `not_eligible`, que agrega `reason` con los valores de `REFUND_NOT_ELIGIBLE` (§1.3). Precedencia: `TICKETS_USED` → `EVENT_NOT_ELIGIBLE` → `ACCESS_ENDED` → `PAYMENT_NOT_REFUNDABLE`.
- Un enlace cuya devolución ya se pidió sigue mostrando su estado aunque haya vencido.
- Errores: `404 NOT_FOUND` (token desconocido o reemplazado), `410 REFUND_LINK_EXPIRED`, `429 RATE_LIMITED`.
- Toda respuesta, errores incluidos, lleva `Cache-Control: no-store` y `Referrer-Policy: no-referrer`. El log de acceso registra la plantilla de la ruta, nunca el token.

### 3.10 `POST /v1/refund-requests/{token}/confirm`

- Primera confirmación: `202 {"status": "requested"}`. Encola la devolución total automática (el worker la pide a Mercado Pago, §7.4), marca el enlace como usado, registra `REFUND_REQUESTED` en `payment_events` y avisa al propietario (`ALERT_EMAIL`, sin datos del comprador).
- Si la compra ya tiene una devolución (otra confirmación, o la cancelación del evento): `200` con el estado vigente (`requested` o `refunded`). Confirmaciones simultáneas crean una sola devolución.
- Las entradas siguen válidas hasta que Mercado Pago confirma la devolución (D-06); entonces se cancelan y se libera el cupo.
- Errores: `404 NOT_FOUND`, `409 REFUND_NOT_ELIGIBLE`, `410 REFUND_LINK_EXPIRED`, `429 RATE_LIMITED`, con los mismos headers privados de §3.9.

---

## 4. Webhook de Mercado Pago

### 4.1 `POST /v1/webhooks/mercado-pago`

**Headers**: `x-signature` y `x-request-id` (obligatorios salvo perfil `local` con secreto vacío, FR-049); `Content-Type: application/json`.

**Body**: payload del proveedor. Solo se usa el identificador para consultar el pago real.

**Respuestas**:

| HTTP | Body | Condición |
|---:|---|---|
| 200 | `{"status":"success"}` | Procesado y confirmado. |
| 200 | `{"status":"ignored"}` | Pago desconocido o evento no relevante (registrado como `ignored`). |
| 200 | `{"status":"duplicate"}` | Notificación ya `processed` o `ignored`. |
| 400 | `{"error":"Firma inválida","code":"INVALID_SIGNATURE"}` | Firma ausente o inválida (no se registra en `webhook_events`). |
| 500 | `{"error":"Error al procesar","code":"INTERNAL_ERROR"}` | Error transitorio; notificación queda `error` y es reprocesable. |

**Orden de procesamiento**: `data-model.md` §4.9. Resumen: firma → registro/conteo de intentos → si `processed`/`ignored`, `duplicate` → marcar `processing` → consultar proveedor → transacción de negocio + `processed` → responder.

**Reglas**:
- Un registro en `received`, `processing` o `error` se **reprocesa** (FR-117).
- Consultar siempre el estado actual en el proveedor; el orden de llegada no determina el estado.
- Verificar `external_reference`, importe (FR-051), moneda y estado contra el snapshot.
- Importe o moneda inconsistente: no emitir; revisión; responder `200`.
- Reserva liberada y proveedor aprobado: `late_approved`, sin tickets, revisión, alerta; responder `200`.
- Estados posteriores a la aprobación: §3.3.2 de `data-model.md`. Una devolución **confirmada** (`refunded`) cancela las entradas `active` y libera su capacidad una sola vez (D-06); una devolución no confirmada, mediación o contracargo no cambian tickets ni capacidad.
- La recuperación no depende de los reintentos del proveedor (barrido T049, reconciliación T041). El comportamiento de reintentos del proveedor debe confirmarse (V-06).

---

## 5. Tickets y QR

### 5.1 `GET /v1/tickets/{access_token}`

Vista pública. El `access_token` es la credencial.

**Respuesta `200`**:

```json
{
  "status": "active",
  "ticket_sequence": 1,
  "currency": "ARS",
  "buyer_name": "Ana",
  "buyer_lastname": "Pérez",
  "buyer_email_masked": "a***@example.com",
  "companion_name": null,
  "event": {
    "slug": "evento-ejemplo",
    "name": "Evento de ejemplo",
    "event_date": "2026-12-12",
    "start_time": "20:00:00",
    "timezone": "America/Argentina/Buenos_Aires",
    "occurrence_status": "scheduled",
    "venue": {"name": "Lugar de ejemplo", "address": null, "city": null}
  },
  "qr_code_url": "https://api.example.com/v1/tickets/3f2b8a10-5c4d-4e6f-9a7b-1c2d3e4f5a6b/qr.png",
  "used_at": null,
  "created_at": "2026-10-25T18:31:00Z"
}
```

**Reglas**:
- `qr_code_url` usa **el mismo `access_token` de la solicitud**. La respuesta no incluye `id`, `qr_token`, `payment_id` ni datos de otros tickets.
- Email solo enmascarado.
- `404` si no existe; `400` si no es UUID.
- Headers: `no-store`, `no-referrer`.
- Un ticket de un evento que luego se despublicó sigue accesible por su `access_token` (el comprador ya tiene el enlace).
- Controles del token: FR-108. Según D-16, el token no vence por tiempo mientras el evento esté vigente, sobrevive a una postergación hasta la nueva fecha y deja de permitir el acceso pasada la fecha definitiva o si la entrada fue cancelada por devolución confirmada. El instante exacto de corte es el pendiente P-04 (`decisions.md` §7).

- **Corte de acceso (P-04, resuelto 2026-12-11)**: la vista y el QR funcionan hasta el fin del día siguiente a `event_date`, en la zona horaria del evento. Después responden `410 TICKET_ACCESS_ENDED` con `details.reason = EVENT_ENDED`. Un ticket cancelado por devolución confirmada responde `410` con `details.reason = REFUNDED`. Un evento postergado sin fecha (`event_date = null`) mantiene el acceso. `event.occurrence_status` permite mostrar que el evento está suspendido o postergado.

### 5.2 `GET /v1/tickets/{access_token}/qr.png`

- `200 image/png` generado en el servidor; la imagen contiene solo el `qr_token`.
- `404` si no existe; `410 TICKET_ACCESS_ENDED` con las mismas reglas que §5.1. `no-store`, `no-referrer`. El token no se registra en logs.

### 5.3 `GET /v1/tickets/qr/{qr_token}.png` (no aplica en la base nueva)

- La plataforma nueva **no implementa** este endpoint: no tiene tickets ni enlaces legacy (D-10, D-13). El proyecto original conserva sus propias rutas.
- Si se invoca en la plataforma nueva, responde `404 NOT_FOUND`.

---

## 6. Scanner

> **Alcance**: el backend de §6 está **implementado** desde el 2026-12-11 (D-20 modificada). La pantalla de escaneo queda para la etapa de frontend. La credencial del scanner es `SCANNER_SECRET` (`Authorization: Bearer <secreto>`); sin ella configurada, toda validación responde `401`.

### 6.1 `POST /v1/events/{event_slug}/tickets/{qr_token}/validate`

**Auth**: credencial del scanner.

**Precondiciones del evento**: el evento existe y tiene `validation_enabled = true` (FR-121). El estado de venta y la publicación **no** afectan la validación.

**Respuesta `200` — válida**:

```json
{
  "valid": true,
  "reason": "OK",
  "ticket_status": "used",
  "ticket_ref": "a91f5c2e7b",
  "event": {"slug": "evento-ejemplo", "name": "Evento de ejemplo"},
  "message": "Entrada validada - acceso permitido"
}
```

**Motivos**:

| `reason` | Significado | ¿Consume? |
|---|---|---|
| `OK` | Válida. | Sí |
| `ALREADY_USED` | Ya utilizada. | No |
| `CANCELLED` | Cancelada. | No |
| `WRONG_EVENT` | Pertenece a otro evento. | No |
| `NOT_FOUND` | Token inexistente. | No |

**Reglas**:
- `ticket_ref` es una referencia corta opaca para soporte: los **primeros 10 caracteres hexadecimales** del `id` del ticket (40 bits). No es un identificador ni una credencial, no permite acceder al ticket y la validación **siempre** opera sobre `qr_token`, nunca sobre `ticket_ref`; una colisión solo afecta a la búsqueda manual en soporte. Con 5.000 entradas la probabilidad de que dos compartan referencia es del orden de 0,001 %.
- No hay compatibilidad que preservar: `ticket_ref` es un campo nuevo de esta ruta y no sustituye a `qr_token`.
- `NOT_FOUND`: `404` con body `valid: false`.
- `event_slug` inexistente: `404 NOT_FOUND`. Validación no habilitada: `409 VALIDATION_NOT_ENABLED`.
- `401` sin credencial válida; `403` reservado para credenciales por evento (futuro).
- En `WRONG_EVENT` no se revelan datos del evento del ticket ni `ticket_ref`.
- Sin nombre, apellido, email ni `access_token`.

### 6.2 `POST /v1/tickets/{qr_token}/validate` (solo rechazo)

> **Alcance**: implementada el 2026-12-11 junto con §6.1 (D-20 modificada).

- La plataforma nueva **no valida** por esta ruta: no consulta tickets ni consume entradas. Toda validación usa `/v1/events/{event_slug}/tickets/{qr_token}/validate` (§6.1).
- Sin `event_slug`, responde `409 EVENT_CONTEXT_REQUIRED`.

---

## 7. Administración

Todos los endpoints requieren una sesión de administrador (D-11 resuelta: credencial única, cookie firmada; nunca igual a la credencial del scanner). Cada cambio requiere `reason` no vacío y genera auditoría. No se expone la API administrativa sin autenticación. Sesión ausente o cookie inválida/expirada en cualquier ruta de §7 → `401 UNAUTHORIZED`; sesión válida de scanner intentando una ruta de §7 → `403 FORBIDDEN`. El cuerpo de error usa el formato de §1.3.

### 7.1 `GET /v1/admin/events/{slug}`

Devuelve el evento completo con nombres de columna (`venue_name`, `theme_config`, `capacity`, `reserved_quantity`, `sold_quantity`, `validation_enabled`, `version`, etc.), incluidos borradores. Ejemplo de un borrador:

```json
{
  "slug": "evento-inicial",
  "name": null,
  "event_date": null,
  "start_time": null,
  "timezone": "America/Argentina/Buenos_Aires",
  "venue_name": null,
  "venue_address": null,
  "city": null,
  "capacity": null,
  "reserved_quantity": 0,
  "sold_quantity": 0,
  "price": null,
  "currency": "ARS",
  "max_tickets_per_purchase": 5,
  "sales_status": "draft",
  "is_published": false,
  "validation_enabled": false,
  "sale_starts_at": null,
  "sale_ends_at": null,
  "hero_image_url": null,
  "theme_config": null,
  "terms_text": null,
  "version": 1,
  "created_at": "2026-10-25T18:00:00Z",
  "updated_at": "2026-10-25T18:00:00Z"
}
```

Ejemplo de borrador sin datos comerciales confirmados: nombre, fecha, hora, lugar y precio quedan nulos hasta que el propietario los confirme (FR-004, FR-005).

Este endpoint (y no el listado) agrega `refund_summary`: cantidad de devoluciones del evento por estado, `{"pending": 0, "submitted": 0, "completed": 0, "failed": 0}` (A7).

### 7.2 `PATCH /v1/admin/events/{slug}`

Headers: credencial de administración, `If-Match: <version>`.

- `409 VERSION_CONFLICT` si la versión no coincide.
- `409 CAPACITY_BELOW_COMMITTED` si `capacity` nueva < `reserved_quantity + sold_quantity`.
- `reason` obligatorio.
- Cada `200` devuelve `version` ya incrementada; el servidor hace `version = version + 1` en la misma transacción.
- No permite modificar `reserved_quantity`, `sold_quantity`, `sales_status`, `is_published`, `validation_enabled` ni `currency` (tienen endpoints propios). `currency` es fija `ARS` en el MVP; intentar cambiarla responde `422 INVALID_EVENT_DATA`.
- Cambiar `slug` requiere `reason` y unicidad; se audita.
- Errores: `400`, `401`, `404`, `409 VERSION_CONFLICT`, `409 CAPACITY_BELOW_COMMITTED`, `422 INVALID_EVENT_DATA`.

### 7.3 `POST /v1/admin/events/{slug}/publish` y `/unpublish`

- `publish`: exige `name`, `slug`, `venue_name`, `event_date`, `start_time`, `capacity` y `price > 0`; si falta algo, `422 MISSING_EVENT_DATA` con `details.missing`. **No abre la venta.** Otros eventos publicados no lo impiden (D-24).
- `unpublish`: solo si `sales_status` es `draft`, `closed` o `cancelled`. Nunca con `scheduled`, `on_sale` ni `paused`, porque `ck_events_on_sale_requires_published` exige `is_published = true` en esos estados. Para despublicar un evento programado hay que `cancel` primero; para uno en venta o pausado, `close` y después despublicar. `409 SALES_STATUS_CONFLICT` en caso contrario.
- Ambos con `If-Match` y `reason`; auditan.

### 7.4 `POST /v1/admin/events/{slug}/sales`

| `action` | Transición |
|---|---|
| `schedule` | `draft` → `scheduled` (requiere publicado y `sale_starts_at`). |
| `open` | `draft`/`scheduled`/`paused` → `on_sale` (requiere publicado, datos completos y ventana vigente). |
| `pause` | `on_sale` → `paused`. |
| `resume` | `paused` → `on_sale`. |
| `close` | `on_sale`/`paused` → `closed`. |
| `cancel` | Cualquiera → `cancelled`, con `confirm: true`. |

- "Agotado" no es una acción ni un estado persistido (§1.8).
- Repetir una acción ya aplicada (misma transición) responde `200` con `changed: false` y el estado vigente; una transición no permitida responde `409 SALES_STATUS_CONFLICT`.
- No afecta compras iniciadas.
- `cancel` detiene las ventas nuevas y, en la misma transacción, encola la devolución total de cada compra cobrada (`approved`, `late_approved` y lo que quede de una `partially_refunded`; D-29, S1). No cancela tickets ni libera capacidad en ese momento: eso ocurre cuando Mercado Pago confirma cada devolución (D-06).
- Una compra en reclamo (`in_mediation`, `charged_back`) no se devuelve: Mercado Pago retiene ese dinero. Abre la revisión `DISPUTE_NOT_REFUNDED` y avisa al propietario.
- Un pago aprobado después de la cancelación no emite tickets: queda `late_approved` con la revisión `EVENT_CANCELLED`, libera su reserva y se encola su devolución.
- El worker pide cada devolución a Mercado Pago con el id de la devolución como `X-Idempotency-Key`; reintenta los errores transitorios con backoff y marca `failed` los definitivos (pago de más de 180 días, saldo insuficiente tras los reintentos, etc.), que abren la revisión `REFUND_FAILED` y avisan al propietario para devolver a mano.

### 7.5 `POST /v1/admin/events/{slug}/validation`

Request: `{"enabled": true, "reason": "Apertura de puertas"}`. Cambia `validation_enabled`; audita. Independiente del estado de venta (FR-121).

### 7.6 Promociones (no implementadas en el MVP)

No existen endpoints de promociones en el MVP. Las promociones, códigos, descuentos, 2x1 y entradas bonificadas están fuera del alcance (D-05 y D-12 no aprobadas). Cualquier ruta de promociones responde `404 NOT_FOUND`.

### 7.7 `GET /v1/admin/events/{slug}/audit`

Paginado (`limit`, `offset`, `action`, `from`, `to`). Ítems con `id`, `actor_label`, `action`, `before`, `after`, `reason`, `created_at`. `actor_label` no contiene secretos; con un secreto compartido (D-11 opción 1) identifica solo la credencial.

### 7.8 `GET /v1/admin/events/{slug}/capacity`

```json
{
  "capacity": 200,
  "reserved_quantity": 3,
  "sold_quantity": 17,
  "available": 180,
  "held_units": 3,
  "sold_units": 17,
  "open_reviews": 0,
  "used_quantity": 0,
  "consistent": true
}
```

- `used_quantity` cuenta los tickets `used` del evento, marcados solo por el scanner (§6.1). No hay registro manual de ingresos (D-23).
- Una violación concurrente de `ck_events_capacity_invariant` al ajustar capacidad se traduce a `409 CAPACITY_BELOW_COMMITTED`, igual que el rechazo preventivo.

`consistent = false` si los contadores no coinciden con la conciliación de `data-model.md` §7; dispara alerta.

### 7.9 `GET /v1/admin/events/{slug}/buyers`

Listado paginado de compradores del evento (FR-127, D-21). Solo lectura.

**Parámetros**: `limit` (1..100, por defecto 25), `offset`, `payment_status` (opcional), `q` (opcional: nombre o **email exacto**; la búsqueda por email exige `reveal_email=true` y `reason`, y se audita igual que el revelado), `reveal_email` (opcional, por defecto `false`), `reason` (obligatorio si `reveal_email=true`, 1..255 caracteres).

- `q` por nombre es parcial e insensible a mayúsculas y acentos: se compara con `lower(immutable_unaccent(...))` sobre `payments.buyer_name` y `payments.buyer_lastname`, con índices GIN `gin_trgm_ops` (extensión `pg_trgm`) que soportan el comodín inicial de la búsqueda parcial; la migración habilita las extensiones y la función wrapper `IMMUTABLE` (T014, `data-model.md` §6). `q` por email es exacto sobre el valor normalizado a minúsculas.

**Respuesta `200`**:

```json
{
  "total": 128,
  "limit": 25,
  "offset": 0,
  "items": [
    {
      "payment_id": "1b4e28ba-2fa1-4d3b-a3f5-ef19b7f3a0c2",
      "buyer_name": "Ana",
      "buyer_lastname": "Pérez",
      "buyer_email_masked": "a***@example.com",
      "created_at": "2026-10-25T18:31:00Z",
      "quantity": 2,
      "payment_status": "approved",
      "active_tickets": 2,
      "used_tickets": 0,
      "cancelled_tickets": 0
    }
  ]
}
```

**Reglas**:
- Requiere sesión administrativa (§1.5); `401 UNAUTHORIZED` si falta o es inválida, `403 FORBIDDEN` solo si la credencial válida es la del scanner; `429` con `Retry-After`.
- Nunca expone `qr_token`, `access_token`, identificadores del proveedor ni secretos (FR-128).
- Email enmascarado en `buyer_email_masked` por defecto. Con `reveal_email=true` y un `reason` no vacío, cada ítem incluye además **`buyer_email` completo** en esta misma respuesta (no hay endpoint de detalle separado); se registra `buyer_email_revealed` en `event_audit_log` con actor y motivo, una entrada por respuesta. `400 MISSING_REASON` si falta el motivo.
- `400 INVALID_REASON` si `reason` está vacío o excede 255 caracteres.
- `q` por email sin `reveal_email=true` responde `400 MISSING_REASON`; no se permite búsqueda parcial por email.
- Orden por `created_at DESC`. `total` es el conteo con los mismos filtros.

### 7.10 Autenticación administrativa (D-11)

- `POST /v1/admin/session` — cuerpo `{"username": "...", "password": "..."}`. `200` con cookie `admin_session` (`HttpOnly`, `Secure`, `SameSite=Strict`) y `{"actor":"admin","expires_at":"..."}`. `401 INVALID_CREDENTIALS` uniforme; `429` con `Retry-After` tras intentos fallidos.
- `GET /v1/admin/session` — `200 {"authenticated":true,"expires_at":"..."}` o `401`.
- `DELETE /v1/admin/session` — `204`; elimina la cookie (sesión sin estado en el servidor).
- Sin registro público, sin cuentas de comprador y sin recuperación automática de contraseña: la rotación es manual (`operations.md` §2.4). La credencial nunca es la del scanner.
- Cada `POST` y `DELETE` de esta sección registra `admin.login` o `admin.logout` en `event_audit_log` con `event_id` nulo, `actor_label` de la credencial y `reason` `authentication`; nunca registra contraseña, hash ni el valor de la cookie.

### 7.11 `POST /v1/admin/events/{slug}/occurrence`

Marca manual del estado de realización (D-06, FR-131). Independiente de `sales_status`.

**Request**: `{"occurrence_status": "suspended", "reason": "Evento suspendido por la organización"}`.

- Valores permitidos: `scheduled`, `suspended`, `postponed`; otro valor → `422 INVALID_EVENT_DATA`.
- Requiere `If-Match` y `reason`; audita con `event.occurrence`.
- `200` con la vista administrativa completa del evento (§7.1) más `changed: true|false`; repetir el mismo valor sin otros campos responde `200` con `changed: false`.
- Al postergar (`postponed`) se puede enviar `event_date` y `start_time` en el mismo paso. Sin `event_date`, el evento queda "fecha a confirmar" (P-05): sigue visible, sus entradas siguen válidas y no vende hasta que se cargue la fecha. `event_date` y `start_time` solo se aceptan con `postponed` (otro estado → `422 INVALID_EVENT_DATA` con `details.reason = ONLY_WHEN_POSTPONED`); una fecha pasada → `PAST_DATE`.
- Volver a `scheduled` exige que el evento publicado tenga fecha (`422 MISSING_EVENT_DATA`). Un evento `suspended` no vende (D-26); al volver a `scheduled`, la venta queda como estaba.
- No cancela tickets, no inicia devoluciones ni libera capacidad. Habilita la solicitud de devolución de `mark_refund_requested` (§3.5) cuando corresponde.

---

## 8. Compatibilidad de contratos

La plataforma se implementa sobre una base nueva, sin clientes ni enlaces previos. No hay migración de contratos ni compatibilidad con clientes del proyecto original (D-10, D-13); el proyecto original conserva su propia API.

| Recurso | Contrato nuevo | Nota |
|---|---|---|
| `POST /v1/payments/start` | `event_slug`, importes string | `event_slug` puede omitirse solo si hay exactamente un evento `on_sale`. |
| `GET /v1/tickets/{access_token}` | Email enmascarado, QR por `access_token` | Único contrato de la plataforma nueva. |
| `GET /v1/tickets/qr/{qr_token}.png` | No implementado | `404`; el original conserva la suya. |
| `POST /v1/tickets/{qr_token}/validate` | Solo rechazo | Responde `409 EVENT_CONTEXT_REQUIRED` (§6.2) sin leer ni consumir tickets. |
| `GET /` | Evento publicado o estado vacío | `/events/{slug}` es la ruta estable. |
| Errores | `{error, code, details?}` | — |

---

## 9. Ejemplos de flujo

### 9.1 Compra

```text
GET /v1/events/evento-ejemplo                 -> price "10000.00", available 100
POST /v1/payments/start (quantity 2)          -> total "20000.00"
Webhook aprobado                              -> 200 success; 2 tickets; 1 email en outbox
GET /v1/payments/{id}/status                  -> "approved"
GET /v1/tickets/{access_token}                -> un ticket; cada ticket tiene su propio access_token
```

### 9.2 Cantidad inválida

```text
POST /v1/payments/start (quantity 6, máximo 5) -> 400 INVALID_QUANTITY
POST /v1/payments/start (quantity 0)           -> 400 INVALID_QUANTITY
```

### 9.3 Pago tardío

```text
POST /v1/payments/start -> expires_at T
(T pasa) limpieza       -> payment "expired", reserva liberada
Webhook aprobado        -> 200 success; payment "late_approved"; 0 tickets; revisión abierta
GET /v1/payments/{id}/status -> "under_review"
POST /v1/admin/payments/{id}/review {"action":"issue_tickets"} -> 409 PAYMENT_STATE_CONFLICT (B-08: no hay emisión tardía)
```

### 9.4 Escaneo de otro evento

```text
POST /v1/events/evento-b/tickets/{qr_token}/validate
  -> 200 {"valid": false, "reason": "WRONG_EVENT", "ticket_status": "active",
          "event": {"slug": "evento-b", ...}, "message": "La entrada pertenece a otro evento"}
  -> el ticket sigue "active"
```

---

## 10. Preguntas para el revisor

1. ¿Se acepta el contrato de `GET /v1/tickets/{access_token}` con email enmascarado y QR por `access_token`?
2. ¿`event_slug` obligatorio o inferido cuando hay un solo evento activo?
3. ¿El mapeo de estados públicos de §3.2 es suficiente para la pantalla de retorno?
4. ¿Se acepta `ticket_ref` de 10 caracteres hexadecimales como referencia de soporte en puerta? (Resuelto en las rondas posteriores de 2026-11-06 y 2026-11-08: es solo de soporte, no identifica ni autoriza; la validación usa `qr_token`.)
5. ¿Se requiere `Idempotency-Key` también para administración? **Decidido**: no. Las acciones administrativas son idempotentes por estado (repetir devuelve `200` con `changed: false`), salvo lo indicado en §7.2–§7.4.
6. ¿Los límites de tasa propuestos son adecuados? **Decidido** (2026-12-11, D-27): ver §1.6.
7. ¿La reconciliación tendrá también un camino para el comprador o solo administrativo?
8. Decisiones del propietario resueltas el 2026-11-26 y reflejadas: D-06 (§3.5, §3.7, §7.4, §7.11), B-08 (§3.5), D-16 (§5.1), D-18 (§3.1). Sus pendientes derivados (P-01..P-07) están en `decisions.md` §7. D-10, D-11 y D-13 están resueltas (base nueva sin importación; proyecto original intacto; credencial administrativa única en §1.5 y §7).
