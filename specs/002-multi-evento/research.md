# Research: Plataforma de Ticketing Multi-Evento

**Fecha**: 2026-10-30 (actualización multi-evento; segunda corrección 2026-10-27; revisión T009 2026-11-08)
**Estado**: Investigación técnica para revisión. Las decisiones del propietario confirmadas están en `decisions.md`; lo marcado “propuesta” no está aprobado.
**Evidencia**: Auditoría de código y documentación del repositorio. No se ejecutaron migraciones ni pruebas.

## Resumen ejecutivo

La implementación actual demuestra el flujo principal, pero no cumple varias garantías que `001-compra-entrada` declara:

1. **La capacidad se libera al aprobar el pago**, lo que permite vender más entradas que la capacidad real.
2. **El webhook no es atómico ni idempotente** frente a entregas concurrentes; dos notificaciones pueden emitir tickets duplicados.
3. **No se verifica el importe ni la moneda** que Mercado Pago reporta contra la compra.
4. **No hay snapshot de precio**; una compra en curso puede terminar con un importe distinto al acordado.
5. **El pago no tiene `event_id`**; el webhook resuelve “el primer evento” y emitiría tickets del evento equivocado en un escenario multi-evento.
6. **Los datos comerciales están hardcodeados** en la migración, el backend y el frontend.
7. **Hay secretos embebidos en archivos versionados** (`.env.example` y valores por defecto en `backend/src/config.py`). No se reproducen aquí.
8. **El modelo y la migración difieren** en el tipo de `payments.status` (enum vs VARCHAR).
9. **Las pruebas actuales usan SQLite**, por lo que no validan locks, concurrencia ni migraciones de PostgreSQL.

Estas conclusiones condicionan la spec y el plan. No se corrigió código en esta tarea.

### Corrección de la auditoría (2026-10-25)

- **H-001 resuelto**: `.specify/memory/constitution.md` **existe**, está versionado y hoy contiene la Constitución **v1.1.0** (ratificada 2026-09-04, enmendada 2026-10-29). La enmienda B-01 está aprobada y aplicada en esta copia; el proyecto original conserva v1.0.0.
- **H-007 matizado**: la discrepancia entre `SQLAlchemyEnum(create_type=False)` y `VARCHAR(20)` es real en el código, pero **no se probó en PostgreSQL**. Debe verificarse y alinearse; no debe afirmarse que la migración falla sin evidencia.
- **H-024 incorporado**: faltaba un mecanismo de recuperación para pagos varados sin webhook. Se agrega en `data-model.md` §4.7 y `contracts.md` §3.3, con tarea T041.
- **H-028 pendiente de decisión**: la especificación no implementa expiración ni revocación del `access_token`. Si el riesgo se acepta, se mitiga o se trabaja es D-16 (pendiente); el riesgo **no** está aceptado. Tarea condicionada: T044.
- **H-025**: `docs/` sigue vacío. Se creó `operations.md` como requisito operativo; no se rellenaron 12 archivos genéricos.

---

## R1. Contabilidad de capacidad

### Problema

`001` reserva capacidad al iniciar la compra y la **decrementa** al aprobar el pago:

- `backend/src/api/payments.py:92-99` incrementa `reserved_quantity`.
- `backend/src/api/webhooks.py:109-116` decrementa `reserved_quantity` al aprobar y emite tickets.
- `specs/001-compra-entrada/research.md` R1 y `data-model.md` describen ese mismo patrón.

Si la disponibilidad se calcula como `capacity - reserved_quantity`, al aprobar el pago el cupo vuelve a estar disponible aunque las entradas ya existan. Es una **sobreventa estructural**, no un caso borde.

### Decisión propuesta

Separar dos contadores en `events`:

- `reserved_quantity`: unidades retenidas por compras con `reservation_status = held`, que corresponde a pagos `pending` e `in_process` (`data-model.md` §4.3).
- `sold_quantity`: unidades vendidas que siguen comprometiendo capacidad: tickets `active` o `used`, más tickets `cancelled` cuya cancelación no liberó capacidad (FR-014).

Disponibilidad = `capacity - reserved_quantity - sold_quantity`.

Transiciones:

| Momento | reserved | sold |
|---|---:|---:|
| Inicio de compra (pending) | `+ total_tickets` | sin cambio |
| Pago aprobado | `- total_tickets` | `+ total_tickets` |
| Reserva vencida (`held → released`) | `- total_tickets` | sin cambio |
| Intento rechazado con reserva vigente | sin cambio | sin cambio |
| Pago tardío (`late_approved`) | sin cambio | sin cambio |
| Reembolso, mediación o contracargo (D-06 pendiente) | sin cambio | sin cambio automático |
| Corrección administrativa con `release_capacity = true` | sin cambio | `- 1` por entrada |

Cada compra registra `reservation_status` (`held`, `converted`, `released`) para que la liberación o la conversión ocurran una sola vez (`data-model.md` §3.3).

Invariante: `reserved_quantity >= 0`, `sold_quantity >= 0`, `reserved_quantity + sold_quantity <= capacity` cuando `capacity` no es nula.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Mantener solo `reserved_quantity` y contar tickets en cada consulta | Rechazada: mezcla semánticas y complica locks; el contador actual ya es ambiguo. |
| Un solo contador `committed_quantity` (pending + vendido) | Válida, pero menos clara para reporting y reembolsos. Se prefiere separar. |
| Redis/contador atómico | Rechazada: agrega infraestructura sin necesidad para este volumen. |
| Trigger de base de datos | Rechazada: más difícil de mantener y auditar que el servicio transaccional. |

### Consecuencia

El esquema se crea **desde cero** (D-10, FR-096): no hay datos previos que recalcular ni backfill. Los contadores se inicializan en 0 al crear el evento y solo cambian por las transiciones de arriba. No se importan pagos, tickets ni compradores. Los tests de concurrencia deben ejecutarse contra PostgreSQL.

---

## R2. Configuración comercial y autoridad del backend

### Problema

Los datos comerciales están en tres lugares:

- Migración/seed: `alembic/versions/20260101_0001_initial.py:86-89`.
- Backend: `backend/src/services/events.py:7-9` toma el primer evento; `backend/src/api/payments.py:41` usa `event.price`.
- Frontend: `frontend/src/pages/index.tsx:55`, `:97`, `:101`, `:105`, `:112`, `:118`, `:122`; `frontend/src/pages/checkout.tsx:161`; email con asunto fijo en `backend/src/services/email.py:24`.

Cambiar nombre, precio, fecha o capacidad exige tocar varios archivos y desplegar.

### Decisión propuesta

Persistir la configuración en `events` y exponerla por API pública. El backend es la autoridad. El frontend solo renderiza.

Campos mínimos: `slug`, `name`, `short_description`, `description`, `event_date`, `start_time`, `timezone`, `venue_name`, `venue_address`, `city`, `capacity`, `price`, `currency`, `max_tickets_per_purchase`, `sales_status`, `is_published`, `sale_starts_at`, `sale_ends_at`, `hero_image_url`, `theme_config`, `terms_text`, `version`.

### Decisión sobre capacidad y fecha pendientes

- `capacity` y `event_date`/`start_time` pueden ser `NULL` mientras el evento está en `draft`.
- La publicación y la venta exigen valores válidos. Un check constraint y la validación de servicio lo garantizan.
- No se inventa una capacidad ni una fecha. El evento inicial se crea en borrador (T015) cuando el propietario confirme sus datos; el esquema no lo inserta.

### Autorización

El propietario confirmó autenticación con **usuario y contraseña**, solo para él, distinta de la credencial del scanner. El mecanismo quedó resuelto en D-11 (2026-11-06, opción 1: credencial única, hash seguro, sesión con cookie firmada y auditoría). No se implementan cuentas de comprador ni RBAC. Cada cambio se audita en `event_audit_log`.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Variables de entorno para nombre/precio/fecha | Rechazada: requiere redeploy y no deja historial. |
| Archivo de configuración versionado | Rechazada: mismo problema, y mezcla configuración con código. |
| Panel de administración completo | Elegido: el propietario necesita operar el evento sin tocar código. |
| Base de datos + API administrativa | Elegida: cambio sin despliegue, auditable y testeable. |

---

## R3. Precio y snapshot de compra

### Problema

`payment.amount` se calcula al crear el pago (`backend/src/api/payments.py:112`), pero la preferencia de Mercado Pago se construye con `float(event.price)` en el momento de responder (`:41`). Si el precio cambia entre la creación y la respuesta idempotente, el importe de la preferencia puede diferir del importe guardado.

### Decisión propuesta

Guardar en `payments`:

- `unit_price` (Decimal, snapshot).
- `quantity` (total de entradas).
- `subtotal_amount` (`unit_price * quantity`).
- `amount` (total cobrado = `unit_price * quantity`).
- `pricing_snapshot` (JSONB con el precio aplicado y su versión).
- `currency`.

La preferencia de MP y la verificación del webhook usan el snapshot, nunca el precio vigente del evento.

### Regla de no retroactividad

- Compra iniciada antes de un cambio de precio: conserva `unit_price` y `amount`.
- Compra nueva: usa el precio vigente al momento de iniciar.
- Si la preferencia original expiró y debe recrearse, se recrea con el mismo snapshot.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Recalcular siempre desde `events.price` | Rechazada: viola el precio acordado y permite cambios retroactivos. |
| Guardar solo `amount` total | Insuficiente: no permite auditar ni verificar el webhook con detalle. |
| Snapshot JSON único | Válida, pero se prefieren columnas clave para consultas y constraints, más JSON para el detalle. |

---

## R4. Promociones (fuera del MVP)

### Problema

No existe modelo de promociones en el código. El propietario confirmó que **promociones, códigos, 2x1 y entradas bonificadas quedan fuera del MVP** y no están aprobadas (D-05 y D-12 fuera del MVP).

### Decisión

- No se implementa tabla, endpoint, configuración ni snapshot de promoción.
- Los requisitos FR-028..FR-036 se conservan como IDs retirados, sin reutilizarse para otra funcionalidad.
- Precio único por evento; `amount = unit_price * quantity`.
- Una futura promoción exigirá su propia especificación, decisión comercial y auditoría.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Incluir 2x1 en el MVP | Rechazada por el propietario: no está aprobada. |
| Motor de cupones/campañas | Rechazada: complejidad no justificada. |
| Dejarlo fuera y documentarlo | Elegida. |

---
## R5. Idempotencia de inicio de compra

### Problema

El backend busca un pago existente por `idempotency_key` (`backend/src/api/payments.py:75-90`), pero:

- No hay `idempotency_payload_hash`; compara campos manualmente.
- En caso de reutilización, vuelve a crear una preferencia de Mercado Pago (`:83-90` llama a `_build_start_response`), generando múltiples preferencias para el mismo pago.
- La carrera entre dos solicitudes con la misma clave puede terminar en un error de unicidad no controlado.
- El frontend genera una clave nueva en cada llamada (`frontend/src/services/api.ts:55`), por lo que un reintento de red después de crear el pago puede duplicar la compra y la reserva.

### Decisión propuesta

- El frontend debe generar una clave por intento de compra y **persistirla** hasta que la compra se complete o el usuario reinicie explícitamente el formulario.
- El backend guarda `idempotency_payload_hash` (hash canónico de evento, comprador, email normalizado, cantidad y `companion_names` si se enviaron —mismos elementos en el mismo orden, incluidos los `null`—).
- Misma clave + mismo hash: devolver el mismo pago y la misma preferencia si existe; si la preferencia no existe o expiró, recrearla desde el snapshot de forma idempotente.
- Misma clave + hash distinto: 409 `IDEMPOTENCY_CONFLICT`.
- La restricción UNIQUE sigue siendo la red de seguridad; la violación debe traducirse a una respuesta idempotente, no a un 500.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Confiar solo en el estado del pago | Insuficiente: no cubre reintentos antes del webhook. |
| Idempotencia en Redis | Rechazada: infraestructura adicional. |
| Clave generada por el backend | No aplica: el cliente necesita reintentar la misma operación. |

---

## R6. Webhook: firma, deduplicación y atomicidad

### Problema

`backend/src/api/webhooks.py:100-123`:

- Lee el pago y decide con `if payment.status == "pending"` sin un UPDATE condicional ni lock.
- Dos webhooks concurrentes pueden ver `pending` y ambos emitir tickets.
- No registra el identificador de la notificación para deduplicar.
- No verifica el importe ni la moneda reportados por Mercado Pago.
- Solo procesa transiciones desde `pending`; un reembolso posterior a `approved` se ignora.
- Si no hay `MERCADO_PAGO_WEBHOOK_SECRET`, la verificación se omite (`backend/src/services/mercadopago.py:106-109`), lo que es aceptable solo en desarrollo local explícito.

### Decisión propuesta

1. Validar firma con el algoritmo documentado por Mercado Pago; en producción, firma obligatoria.
2. Registrar `webhook_events` con `provider_event_id` o huella del payload. Solo una notificación `processed` o `ignored` se responde como duplicada; las que quedaron en `received`, `processing` o `error` se reprocesan (`data-model.md` §3.5, §4.9).
3. Consultar siempre el pago real en la API de Mercado Pago.
4. Verificar `external_reference`, `transaction_amount`, `currency_id` y estado contra el snapshot.
5. Bloquear la fila del pago (`SELECT ... FOR UPDATE`) y usar transiciones condicionales (`WHERE reservation_status = 'held'` para aprobar), aplicando la tabla de `data-model.md` §3.3.2. Un cobro con la reserva ya liberada pasa a `late_approved` sin emitir.
6. Emitir tickets con `(payment_id, ticket_sequence)` único.
7. Encolar email en la misma transacción.
8. Responder 200 solo tras confirmar la transacción (o para duplicados/ignorados); 400 para firma inválida; 500 para errores transitorios. Si el proveedor reintenta o no tras un 500 debe verificarse (V-06); la recuperación no depende de ello gracias al barrido (FR-119).

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Confiar en el body del webhook | Rechazada: puede ser reenviado o falsificado. |
| Solo idempotencia por estado del pago | Insuficiente ante concurrencia; se necesita lock/condición y unicidad. |
| Cola externa | Rechazada: no justificada para este volumen. |

---

## R7. Emisión de tickets

### Problema

`backend/src/services/tickets.py` crea un ticket por unidad, pero no registra secuencia ni tipo (pago/bonificado). Sin una restricción única por compra/secuencia, un webhook duplicado o concurrente puede duplicar tickets. El QR se genera desde `qr_token`, y la respuesta del ticket expone `qr_code_url` con ese token (`backend/src/api/tickets.py:57-59`), contradiciendo la intención de no exponerlo.

### Decisión propuesta

- `tickets.ticket_sequence` (1..N) y UNIQUE `(payment_id, ticket_sequence)`.
- `payments.unit_price` (precio unitario congelado al iniciar la compra). No existen tipos de entrada, bonificadas ni promociones en el MVP (D-05, D-12).
- Emisión idempotente: si ya existen tickets para el pago, no volver a crearlos.
- La vista del ticket usa un endpoint de QR basado en `access_token`; el `qr_token` no se devuelve en JSON.
- El QR contiene solo el token opaco.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Solo UUID de ticket como clave | Insuficiente para detectar duplicados de emisión. |
| Exponer `qr_token` al frontend | Rechazada: superficie innecesaria. |
| Firmar el QR con HMAC ahora | Pospuesto: la Constitución no fija el mecanismo; el token opaco + validación server-side es suficiente para el MVP. |

---

## R8. Email

### Problema

`backend/src/api/webhooks.py:125-127` envía un email por ticket, después del commit, de forma síncrona. `backend/src/services/email.py:68-85` registra fallas pero no reintenta. Si el proceso muere después del commit y antes del envío, la entrada no se entrega por email. Si se reintenta el webhook, no se reenvía porque el pago ya está `approved`.

### Decisión propuesta

- `email_outbox` con una fila por compra/plantilla, creada en la misma transacción de aprobación.
- Un remitente (proceso liviano o comando programado) toma registros con un lease (`locked_until`), envía y marca `sent`; errores van a `failed` con `next_attempt_at`; un `sending` con lease vencido vuelve a ser elegible (FR-120). La entrega es "al menos una vez".
- Un solo email por compra con todas las entradas (hasta 5), enlaces y QR.
- Idempotencia por `(payment_id, template)`; no se duplica el correo.
- La emisión nunca depende del éxito del email.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Envío síncrono post-commit | Rechazada: pierde correos y bloquea el webhook. |
| Cola externa (SQS/RabbitMQ) | Rechazada: infraestructura no justificada. |
| Outbox en PostgreSQL | Elegida: simple, transaccional y reintentable. |

---

## R9. Seguridad de tokens, QR y datos personales

### Problema

- `backend/src/api/tickets.py:66` devuelve `buyer_email` a cualquiera que tenga el enlace.
- `backend/src/api/tickets.py:57-59` expone `qr_token` en `qr_code_url`.
- `frontend/src/services/api.ts:57` y `frontend/src/pages/checkout.tsx:43` registran datos del comprador en consola; `backend/src/api/payments.py:70` imprime el body.
- El token de acceso no expira y no hay headers de caché.
- El scanner usa un secreto estático compartido (`backend/src/api/scanner.py:19-24`) y no tiene contexto de evento.

### Decisión propuesta

- No devolver email completo en la vista del ticket; devolver nombre/apellido y, si se necesita, email enmascarado.
- QR por endpoint de acceso: `GET /v1/tickets/{access_token}/qr.png`.
- `Cache-Control: no-store` y `Referrer-Policy: no-referrer` en respuestas con PII.
- Eliminar logs de PII y tokens.
- Scanner con contexto de evento obligatorio en la ruta nueva.
- Mantener la credencial del scanner separada de la de administración (mecanismo D-11); comparación en tiempo constante.
- Rate limiting en endpoints sensibles.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Mantener email completo en la vista | Rechazada por minimización de datos. |
| Token de acceso con expiración o revocación | Sin decidir (D-16). La especificación no implementa ninguna de las dos; el riesgo de no expiración no está aceptado. |
| QR firmado con HMAC | Pospuesto; no es necesario para el uso único server-side. |

---

## R10. Scanner y multi-evento

### Problema

`backend/src/api/scanner.py:43-49` valida cualquier `qr_token` sin filtrar por evento. En un escenario multi-evento, una entrada de otro evento sería aceptada si el token es válido. Además, `backend/src/api/scanner.py:70-83` asume que cualquier estado distinto de `used` es `cancelled`, lo que puede clasificar mal un estado futuro.

### Decisión propuesta

> **Alcance**: R10 describe el scanner, que es **post-MVP** por D-20 (2026-11-06). Se mantiene como diseño para la segunda entrega; no forma parte de las tareas del MVP ni bloquea G-IMPL.

- Ruta nueva: `POST /v1/events/{event_slug}/tickets/{qr_token}/validate`.
- Verificar `ticket.event_id == event.id` antes de consumir; si no coincide, responder `valid: false`, `reason: WRONG_EVENT`, sin cambiar estado.
- Sin contexto de evento responde `409 EVENT_CONTEXT_REQUIRED` (FR-121). La validación no depende del estado de venta, para que funcione la noche del evento con la venta cerrada.
- Respuesta sin PII ni identificadores internos: `valid`, `reason`, `ticket_status`, `ticket_ref`, `event` (`contracts.md` §6.1).
- La UI del scanner debe seleccionar el evento y mostrar su nombre.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Validar solo por `qr_token` | Rechazada: no cumple el requisito de no aceptar entradas de otro evento. |
| Incluir `event_id` en el QR y confiar en el cliente | Rechazada: el backend debe verificar contra la base. |
| Un secreto de scanner por evento | Pospuesto; se puede agregar en la fase multi-evento con RBAC. |

---

## R11. Multi-evento: qué preparar ahora y qué posponer

### Decisión propuesta

**Preparar ahora (bajo riesgo, alto costo de postergar):**

- `payments.event_id` desde el esquema inicial.
- `events.slug` único y configuración por evento.
- Snapshot de precio por compra.
- Contexto de evento en el contrato del scanner.
- Rutas por evento (`/events/{slug}`) y `/` para el evento activo.
- `tickets.event_id` ya existe; conservarlo y usarlo.

**Posponer (mayor costo, no necesario para el MVP):**

- Página principal con listado y filtros.
- Administración de múltiples eventos con roles.
- Cuentas de organizador / multi-tenant.
- Multi-moneda.
- Asientos numerados.
- Reportes avanzados y conciliación contable.
- Scanner offline.
- Transferencia/reventa de entradas.

### Justificación

El costo de agregar `event_id` a pagos después de vender es alto y ambiguo: hay que decidir a qué evento pertenece cada pago sin información confiable. En cambio, el listado de eventos es una capa de presentación que se puede agregar después sin migración de datos. Preparar el modelo ahora reduce riesgo; construir un marketplace ahora distrae del objetivo de entregar una ticketera confiable.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Implementar todo multi-evento ahora | Rechazada: aumenta alcance y riesgo antes del evento. |
| No preparar nada | Rechazada: agregar `event_id` después sería costoso y ambiguo. |
| Preparar modelo/contratos y posponer UI | Elegida. |

---

## R12. Migraciones y conservación de datos

### Problema

- Solo existe una migración (`alembic/versions/20260101_0001_initial.py`); no hay múltiples heads hoy, pero el implementador debe verificarlo antes de crear la nueva.
- La migración crea `payments.status` como `VARCHAR(20)` (`:46`), mientras el modelo usa `SQLAlchemyEnum(... create_type=False)` (`backend/src/models/payment.py:40-50`). En PostgreSQL esto puede producir un desajuste de tipo (enum esperado por el modelo vs varchar real). Debe verificarse y alinearse antes de vender.
- El seed del evento está en la migración inicial (`:86-89`); en la base nueva no se reutiliza ni se edita esa migración.
- `backend/tests/conftest.py:3` usa SQLite y `Base.metadata.create_all` (`:22-52`), por lo que no prueba migraciones ni el esquema real.

### Decisión propuesta

- Esquema inicial creado desde cero; no hay migración de datos del proyecto original.
- Antes: `alembic heads`, base vacía, ensayo en base aislada.
- Sin backfill: no se importan pagos, tickets ni eventos históricos.
- El evento inicial se inserta desde el panel cuando el propietario confirme sus datos (T015).
- No eliminar ni recrear tablas del proyecto original; son bases separadas.
- `downgrade` reversible en estructura mientras la base no tenga datos de producción; documentar la excepción y exigir backup.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Importar los datos del proyecto original | Rechazada por el propietario: base nueva y separada. |
| Borrar y recrear tablas del original | Rechazada: el original debe quedar intacto. |
| Reutilizar el seed de la migración inicial | Rechazada: datos comerciales pendientes y sin verificar. |

---
## R13. Fechas, zonas horarias y moneda

### Problema

`events.date` es `DATE` y `events.time` es `TIME` sin zona horaria (`backend/src/models/event.py:19-20`). Los timestamps usan `timezone=True`, pero SQLite no conserva zona. Los importes son `Numeric(10,2)` en DB y `float` en la API (`backend/src/schemas.py:31`), lo que puede perder precisión.

### Decisión propuesta

- Fecha del evento: `DATE` + `TIME` + `timezone` IANA (por ejemplo `America/Argentina/Buenos_Aires`).
- Timestamps técnicos: `TIMESTAMPTZ` en UTC.
- Mostrar fecha/hora en la zona del evento.
- Importes: `NUMERIC(12,2)` en DB; `Decimal` en backend; API con cadena decimal exacta (por ejemplo `"10000.00"`), no `float`.
- Moneda: `currency` a nivel evento, ARS para el objetivo inmediato. Multi-moneda fuera de alcance.
- No usar `float` para cálculos de precio, descuento ni conciliación.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Guardar todo en UTC y mostrar en cliente | Válida para timestamps, pero la fecha/hora del evento es un dato local y debe conservarse con su zona. |
| Enteros en centavos | Válida y exacta; se puede adoptar si el equipo prefiere. Se documenta como alternativa, pero la spec usa decimal exacto para no cambiar el contrato más de lo necesario. |
| `float` | Rechazada. |

---

## R14. Observabilidad y operación

### Decisión propuesta

- Logs estructurados con `request_id`, `event_id`, `payment_id` (UUID opaco) y resultado; sin email, nombre, token ni secretos.
- Auditoría de webhooks y de cambios comerciales.
- Alerta cuando un pago aprobado no puede emitir tickets por inconsistencia de importe.
- Health check con estado de DB y versión de migración.
- Migración explícita en despliegue, con backup previo. No ejecutar migraciones destructivas automáticamente al iniciar la aplicación en producción.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Solo logs de texto libre | Insuficiente para diagnosticar incidentes de pago. |
| APM externo | Pospuesto; no es necesario para el MVP. |

---

## R15. Compatibilidad de rutas y datos históricos

### Decisión propuesta

- La plataforma nueva expone `GET /v1/tickets/{access_token}` y `POST /v1/events/{event_slug}/tickets/{qr_token}/validate`; el proyecto original conserva sus propias rutas.
- Rutas nuevas con evento explícito desde el inicio.
- Sin `event_slug` el scanner responde `409 EVENT_CONTEXT_REQUIRED` (FR-121).
- `/` muestra el evento activo publicado; `/events/{slug}` es la ruta estable.
- Las entradas del proyecto original conservan su `event_id` y su acceso en su propio despliegue.
- No se reasignan ni se importan pagos o tickets del proyecto original.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Reutilizar las rutas del proyecto original | Rechazada: mezcla dos plataformas y confunde datos. |
| Compartir base de datos con el original | Rechazada: el original debe quedar intacto y separado. |
| Plataforma y base nuevas, sin rutas legacy | Elegida. |

---

## R16. Gobernanza: Constitución y enmienda

### Problema

La Constitución existe y es la autoridad máxima. La versión v1.0.0 del proyecto original excluía multi-evento; en esta copia rige la **v1.1.0**, que lo permite con salvaguardas.

### Decisión propuesta

- No recrear la Constitución ni inventar su contenido.
- `constitution-amendment-proposal.md` fue aprobada por el propietario y la enmienda está aplicada (B-01 cerrado en esta copia).
- Alcance generalizado con salvaguardas: aislamiento por evento, preservación del original y prohibición de multi-organización, sectores, promociones, cuentas de comprador y reventa.
- Mantener intactos los principios de pago antes de emisión, idempotencia, auditoría y seguridad.
- `plan.md`, `spec.md` y `tasks.md` ya reflejan la v1.1.0; B-01 no bloquea G-IMPL.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Ignorar la Constitución y documentar multi-evento como si estuviera permitido | Rechazada: viola la gobernanza. |
| Recrear la Constitución desde cero | Rechazada: el archivo existe; destruiría autoridad e historial. |
| Enmienda explícita, aprobada y aplicada | Elegida. |

---

## R17. Recuperación de pagos varados sin webhook

### Problema

Si el webhook nunca llega, el comprador puede haber pagado y el sistema mantiene el pago `pending` hasta que expire la reserva. No existía un mecanismo de recuperación.

### Decisión propuesta

- Endpoint administrativo `POST /v1/admin/payments/{payment_id}/reconcile`.
- Consulta el pago real en Mercado Pago; no confía en el navegador.
- Verifica `external_reference`, importe, moneda y estado contra el snapshot.
- Reutiliza la transición condicional idempotente del webhook.
- Admite pagos en cualquier estado (incluidos `expired` y `rejected`); si el proveedor informa aprobado con la reserva liberada, pasa a `late_approved`, no emite y abre revisión con `LATE_APPROVAL`.
- Audita actor, motivo y resultado.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Barrido automático de pagos recientes no resueltos | **Elegido como complemento** (FR-119, T049): es la única forma de recuperar notificaciones fallidas sin depender de los reintentos del proveedor. Comando idempotente, sin colas externas. |
| Emitir manualmente desde el panel | Rechazada: sin verificación contra el proveedor se puede emitir sin pago. |
| Reconciliación administrativa | Elegida. |

---

## R18. Decisiones comerciales y trabajo seguro

### Problema

Las decisiones del propietario no pueden inventarse. Bloquear toda la documentación por ellas impide avanzar; ignorarlas produce una spec falsa.

### Decisión propuesta

- Clasificar el trabajo en documental, preparación reversible, código provisional, operaciones reales y publicación/venta (`decisions.md` §2).
- Documentar cada decisión con responsable, opciones, recomendación técnica, consecuencia, tareas bloqueadas y trabajo seguro.
- Mantener el evento en `draft` y la venta cerrada mientras falten datos obligatorios.
- No hardcodear valores comerciales provisionales como definitivos.
- No marcar decisiones como aprobadas sin evidencia del propietario.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Inventar valores plausibles | Rechazada: genera una spec que parece completa pero es falsa. |
| Detener toda la corrección documental | Rechazada: impide llegar a una revisión útil. |
| Documentar decisiones y bloquear solo lo que depende de ellas | Elegida. |

---

## R19. Verificaciones pendientes en la documentación oficial de Mercado Pago

Ningún requisito asume un comportamiento del proveedor sin verificarlo. Estas verificaciones se ejecutan en T005 y su resultado se registra con fuente citada. Si contradicen el diseño, se corrige la documentación antes de implementar T036 y T039.

**Estado (2026-12-11)**: V-01..V-07 verificadas contra la documentación oficial de Mercado Pago y aplicadas en el código (estados y `status_detail`, vigencia de la preferencia, exclusión de tipos de pago, búsqueda por `external_reference`, reintentos y firma de notificaciones, importe sin cargos financieros). Se agregó `binary_mode = true` (D-25). **Pendiente**: una compra de punta a punta en el sandbox de Mercado Pago.

| ID | Pregunta | Afecta |
|---|---|---|
| V-01 | Lista vigente de valores de `status` y `status_detail` del pago, y campo que informa el importe devuelto (devolución parcial). | `data-model.md` §3.3.1, FR-113, FR-116 |
| V-02 | Campos de la preferencia que limitan su vigencia (por ejemplo, fecha de expiración) y su efecto sobre los intentos de pago. | FR-118, D-18 |
| V-03 | Campos de la preferencia que excluyen tipos o medios de pago, y plazos de acreditación de los medios diferidos. | FR-118, D-18 |
| V-04 | Si una misma preferencia admite varios intentos de pago y cómo se relacionan con `external_reference`. | FR-114, §4.7 |
| V-05 | Método para buscar los pagos asociados a un `external_reference`. | FR-101, FR-119 |
| V-06 | Política de reintentos de notificaciones ante respuestas no 2xx, y formato y algoritmo vigentes de la firma. | FR-049, FR-117 |
| V-07 | Campo que representa el importe de la compra sin cargos financieros (cuotas) para comparar con el snapshot. | FR-051 |

## R20. Pago tardío y medios de pago

### Problema

La auditoría detectó que la limpieza de reservas pasaba la compra a un estado terminal y que un cobro aprobado después se ignoraba: cobrado, sin entradas, sin alerta y sin recuperación (E-03, N-02, N-03). La preferencia no tenía vigencia alineada con la reserva.

### Decisión propuesta (técnica, no comercial)

- La expiración pasa la compra a `expired` y libera la reserva una sola vez (`reservation_status`).
- Un cobro aprobado sobre una compra liberada pasa a `late_approved`: sin entradas, sin cambio de capacidad, revisión y alerta (FR-115). Se detecta por webhook, reconciliación o barrido.
- La acción posterior (devolver o emitir revalidando capacidad) es B-08, pendiente. Mientras tanto, la emisión tardía está deshabilitada.
- La preferencia se crea con vigencia que no excede la reserva y con medios de pago explícitos (FR-118). Qué medios se permiten es D-18, pendiente.

### Alternativas evaluadas

| Alternativa | Veredicto |
|---|---|
| Emitir automáticamente si hay capacidad | Rechazada como default: es una decisión comercial (B-08) y puede vender una unidad que otro comprador espera. |
| Reservar indefinidamente hasta que el proveedor resuelva | Rechazada: bloquea capacidad sin límite. |
| Ignorar cobros tardíos | Rechazada: cobro sin entrada ni alerta. |
| Estado `late_approved` con revisión | Elegida. |

---

## Decisiones abiertas que requieren aprobación

| ID | Pregunta | Estado |
|---|---|---|
| D-01 | Fecha 12 o 13/12/2026 | Pendiente |
| D-02 | Capacidad total | Pendiente |
| D-03 | Precio final | Pendiente (10.000 es referencia) |
| D-04 | Horario | Pendiente |
| D-05 | 2x1 y regla de impares/1 entrada | Fuera del MVP (no aprobada) |
| D-06 | Devoluciones y liberación de capacidad | Abierta: sin confirmación registrada; el reembolso manual con registro es el comportamiento seguro; automatización pendiente |
| D-07 | Ventana de venta | Pendiente |
| D-08 | Dirección/ciudad | Pendiente |
| D-09 | Textos, artistas, imágenes | Pendiente |
| D-10 | ¿Plataforma nueva o reutilización del original? | Resuelta: plataforma y base nuevas, sin importación |
| D-11 | Administrador y credencial | **Resuelta (2026-11-06)**: credencial única, hash seguro, sesión protegida |
| D-12 | ¿Máximo 5 incluye bonificadas? | Fuera del MVP (no aprobada): sin bonificadas en el MVP |
| D-13 | ¿Se mantiene el proyecto original accesible? | Resuelta: intacto y separado |
| D-14 | ¿Misma cuenta de Mercado Pago? | Pendiente |
| D-15 | Proveedor/remitente de email | Pendiente |
| D-16 | Expiración/revocación del `access_token` | Pendiente; riesgo residual documentado |
| D-17 | Límite por persona entre compras | Pendiente; sin identidad verificada |
| D-18 | Medios de pago permitidos y vigencia de la preferencia | Pendiente |
| D-19 | Retención de datos personales y backups | Pendiente |
| D-20 | ¿El scanner entra en la primera entrega? | **Resuelta (2026-11-06)**: postergado. **Modificada (2026-12-11)**: backend implementado (T060, T061, T063); pantalla pendiente (T062) |
| D-21 | ¿Listado de compradores en el MVP? | **Resuelta (2026-11-06)**: sí, con email enmascarado y revelado auditado |
| D-22 | ¿Nombres opcionales de acompañantes? | **Resuelta (2026-11-06)**: sí, datos opcionales sin valor de identidad |
| D-23 | ¿Registro manual de ingresos en el MVP? | **Resuelta (2026-11-06)**: no; `used` es derivada |

## Conclusión

La arquitectura del proyecto original es una referencia razonable, pero la plataforma nueva se construye sobre una base de datos nueva y no hereda sus defectos. El diseño corrige capacidad, idempotencia, snapshot de precio y verificación de importe, y usa un solo evento activo. Las decisiones comerciales pendientes son bloqueantes humanos, no técnicos. La Constitución v1.1.0 ya permite el alcance multi-evento en esta copia.
