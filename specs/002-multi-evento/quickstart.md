# Quickstart: validación de la plataforma multi-evento

**Estado**: Guía para la futura implementación y revisión (segunda corrección, 2026-10-27; revisión T009 2026-11-08). **No ejecutar durante la etapa de especificación.**
**Objetivo**: validar los requisitos de `spec.md` en un entorno aislado, sin tocar producción ni datos reales.

## 0. Antes de empezar

Esta guía se usa a partir de la puerta **G-IMPL** de `decisions.md` §5 (las secciones 1–2 pueden usarse desde **G-PREP** para T004, T005 y T010). No reemplaza esas puertas.

- La Constitución vigente es v1.1.0 (`.specify/memory/constitution.md`); no recrearla. B-01 está aplicada en esta copia.
- Existe una copia restaurable de la base y un entorno descartable.
- Para operar con credenciales reales (G-OPS) B-02 debe estar cerrado según su criterio único.

**No usar** la base de producción ni la base de desarrollo compartida para ensayar el esquema.

## 1. Requisitos

| Herramienta | Versión |
|---|---|
| Docker + Docker Compose | Compose v2. |
| Python | 3.11+. |
| Node.js | 18+. |
| PostgreSQL | 16 (`postgres:16-alpine`). |
| `curl` o cliente HTTP | — |
| `psql` | — |

## 2. Entorno aislado

### 2.1 Variables de entorno

Las variables y perfiles están definidos en `operations.md` §2.2 (única fuente). Para el entorno aislado se usa `APP_ENV=test` (o `local`). Ejemplo con placeholders:

```dotenv
APP_ENV=test
POSTGRES_USER=festival_test
POSTGRES_PASSWORD=<password-de-prueba>
POSTGRES_DB=festival_test
DATABASE_URL=postgresql+psycopg2://festival_test:<password-de-prueba>@localhost:5433/festival_test
BACKEND_PUBLIC_URL=http://localhost:8000
FRONTEND_PUBLIC_URL=http://localhost:3000
CORS_ORIGINS=["http://localhost:3000"]
SCANNER_SECRET=<credencial-scanner-de-prueba>
ADMIN_USER=admin
ADMIN_CREDENTIAL_HASH=<hash-de-prueba-generado-localmente>
MERCADO_PAGO_ACCESS_TOKEN=<token-sandbox>
MERCADO_PAGO_PUBLIC_KEY=<public-key-sandbox>
MERCADO_PAGO_WEBHOOK_SECRET=<secreto-webhook-sandbox>
MP_ALLOWED_PAYMENT_TYPES=<valores-de-prueba>
RESERVATION_TTL_MINUTES=15
SMTP_HOST=<host-de-prueba>
SMTP_PORT=587
SMTP_USER=<usuario-de-prueba>
SMTP_PASSWORD=<password-de-prueba>
SMTP_FROM=<remitente-de-prueba>
```

Reglas: credencial de administración distinta de la del scanner; no usar valores por defecto del código; no commitear `.env`; buzón de pruebas para email (Mailtrap, MailHog o equivalente). `RESERVATION_TTL_MINUTES` **todavía no existe en el código**: el valor 15 está fijo en `backend/src/api/payments.py:115`. La variable debe implementarse (T018) antes de configurarla; el valor productivo depende de D-18.

### 2.2 Base de datos descartable

```powershell
docker run --name festival-test-db `
  -e POSTGRES_USER=festival_test `
  -e POSTGRES_PASSWORD=<password-de-prueba> `
  -e POSTGRES_DB=festival_test `
  -p 5433:5432 `
  -d postgres:16-alpine
```

Alternativa: servicio `db` del compose con un volumen y una base exclusivos de prueba. **No** reutilizar el volumen de desarrollo.

### 2.3 Backend

```powershell
pip install -r backend/requirements.txt
pip install pytest
$env:DATABASE_URL = "postgresql+psycopg2://festival_test:<password>@localhost:5433/festival_test"
alembic heads
alembic upgrade head
uvicorn src.main:app --app-dir backend --reload --port 8000
```

> Coincide con `backend/Dockerfile` (`uvicorn src.main:app --app-dir backend`). Ejecutar desde la raíz del repositorio. La forma `backend.src.main:app` solo resuelve desde la raíz porque existen `backend/__init__.py` y `backend/src/__init__.py`, pero no es la invocación de la imagen ni la que debe documentarse.

### 2.4 Frontend

```powershell
cd frontend
npm install
$env:NEXT_PUBLIC_API_URL = "http://localhost:8000/v1"
npm run dev
```

## 3. Ensayo del esquema inicial

> Solo después de implementar el esquema inicial (T014). Orden: `data-model.md` §6.

### 3.1 Antes

```powershell
alembic heads
```

Confirmar que la base de ensayo está vacía (base nueva, sin datos del proyecto original).

### 3.2 Durante

```powershell
alembic upgrade head
```

```sql
SELECT data_type, udt_name, character_maximum_length
FROM information_schema.columns
WHERE table_name = 'payments' AND column_name = 'status';

SELECT COUNT(*) FROM events;
SELECT COUNT(*) FROM payments;
SELECT COUNT(*) FROM tickets;
```

Criterios: una cabeza; tipo de `payments.status` alineado con el modelo; tablas creadas; `events`, `payments` y `tickets` vacías; no existe ningún evento creado por el esquema; el proyecto original no fue tocado.

### 3.3 Reversión controlada

```powershell
alembic downgrade base
```

Verificar que la estructura desaparece sin afectar la base del proyecto original. Documentar la excepción si la base ya tiene datos.
## 4. Escenarios de aceptación

### 4.1 Configuración del evento (US2)

Usa un evento sintético de prueba. El evento inicial solo existe cuando el propietario confirma sus datos (T015).

1. `GET /v1/admin/events/{slug}` con usuario y contraseña: borrador con fecha, hora, lugar, precio y capacidad nulas.
2. `GET /v1/events/{slug}` sin credencial: `404` (SC-023).
3. `POST .../publish`: `422 MISSING_EVENT_DATA`.
4. `PATCH` con datos sintéticos, `If-Match`, `reason`.
5. Publicar: `GET /v1/events/{slug}` responde `200` y `sales_status` sigue sin `on_sale` (publicar no abre la venta).
6. `POST .../sales` con `open`; luego `GET` muestra `on_sale`.
7. `GET .../audit`: registros con `before`, `after`, actor y motivo; un cambio de capacidad queda auditado.

### 4.2 Compra (US1)

1. `POST /v1/payments/start` con `quantity: 2` dos veces con la misma `Idempotency-Key`: mismo `payment_id`, una reserva.
2. En base: `reserved_quantity += 2`, `reservation_status = 'held'`, `preference_expires_at <= expires_at`.
3. Webhook aprobado con el pago sandbox: `reserved -= 2`, `sold += 2`, 2 tickets, 1 fila de outbox, `reservation_status = 'converted'`.
4. Reentrega del webhook: `200 duplicate`; sin tickets nuevos.
5. Vista del ticket: sin email completo, sin `qr_token`, sin `id`; `qr_code_url` con el mismo `access_token`.
6. Escaneo: válido una vez; segundo escaneo `ALREADY_USED`. **(Post-MVP, D-20: el flujo del MVP termina en el paso 5.)**

### 4.3 Panel administrativo (US4)

1. Login con usuario y contraseña del propietario: sesión válida; sin credencial `401`; credencial del scanner `401`/`403`.
2. `GET /v1/admin/events/{slug}` muestra vendidas, disponibilidad, reservas activas, pagos y entradas usadas.
3. Cambiar la capacidad registra `event.capacity` en `event_audit_log` con actor, valor anterior, valor nuevo y motivo.
4. Intentar reducir la capacidad por debajo de `reserved + sold`: `409 CAPACITY_BELOW_COMMITTED`, sin cambios.
5. No existe ningún endpoint de promociones: `404`.
### 4.4 Capacidad y concurrencia (US5)

**Contra PostgreSQL, no SQLite.**

1. Capacidad 10; 50 solicitudes concurrentes de 1 entrada: exactamente 10 reservas; 40 `CAPACITY_EXCEEDED` o `SOLD_OUT`.
2. Aprobar los pagos: `reserved + sold <= 10`; 10 tickets.
3. Dejar vencer una reserva y ejecutar la limpieza dos veces en paralelo: se libera una sola vez.
4. Con `available = 0`, vencer una reserva: la venta continúa sin acción administrativa.
5. Webhook con importe alterado: sin tickets; `review_required`, `AMOUNT_MISMATCH`.

### 4.5 Scanner (backend implementado el 2026-12-11, D-20 modificada; pantalla pendiente) y multi-evento (US6)

1. Evento A con `validation_enabled = true` y venta `closed`: entrada de A válida (SC-024).
2. Entrada de A con contexto de B: `WRONG_EVENT`, sigue `active`.
3. Evento con `validation_enabled = false`: `409 VALIDATION_NOT_ENABLED`, sin consumir.
4. Dos escaneos simultáneos: exactamente uno válido.
5. Escaneo sin `event_slug`: `409 EVENT_CONTEXT_REQUIRED`.
6. El proyecto original sigue accesible en su propio despliegue; sus datos no se reasignan.

### 4.6 Email (US5)

1. SMTP que falla: tickets emitidos, pago `approved`, email `failed` con `next_attempt_at`.
2. Corregir SMTP: `sent` una vez.
3. Error permanente: `failed_permanent`, sin reintento automático.
4. Simular caída con `sending`: al vencer `locked_until` vuelve a enviarse (SC-022).
5. Reenvío administrativo: tabla de `contracts.md` §3.4 (`EMAIL_IN_PROGRESS`, `force`).

### 4.7 Pago tardío, estados del proveedor y recuperación

1. Compra `pending`; dejar vencer; limpieza → `expired`, reserva liberada.
2. Webhook aprobado: `late_approved`, 0 tickets, contadores sin cambio, revisión `LATE_APPROVAL`, alerta (SC-019). Repetir: idéntico.
3. Estado público: `under_review`.
4. `POST /v1/admin/payments/{id}/review` con `issue_tickets`: `409 REVIEW_POLICY_PENDING` mientras B-08 esté abierto.
5. Otra compra con webhook que nunca llega: reconciliación manual → mismo resultado que el webhook; dos ejecuciones no duplican.
6. Reconciliar un pago `approved`: `200` con `changed: false`.
7. Notificación con fallo simulado (`500`): queda `error`; reentrega o barrido la procesan (SC-020).
8. Matriz de estados: `in_process`, `authorized`, devolución parcial, `refunded`, `in_mediation`, `charged_back`, desconocido y regresión según `data-model.md` §3.3.2; sin cambios automáticos de tickets ni capacidad tras la aprobación (SC-021).

### 4.8 Seguridad

- Admin sin credencial: `401`. Credencial del scanner en admin: `401`/`403`.
- Firma inválida: `400 INVALID_SIGNATURE`.
- Logs sin email, nombre, tokens ni secretos.
- Búsqueda de credenciales en el árbol de trabajo sin coincidencias; la historia de Git según el criterio de B-02.
- Rate limit: `429` con `Retry-After`.
- Perfil `staging` sin una credencial obligatoria: la aplicación no arranca.

## 5. Pruebas automatizadas

```powershell
pytest backend/tests -q
cd frontend
npm run lint
npm run build
alembic heads
alembic upgrade head
alembic downgrade -1
alembic upgrade head
```

PostgreSQL para locks, constraints y concurrencia; SQLite solo para unitarios. No ejecutar pruebas destructivas contra bases compartidas.

## 6. Criterios de salida

Antes de declarar la implementación lista (no reemplaza G-VENTA):

- [ ] Una sola cabeza de Alembic.
- [ ] Tipo real de `payments.status` verificado y alineado.
- [ ] Esquema inicial probado en base aislada y vacía.
- [ ] Sin `event_id` nulo en datos nuevos; el proyecto original no fue importado.
- [ ] Invariantes de capacidad verificadas; pruebas de concurrencia en PostgreSQL (SC-008).
- [ ] Webhook duplicado y concurrente sin duplicar tickets; reproceso tras fallo (SC-006, SC-020).
- [ ] Importe/moneda inconsistentes sin emisión (SC-014).
- [ ] Pago tardío sin emisión ni cambio de capacidad (SC-019).
- [ ] Matriz de estados del proveedor (SC-007, SC-021).
- [ ] Reconciliación manual y barrido idempotentes.
- [ ] Outbox con lease y reenvío (SC-016, SC-022).
- [ ] Borradores con `404` público (SC-023).
- [ ] Ticket sin `qr_token`, `id` ni email completo.
- [ ] Credenciales fuera del árbol, logs y respuestas; B-02 según su criterio.
- [ ] Sin PII en consola del navegador.
- [ ] Sin promociones: no hay tabla, endpoint ni configuración (SC-005 corresponde a auditoría de capacidad).
- [ ] `operations.md` con procedimientos verificados.
- [ ] Listado de compradores con búsqueda `q` (`unaccent`/`pg_trgm`) y revelado auditado de datos personales (T100, T101).
- [ ] Panel de revisión MVP: listado, `annotate`, `close_review` y reenvío de email (T048 alcance MVP, T104, T107 alcance MVP, T109).
- [ ] Acompañantes capturados y persistidos según FR-129 (T102).

El scanner por evento (SC-010, SC-024) es **post-MVP** por D-20: no integra estos criterios de salida.

## 7. Qué no hacer

- No ejecutar `alembic upgrade` contra producción durante el desarrollo.
- No usar la base de producción para pruebas.
- No borrar ni recrear tablas del proyecto original.
- No commitear `.env`, credenciales ni backups con datos personales.
- No inventar fecha, capacidad, precio, política de devoluciones, de pago tardío ni medios de pago.
- No implementar listado ni marketplace antes de estabilizar US1, US2 y US5 (US3 es post-MVP, D-20).
- No confiar en el retorno del navegador.
- No validar concurrencia solo con SQLite.
- No declarar que la Constitución no existe: rige la v1.1.0 en esta copia.
- No declarar pruebas o esquema aprobados sin evidencia.
- No usar sandbox en el perfil `production`.
