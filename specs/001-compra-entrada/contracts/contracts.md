# API Contracts: Compra y emisión de entrada - Festival Wachín

## Base URL

- **Producción**: `https://api.festivalwachin.com/v1`
- **Desarrollo**: `http://localhost:8000/v1`

## Authentication

| Endpoint                          | Auth Method  | Details                       |
| --------------------------------- | ------------ | ----------------------------- |
| POST /payments/start              | None         | Public                        |
| POST /webhooks/mercado-pago       | HMAC-SHA256  | Validate `x-signature` header |
| GET /tickets/{access_token}       | None         | Token in URL is the auth      |
| GET /tickets/qr/{qr_token}.png    | None         | Token in URL is the auth      |
| POST /tickets/{qr_token}/validate | Bearer token | `SCANNER_SECRET` env var      |
| GET /health                       | None         | Public                        |

---

## Endpoints

### 1. POST /payments/start

Inicia el proceso de pago. Crea un Payment con status `pending` y redirige a Mercado Pago.

**Headers**:

```
Idempotency-Key: uuid-v4-generated-by-frontend
```

**Request**:

```json
{
  "buyer_name": "Juan",
  "buyer_lastname": "Pérez",
  "buyer_email": "juan.perez@example.com",
  "quantity": 2
}
```

**Validaciones**:

- `buyer_name`: requerido, string, solo letras y espacios, max 100 chars
- `buyer_lastname`: requerido, string, solo letras y espacios, max 100 chars
- `buyer_email`: requerido, formato email válido, max 255 chars
- `quantity`: requerido, integer, mínimo 1, máximo 5
- Capacidad: `quantity` <= entradas disponibles (atomic check con `SELECT ... FOR UPDATE`)

**Response 200 OK**:

```json
{
  "payment_id": "uuid-v4-string",
  "preference_id": "1234567890abcdef",
  "payment_url": "https://www.mercadopago.com/checkout/preference/1234567890abcdef",
  "quantity": 2,
  "total": 14000.0
}
```

**Lógica**:

1. Validar campos de entrada
2. Verificar si ya existe payment con mismo `idempotency_key`:
   - Si existe y mismo payload → retornar el pago existente (reutilizar operación)
   - Si existe y payload diferente → retornar 409 CONFLICT (`IDEMPOTENCY_CONFLICT`)
3. Verificar capacidad disponible (transacción con lock: `capacity - reserved_quantity >= quantity`)
4. Reservar capacidad: `UPDATE events SET reserved_quantity = reserved_quantity + quantity`
5. Crear Payment con `status = 'pending'`, `amount = quantity × event.price`, `idempotency_key`, `expires_at = NOW() + 15 minutes`
6. Crear preferencia en Mercado Pago con `external_reference = payment_id`
7. Si la creación de preferencia falla, el pago queda `pending` y la reserva se libera vía expiración lazy
8. Retornar `payment_url` para redirect del frontend

**Errores**:

- `400 Bad Request`: `{ "error": "Datos inválidos", "code": "BAD_REQUEST" }`
- `409 Conflict`: `{ "error": "Capacidad insuficiente", "code": "CONFLICT" }`
- `409 Conflict`: `{ "error": "Pago ya iniciado con esta clave de idempotencia", "code": "IDEMPOTENCY_CONFLICT" }`
- `500 Internal Error`: `{ "error": "Error al procesar", "code": "INTERNAL_ERROR" }`

---

### 2. POST /webhooks/mercado-pago

Recibe notificaciones de Mercado Pago. Flujo completo:

1. Validar firma HMAC-SHA256 del header `x-signature`
2. Extraer `external_reference` del body (= nuestro `payment_id`)
3. Consultar API de Mercado Pago (`GET /payments/{merchant_payment_id}`) para obtener status real
4. **Dentro de una transacción**:
   - Si payment `pending` Y `NOW() > expires_at` → transicionar a `rejected` + liberar reserva
   - Si payment `pending` Y no expirado → transicionar a `approved` + generar tickets + liberar reserva
   - Si payment ya procesado → retornar 200 OK sin re-actuar
5. Enviar email de confirmación (después del commit, fuera de transacción)
6. Retornar 200 OK

**Request Headers**:

```
Content-Type: application/json
x-signature: sha256=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

**Request Body** (simplificado, el real viene de MP):

```json
{
  "id": 123456789,
  "status": "approved",
  "external_reference": "uuid-v4-payment-id"
}
```

**Response 200 OK**:

```json
{
  "status": "success"
}
```

**Idempotencia**:

- Usar UPDATE condicional: `UPDATE payments SET status = :new_status WHERE id = :id AND status = 'pending'` RETURNING id, quantity
- Si 0 filas retornadas → payment ya fue procesado o expiró → retornar 200 OK sin re-actuar
- Si 1 fila retornada → proceeding: generar tickets + ajustar reserved_quantity, todo en la misma transacción
- Si la transacción falla (error al generar tickets), el rollback preserva el estado `pending` para el siguiente retry
- Si el pago está expirado (`NOW() > expires_at`), se transiciona a `rejected` y se libera la reserva en la misma transacción

**Generación de tickets** (dentro de transacción, junto con actualización de payment y ajuste de reserva):

```sql
BEGIN;
-- 1. Actualizar payment (ya hecho con RETURNING arriba)
UPDATE payments SET status = 'approved', merchant_payment_id = :mp_id
WHERE id = :payment_id AND status = 'pending'
RETURNING id, quantity;
-- 2. Generar tickets
INSERT INTO tickets (id, payment_id, event_id, access_token, qr_token, status, buyer_name, buyer_lastname, buyer_email)
VALUES (:uuid, :payment_id, :event_id, :access_token, :qr_token, 'active', :name, :lastname, :email);
-- 3. Ajustar reserva
UPDATE events SET reserved_quantity = reserved_quantity - :quantity WHERE id = :event_id;
COMMIT;
```

**Errores**:

- `400 Bad Request`: Firma inválida
- `500 Internal Error`: Error al procesar

---

### 3. GET /tickets/{access_token}

Permite al comprador ver su ticket. No requiere login. El `access_token` en la URL es la autenticación.

**URL Parameters**:

- `access_token`: UUID único del ticket (enviado por email)

**Response 200 OK**:

```json
{
  "id": "uuid-ticket",
  "status": "active",
  "buyer_name": "Juan",
  "buyer_lastname": "Pérez",
  "buyer_email": "juan.perez@example.com",
  "event": {
    "name": "Festival Wachín",
    "date": "2026-11-07",
    "time": "16:00",
    "location": "Villa Amelia",
    "price": 7000.0
  },
  "qr_code_url": "https://api.festivalwachin.com/v1/tickets/qr/uuid-qr-token.png"
}
```

**Notas**:

- El access_token NO se consume al ver el ticket
- El access_token NO expira para MVP
- Los datos de evento vienen del JOIN con events, se retorna como objeto anidado `event`
- El `qr_token` NO se expone al frontend por seguridad. Solo se usa internamente para generar la imagen QR.

**Errores**:

- `400 Bad Request`: `{ "error": "Token inválido", "code": "BAD_REQUEST" }` (formato no es UUID)
- `404 Not Found`: `{ "error": "Ticket no encontrado", "code": "NOT_FOUND" }`

---

### 4. GET /tickets/qr/{qr_token}.png

Retorna imagen PNG del código QR para un ticket.

**URL Parameters**:

- `qr_token`: UUID del ticket

**Response**: Imagen PNG (`Content-Type: image/png`)

**Lógica**:

1. Buscar ticket por `qr_token`
2. Generar imagen QR con el contenido del `qr_token`
3. Retornar como PNG

**Errores**:

- `404 Not Found`: Token no encontrado

---

### 5. POST /tickets/{qr_token}/validate

Valida un ticket en la puerta del evento. Para el scanner.

**Headers**:

```
Authorization: Bearer {SCANNER_SECRET}
```

**URL Parameters**:

- `qr_token`: UUID del QR escaneado

**Response 200 OK (válido)**:

```json
{
  "valid": true,
  "ticket_status": "used",
  "ticket_id": "uuid-ticket",
  "message": "Entrada validada - acceso permitido"
}
```

**Response 200 OK (ya utilizado)**:

```json
{
  "valid": false,
  "ticket_status": "used",
  "ticket_id": "uuid-ticket",
  "message": "Entrada ya fue utilizada"
}
```

**Response 200 OK (cancelado)**:

```json
{
  "valid": false,
  "ticket_status": "cancelled",
  "ticket_id": "uuid-ticket",
  "message": "Entrada cancelada"
}
```

**Response 401 Unauthorized**:

```json
{
  "error": "No autorizado",
  "code": "UNAUTHORIZED"
}
```

**Response 404 Not Found**:

```json
{
  "valid": false,
  "message": "Ticket no encontrado"
}
```

**Lógica** (atómica):

```sql
UPDATE tickets SET status = 'used', used_at = NOW()
WHERE qr_token = :qr_token AND status = 'active'
RETURNING id;
```

- Si retorna 1 fila → `valid: true`
- Si retorna 0 filas → verificar por qué (ya used, cancelled, o no existe)

---

### 6. GET /health

Health check para monitoreo.

**Response 200 OK**:

```json
{
  "status": "healthy",
  "services": {
    "database": "connected"
  }
}
```

---

## Error Format

Todos los errores siguen el mismo formato:

```json
{
  "error": "Mensaje descriptivo",
  "code": "ERROR_CODE"
}
```

| Código         | HTTP Status | Significado                        |
| -------------- | ----------- | ---------------------------------- |
| BAD_REQUEST    | 400         | Datos de entrada inválidos         |
| UNAUTHORIZED   | 401         | Token de scanner inválido          |
| NOT_FOUND      | 404         | Recurso no encontrado              |
| CONFLICT       | 409         | Conflicto (capacidad insuficiente) |
| INTERNAL_ERROR | 500         | Error interno del servidor         |
