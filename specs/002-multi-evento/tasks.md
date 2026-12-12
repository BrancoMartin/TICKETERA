# Tasks: Plataforma de Ticketing Multi-Evento

**Estado**: Lista propuesta (actualización multi-evento, 2026-10-30; revisión T009 2026-11-08; decisiones D-06, D-16, D-17, D-18 y B-08 incorporadas 2026-11-26). El avance de implementación se registra en `odd/tasks/multi-evento-mvp.md`; aquí solo se marca `[x]` con evidencia verificable. **Cierre del backend (2026-12-11)**: se marcan las tareas de backend con evidencia en ese registro (unidades U4-1..U4-8, suite de PostgreSQL en verde); las tareas de interfaz, las `[HUMANO]` y las de validación final siguen abiertas.
**Criterios de bloqueo**: únicamente los de `decisions.md` §5 (puertas G-DOC, G-PREP, G-IMPL, G-OPS, G-VENTA) y los bloqueantes propios de cada tarea (`decisions.md` §6). Este documento no define bloqueos adicionales.
**Fuente**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/contracts.md`, `quickstart.md`, `decisions.md`, `operations.md`.

## Formato

- `[ ]` pendiente; `[x]` completada con evidencia verificable.
- `[P]` paralelizable dentro de la fase si no comparte archivos.
- `[US1]`…`[US6]` historia de usuario.
- `[HUMANO]` decisión u operación del propietario; no es código ni puede ejecutarla un agente.
- **Puerta**: puerta mínima de `decisions.md` §5. **Bloqueada por**: decisiones o bloqueantes propios.
- **Depende de**: solo tareas. Las dependencias no forman ciclos (verificado en la corrección; ver `traceability.md` §9).

---

## Fase 0 — Decisiones, operaciones humanas y preparación

- [ ] **T001 [HUMANO] Verificación de la enmienda constitucional (B-01).** La enmienda ya fue aprobada y aplicada en esta copia (constitución v1.1.0). Un revisor independiente verifica que `spec.md`, `plan.md` y `tasks.md` no contradicen la versión vigente.
  - Puerta: G-DOC. Depende de: T009.
  - Aceptación: verificación de consistencia registrada contra `.specify/memory/constitution.md` v1.1.0 y `constitution-amendment-proposal.md`; el proyecto original conserva su v1.0.0.
  - No hacer: declarar que la Constitución falta, recrearla o aprobar sin el propietario.

- [ ] **T002 [HUMANO] Rotación de credenciales y decisión sobre la historia (B-02).** Operación externa autorizada según `operations.md` §2.5: rotar credenciales de Mercado Pago, webhook, scanner y SMTP; registrar la decisión sobre la historia de Git y, si se decide purgar, ejecutarla con autorización.
  - Puerta: G-DOC (operación independiente del código). Depende de: —.
  - Aceptación: criterio único de cierre de B-02 (`decisions.md`). Informe sin valores.
  - El reemplazo de valores en archivos del repositorio es T018 (código); T002 no lo cierra por sí solo.

- [ ] **T003 [HUMANO] Registro de decisiones abiertas (D-01..D-04, D-07..D-09, D-14, D-15, D-19 y pendientes P-01..P-07).** Cada decisión se registra por separado en `decisions.md` con valor, fecha, responsable y evidencia, cuando el propietario la tome. D-11 y B-04 ya fueron registradas (2026-11-06); D-06, D-16, D-17, D-18 y B-08 (2026-11-26).
  - Puerta: G-DOC. Depende de: —.
  - Aceptación: cada decisión registrada por separado con valor, fecha, responsable y evidencia; ninguna se marca aprobada sin instrucción del propietario.
  - No es un bloqueo en bloque: cada decisión desbloquea solo lo indicado en `decisions.md` §6.

- [ ] **T004 Verificación del esquema inicial y del tipo (B-05).** Confirmar `alembic heads`, que la base está vacía, e inspeccionar el tipo real de `payments.status` en PostgreSQL aislado.
  - Puerta: G-PREP. Depende de: T009.
  - Archivos (solo lectura): `alembic/versions/20260101_0001_initial.py`, `alembic/env.py`, `alembic.ini`.
  - Aceptación: una cabeza; base vacía; tipo real documentado; recomendación de representación registrada.

- [ ] **T005 Verificación del proveedor y sandbox.** Verificar en la documentación oficial vigente de Mercado Pago las cuestiones V-01..V-07 de `research.md` R19 y ejecutar un pago sandbox con webhook firmado en entorno aislado.
  - Puerta: G-PREP. Depende de: T009.
  - Aceptación: cada V-xx con resultado y fuente citada; pago sandbox aprobado y webhook recibido. Las diferencias con `data-model.md` §3.3.1 se reportan para corrección documental antes de T036 y T039.

- [ ] **T006 [HUMANO] Autenticación administrativa (D-11, B-06).** D-11 está resuelta (opción 1, 2026-11-06). Resta documentar y aprobar el procedimiento de custodia y rotación de la credencial única.
  - Puerta: G-DOC. Depende de: —.
  - Aceptación: D-11 registrada; procedimiento de custodia y rotación en `operations.md` §2 confirmado por el propietario; autenticación distinta de la del scanner; sin cuentas de comprador.

- [ ] **T007 [HUMANO] Proveedor de email (D-15).** Confirmar proveedor, remitente, límites y política de reintentos.
  - Puerta: G-DOC. Depende de: —.
  - Aceptación: D-15 registrada; buzón de pruebas funcional; remitente verificado para producción.

- [x] **T008 [HUMANO] Política de pago tardío (B-08).** El propietario decide la acción permitida sobre pagos `late_approved` (opciones en `decisions.md` B-08).
  - Puerta: G-DOC. Depende de: —.
  - Aceptación: B-08 registrado. **Evidencia**: `decisions.md` B-08, registrada el 2026-11-26 por instrucción del propietario. Consecuencia: rige FR-115, nunca hay emisión tardía y la acción `issue_tickets` responde siempre `409 PAYMENT_STATE_CONFLICT`.

- [ ] **T009 Revisión independiente de la documentación.** Un revisor distinto del autor audita `specs/002-multi-evento/` y verifica la consistencia con la constitución v1.1.0.
  - Puerta: G-DOC. Depende de: —.
  - Aceptación: informe con hallazgos y veredicto; no se autocertifica. Su aprobación abre G-PREP.
  - Estado (2026-11-13): revisión dual y **quince rondas de ratificación independiente ejecutadas**; todos los veredictos **no favorables**. Todos los hallazgos, salvo R14-11 (pendiente de aclaración del propietario), (C-01..C-04, O-01..O-19, R2-01..R2-07, R3-01..R3-11, R4-01..R4-09, R5-01..R5-14, R6-01..R6-22, R7-01..R7-18, R8-01..R8-14, R9-01..R9-16, R10-01..R10-17, R11-01..R11-20, R12-01..R12-21, R13-01..R13-16, R14-01..R14-10, R14-12..R14-23, R15-01..R15-09, R15-11..R15-19) fueron corregidos. Quedan abiertos R14-11 (aclaración del propietario) y R15-10 (D-20 frente a la constitución). Evidencia: `audit/T009-INDEPENDENT-REVIEW-REPORT.md` y `audit/T009-FINAL-RATIFICATION.md`. Falta una ratificación favorable del árbol corregido: G-PREP no se considera cumplida.

---

## Fase 1 — Fundaciones de datos y dominio

- [ ] **T010 [P] Infraestructura de pruebas PostgreSQL.** pytest contra PostgreSQL descartable; SQLite solo para unitarios sin semántica de PostgreSQL.
  - Puerta: G-PREP. Depende de: T009.
  - Archivos: `backend/tests/conftest.py`, `backend/pytest.ini` o `backend/pyproject.toml`, `.env.test.example`.
  - Aceptación: una prueba de integración corre contra PostgreSQL aislado; no toca la base de desarrollo.

- [ ] **T011 Preparación del esquema inicial.** Crear el archivo de migración inicial de la base nueva.
  - Puerta: G-IMPL. Bloqueada por: B-05. Depende de: T004.
  - Archivos: `alembic/versions/0001_*.py` (esquema inicial de la base nueva). La migración existente `20260101_0001_initial.py` (esquema de 001 con seed) se **retira o se reemplaza**, no se encadena: no debe quedar una segunda cabeza ni crearse el esquema viejo (SC-018).
  - Aceptación: una cabeza; la base de partida está vacía; no se importa el proyecto original.

- [ ] **T012 Modelos nuevos.** `WebhookEvent`, `EmailOutbox`, `PaymentEvent`, `EventAuditLog`.
  - Puerta: G-IMPL. Depende de: T011.
  - Archivos: `backend/src/models/*.py`.
  - Aceptación: coinciden con `data-model.md` §3.5–§3.8; no existe modelo `Promotion`.

- [ ] **T013 Modelos ampliados.** `Event`, `Payment`, `Ticket` según `data-model.md` §3.1, §3.3, §3.4.
  - Puerta: G-IMPL. Depende de: T012.
  - Aceptación: estados de §3.3.2, `reservation_status`, `validation_enabled`, `capacity_released`, snapshots, `version`.

- [ ] **T014 Esquema inicial desde cero.** Orden único de `data-model.md` §6. Sin importación de datos.
  - Puerta: G-IMPL. Bloqueada por: B-05. Depende de: T011, T013. (B-04 aprobado el 2026-11-06.)
  - Aceptación: `upgrade`/`downgrade` en base aislada; sin backfill; FKs `RESTRICT`; una cabeza (SC-018); tipo real de `payments.status` verificado y alineado; CHECK `ck_payments_review_reason_valid` y `ck_payments_review_resolution_valid` creados; índice único parcial `ux_events_single_published ON events ((true)) WHERE is_published`; extensiones `unaccent` y `pg_trgm`, función `IMMUTABLE` de normalización, índice de expresión para `q` y dos índices GIN `gin_trgm_ops` sobre `lower(immutable_unaccent(payments.buyer_name))` y `lower(immutable_unaccent(payments.buyer_lastname))` creados y verificados (SC-018); no se toca el proyecto original (SC-011).

- [ ] **T015 Evento inicial.** Insertar el evento inicial en borrador (`data-model.md` §3.1) cuando el propietario confirme nombre, fecha, hora, lugar, precio y capacidad.
  - Puerta: G-IMPL. Bloqueada por datos del evento que el propietario carga en el panel: D-01..D-04, D-08 y D-09 (no son bloqueos de puerta; `decisions.md` §6 les asigna "—"). Depende de: T014.
  - Aceptación: idempotente; no inventa datos; no modifica el proyecto original; el evento no se publica.

- [ ] **T016 Tipos monetarios.** `Decimal`/`NUMERIC(12,2)`; serialización string.
  - Puerta: G-IMPL. Depende de: T013.
  - Archivos: `backend/src/schemas.py`, `backend/src/models/*.py`.
  - Aceptación: no queda `float` en importes.

- [ ] **T017 Envelope de errores y códigos.** `details` opcional; códigos de `contracts.md` §1.3.
  - Puerta: G-IMPL. Depende de: T016.
  - Archivos: `backend/src/api/errors.py`, `backend/src/schemas.py`.
  - Aceptación: todo error del contrato tiene envelope `{error, code, details?}`; los errores de validación de FastAPI se normalizan a `400 BAD_REQUEST` con el mismo envelope; sin PII ni trazas internas en `error`.

- [ ] **T018 Configuración segura y perfiles.** Eliminar defaults utilizables de `config.py` y de `docker-compose.yml`; placeholders en `.env.example`; perfiles `APP_ENV` y validaciones de arranque (FR-124, FR-125); credenciales del scanner y de administración separadas.
  - Puerta: G-IMPL. Depende de: T009.
  - Archivos: `backend/src/config.py`, `.env.example`, `docker-compose.yml`.
  - Aceptación: en `staging`/`production`, la falta o un valor de ejemplo impide arrancar; `APP_ENV=production` exige credenciales productivas y rechaza las de sandbox (FR-125); `RESERVATION_TTL_MINUTES` existe como variable validada (default 15); `SCANNER_SECRET` no se exige mientras el scanner no esté habilitado; sin SQLite ni `create_all` en esos perfiles; no se registran valores. No cierra B-02 por sí sola (requiere T002).

- [ ] **T019 Servicio de catálogo de eventos.** Lectura pública (solo publicados) y administrativa; disponibilidad derivada.
  - Puerta: G-IMPL. Depende de: T014.
  - Aceptación: `get_single_event` deja de ser la única vía; `available = capacity - reserved - sold`.

- [ ] **T020 Servicio de precios.** Cálculo con `Decimal` y snapshot (`data-model.md` §4.1).
  - Puerta: G-IMPL. Depende de: T016.
  - Aceptación: importe = `unit_price * quantity`; sin descuentos ni bonificaciones; pruebas con precio sintético.

- [ ] **T021 Servicio de capacidad: reserva y liberación.** Reserva atómica (§4.2) y liberación condicionada a `reservation_status = 'held'`.
  - Puerta: G-IMPL. Depende de: T014, T019. (B-04 aprobado el 2026-11-06: disponibilidad = `capacity - reserved - sold`.)
  - Aceptación: invariantes 1–6 de `data-model.md` §5 en pruebas unitarias. La conversión a venta pertenece a T039.

- [ ] **T022 Vencimiento de reservas.** Comando idempotente (§4.4) y función reutilizable por T033 y T039.
  - Puerta: G-IMPL. Depende de: T021.
  - Aceptación: una reserva vencida se libera una sola vez; nunca emite.

- [ ] **T023 Autenticación administrativa.** Implementa el mecanismo decidido en D-11.
  - Puerta: G-IMPL. Bloqueada por: B-06. Depende de: T018. Implementa D-11 opción 1 (credencial única, hash, cookie firmada, auditoría).
  - Aceptación: sin credencial 401; inválida 401; credencial del scanner rechazada; comparación en tiempo constante; no se registra la credencial; login y logout quedan auditados como `admin.login`/`admin.logout` sin `event_id` y con `reason` `authentication`.

- [ ] **T025 Servicio de auditoría.** Inserción inmutable en `event_audit_log` y `payment_events` con actor y motivo.
  - Puerta: G-IMPL. Depende de: T012, T023.
  - Aceptación: no hay operación de actualización ni borrado.

- [ ] **T024 API administrativa de eventos.** `contracts.md` §7.1–§7.5 y §7.7–§7.8: GET, PATCH con `If-Match`, publish/unpublish, sales, validation, audit, capacity.
  - Puerta: G-IMPL. Depende de: T019, T021, T023, T025.
  - Aceptación: `422 MISSING_EVENT_DATA`; `409 VERSION_CONFLICT`; `409 CAPACITY_BELOW_COMMITTED` al reducir capacidad por debajo de `reserved + sold` (también por violación concurrente de la restricción); se admiten varios eventos publicados (D-24); publicar no abre la venta; `cancel` no cancela tickets; cada cambio audita y devuelve `version` incrementada.

- [ ] **T026 API pública de detalle de evento.** `GET /v1/events/{slug}` y soporte de `/` en modo evento único. El listado es T080.
  - Puerta: G-IMPL. Depende de: T019.
  - Aceptación: borrador → `404` (FR-122); sin campos internos.

- [ ] **T027 Pruebas de fundaciones.** Precios, capacidad, catálogo, administración.
  - Puerta: G-IMPL. Depende de: T020, T021, T024, T026, T010.
  - Aceptación: SC-001, SC-002, SC-005, SC-015, SC-023; FR-001..FR-027 aplicables.

---

## Fase 2 — Compra, pago y emisión (US1, US2, US5)

- [ ] **T033 [US1] Inicio de compra (backend).** `POST /v1/payments/start` con validación de evento, ventana, cantidad y nombres recortados, snapshot, reserva (T021), idempotencia y `PAYMENT_EXPIRED`.
  - Puerta: G-IMPL. Depende de: T017, T020, T021, T022.
  - Aceptación: rechaza `price`/`total`; `BAD_REQUEST`; `INVALID_QUANTITY`; `INVALID_NAME`; `INVALID_EMAIL`; `EVENT_NOT_ON_SALE`; `PAYMENT_EXPIRED`; `404` de evento inexistente; `IDEMPOTENCY_CONFLICT`; `SOLD_OUT` cuando no queda ninguna entrada y `CAPACITY_EXCEEDED` cuando la cantidad pedida supera la disponibilidad restante (precedencia `SOLD_OUT` > `CAPACITY_EXCEEDED`, `contracts.md` §1.3); máximo leído de la configuración; importes `Decimal`; sin PII en logs.

- [ ] **T034 [US1] Preferencia desde snapshot.** Preferencia con importes y moneda del snapshot, vigencia que no excede `expires_at` y medios de pago configurados (FR-118); guarda `preference_id` y `preference_expires_at`.
  - Puerta: G-IMPL. Bloqueada por: D-18 (solo la configuración productiva de medios de pago). Depende de: T033, T005.
  - Aceptación: un cambio de precio no altera una compra iniciada; un reintento idempotente no crea preferencias inconsistentes.

- [ ] **T030 [US1] Página de evento (frontend).** `/events/[slug]` y `/` consumen la API pública.
  - Puerta: G-IMPL. Depende de: T026.
  - Aceptación: sin datos comerciales hardcodeados; estados de venta cerrada, pausada y agotada; zona horaria del evento (FR-077, FR-078, FR-081, FR-082, FR-085).

- [ ] **T031 [US1] Checkout dinámico (frontend).** Máximo, disponibilidad y desglose recibidos del backend.
  - Puerta: G-IMPL. Depende de: T030, T033.
  - Aceptación: FR-079, FR-080; sin datos personales en consola (FR-083).

- [ ] **T032 [US1] Idempotencia persistida en cliente.** `contracts.md` §1.4.1.
  - Puerta: G-IMPL. Depende de: T031.
  - Aceptación: doble clic, recarga y reintento reutilizan la clave; `IDEMPOTENCY_CONFLICT`/`PAYMENT_EXPIRED` generan intento nuevo.

- [ ] **T035 [US5] Recepción de webhooks.** Firma, registro en `webhook_events`, conteo de intentos, semántica de reproceso y orden de `data-model.md` §4.9. Sin lógica de negocio.
  - Puerta: G-IMPL. Depende de: T012, T018.
  - Aceptación: firma inválida → `400` y **una entrada de seguridad** (`event=webhook_signature_invalid`, sin PII, con IP truncada a /24 y ruta); `processed`/`ignored` → `duplicate`; `received`/`processing`/`error` → reproceso; `500` deja `error`.

- [ ] **T036 [US5] Verificación contra snapshot.** Función pura que compara referencia, importe normalizado y moneda (FR-051).
  - Puerta: G-IMPL. Depende de: T016, T005.
  - Aceptación: pruebas unitarias con importes iguales, distintos, con cuotas (según V-07) y moneda distinta.

- [ ] **T037 [US1] Servicio de emisión de tickets.** Crea `quantity` tickets con secuencia, dada una compra; idempotente por `(payment_id, ticket_sequence)`. No decide cuándo emitir.
  - Puerta: G-IMPL. Depende de: T013.
  - Aceptación: una segunda invocación no duplica; la cantidad de tickets es igual a `payments.quantity`; `tickets.event_id = payments.event_id` verificado con una prueba de integración.

- [ ] **T038 [US1] Outbox de email.** Encolado por compra, remitente con lease (FR-120), backoff, `failed_permanent`, plantilla construida desde el evento con campos opcionales omitidos (FR-126), enlaces por `access_token`.
  - Puerta: G-IMPL. Depende de: T012, T013.
  - Aceptación: un registro por `(payment_id, template)`; lease vencido reelegible; sin `qr_token` en el email.

- [ ] **T039 [US5] Procesador de estados del proveedor.** Algoritmo único de `data-model.md` §4.3 con la tabla §3.3.2: lock, transiciones condicionales, conversión de reserva a venta, `late_approved`, estados post-aprobación sin efectos automáticos, encolado del outbox.
  - Puerta: G-IMPL. Depende de: T021, T022, T036, T037, T038.
  - Aceptación: invariantes 5–14 de `data-model.md` §5; sin llamadas HTTP con lock tomado.

- [ ] **T040 [US5] Integración webhook → procesador.** Conecta T035 con T039 y marca `processed` en la misma transacción.
  - Puerta: G-IMPL. Depende de: T035, T039.
  - Aceptación: un webhook aprobado emite y encola en una transacción; un error deja la notificación reprocesable.

- [x] **T041 [US5] Reconciliación administrativa.** `contracts.md` §3.3; cualquier estado; reutiliza T039.
  - Puerta: G-IMPL. Depende de: T023, T025, T039.
  - Aceptación: un pago con webhook perdido se aprueba solo si el proveedor y el snapshot coinciden; un `expired` aprobado pasa a `late_approved` sin tickets ni capacidad (B-08: la reconciliación nunca aprueba normalmente una compra vencida); dos ejecuciones no duplican.

- [x] **T042 [US1] Reenvío controlado de email.** `contracts.md` §3.4.
  - Puerta: G-IMPL. Depende de: T023, T025, T038.
  - Aceptación: tabla de estados de §3.4; no crea filas nuevas ni tickets.

- [x] **T045 [US1] Vista de ticket y QR.** `contracts.md` §5.1–§5.2: QR por el mismo `access_token`, email enmascarado, sin `id` ni `qr_token`, headers.
  - Puerta: G-IMPL. Depende de: T037.
  - Archivos: `backend/src/api/tickets.py`, `backend/src/services/qr.py`, `frontend/src/components/TicketView.tsx`, `frontend/src/pages/ticket/[token].tsx`.
  - Aceptación: FR-062..FR-068.

- [ ] **T046 [US1] Estado del pago y pantalla de retorno.** `contracts.md` §3.2 con estados públicos; frontend sin asumir aprobación.
  - Puerta: G-IMPL. Depende de: T032, T039.
  - Aceptación: `pending`, `processing`, `approved`, `rejected` (solo pago legado), `expired`, `error`, `under_review` y `refunded` con los mensajes y el orden de precedencia `under_review` → `error` → resto de `contracts.md` §3.2; `error` se muestra con un `webhook_events` fallido del pago y reintento; el caso `rejected` se prueba con un pago legado sembrado como fixture de prueba (nunca alcanzable por el flujo nuevo); la pantalla nunca asume aprobación ni promete entradas.

- [x] **T048 [US5] Resolución de revisiones.** `contracts.md` §3.5–§3.6.
  - Puerta: G-IMPL. Depende de: T023, T025, T039; `mark_refund_requested` sobre pagos con tickets depende además de T110 (`occurrence_status`). Alcance: listado de revisiones (`GET /v1/admin/payments?review_required=true`), `annotate`, `close_review`, `mark_refund_requested` (habilitada por D-06) e `issue_tickets` **no habilitada** (B-08).
  - Aceptación: `issue_tickets` responde siempre `409 PAYMENT_STATE_CONFLICT` sin emitir ni modificar capacidad (B-08); ninguna acción responde `409 REVIEW_POLICY_PENDING`; `mark_refund_requested` exige `late_approved`, o post-aprobación con `occurrence_status IN ('suspended','postponed')` y sin tickets `used` (si no, `409 PAYMENT_STATE_CONFLICT`), inserta `REFUND_REQUESTED` sin cancelar tickets ni liberar capacidad (D-06) y repetirlo sin `REFUND_DETECTED` posterior responde `200` con `changed: false`; `close_review` responde `409 DUPLICATE_CHARGE_UNRESOLVED` hasta que exista `DUPLICATE_CHARGE_RESOLVED` posterior al `DUPLICATE_CHARGE`; repetir una acción ya aplicada responde `200` con `changed: false` (la rama idempotente se evalúa antes de la precondición); una revisión cerrada sin emisión responde `409 PAYMENT_STATE_CONFLICT`; `annotate` agrega una nota por llamada.

- [x] **T049 [US5] Barrido de reconciliación.** Comando idempotente (FR-119) que reutiliza la lógica de T041.
  - Puerta: G-IMPL. Depende de: T035, T041.
  - Aceptación: recupera notificaciones `error` y pagos `pending`/`in_process`/`expired` dentro de la ventana; un `expired` aprobado queda `late_approved` (B-08); ejecutado dos veces, mismo resultado.

- [x] **T043 [US5] Límite por persona.** D-17 resuelta (2026-11-26): no hay límite acumulado por comprador ni por correo ni verificación de identidad. Solo se documenta que existe el límite de 5 por compra.
  - Puerta: G-IMPL. Depende de: T033.
  - Aceptación: la documentación de la compra declara que solo existe límite por compra (`max_tickets_per_purchase = 5`); no se agrega ningún mecanismo por persona.

- [x] **T044 [US5] Token de acceso.** Implementar D-16 (resuelta 2026-11-26): sin vencimiento por tiempo mientras el evento esté vigente; sobrevive a una postergación hasta la nueva fecha; deja de permitir el acceso pasada la fecha definitiva y cuando la entrada fue cancelada por devolución confirmada.
  - Puerta: G-IMPL. Bloqueada por: P-04 (instante exacto de corte), solo para el corte por fecha. Depende de: T045.
  - Aceptación: comportamiento coincide con D-16; el corte por fecha se implementa cuando P-04 esté decidido; la UI no promete controles inexistentes.

- [x] **T047 [US1] Pruebas de integración de compra.** Flujo compra → webhook → tickets → outbox, sin concurrencia.
  - Puerta: G-IMPL. Depende de: T010, T034, T040, T045, T046.
  - Aceptación: US1 escenarios 1–6; SC-003, SC-004, SC-014; SC-012 parcial (sin sandbox).

---

## Fase 3 — Confiabilidad y seguridad transaccional (US5)

- [x] **T050 [US5] Concurrencia de capacidad.** 50 solicitudes por 10 unidades contra PostgreSQL.
  - Puerta: G-IMPL. Depende de: T010, T033.
  - Aceptación: SC-008.

- [x] **T051 [US5] Concurrencia e idempotencia de webhooks.** 10 entregas concurrentes; fallo simulado y reentrega.
  - Puerta: G-IMPL. Depende de: T010, T040.
  - Aceptación: SC-006, SC-020.

- [x] **T052 [US5] Pago tardío y carreras de vencimiento.** Limpieza, webhook y reconciliación concurrentes sobre la misma compra.
  - Puerta: G-IMPL. Depende de: T010, T022, T041.
  - Aceptación: SC-019; ninguna liberación doble; nunca emite tras liberar.

- [x] **T053 [US5] Matriz de estados del proveedor.** Una prueba por estado de `data-model.md` §3.3.1–§3.3.2, incluidos parcial, mediación, contracargo, desconocido, regresión y cobro duplicado.
  - Puerta: G-IMPL. Depende de: T010, T039.
  - Aceptación: SC-007, SC-021; incluye `late_approved` con devolución parcial, mediación y contracargo, la secuencia `late_approved` → segundo cobro `DUPLICATE_CHARGE` → `issue_tickets` con `409 PAYMENT_STATE_CONFLICT`, y la fila de par no listado (`UNMAPPED_TRANSITION`).

- [x] **T054 [US5] Rate limiting.** `contracts.md` §1.6.
  - Puerta: G-IMPL. Depende de: T018.
  - Aceptación: `429` con `Retry-After` en compra, ticket y administración; un `429` de administración deja entrada de seguridad `admin_auth_failed` solo cuando corresponde a credencial inválida (el scanner es post-MVP por D-20 y su límite se valida en T063).

- [ ] **T055 [US5] Privacidad, headers y logs.** *(Backend hecho el 2026-12-11: logs JSON sin datos personales, `X-Request-ID`, errores de base sin parámetros; falta revisar la consola del frontend.)* Eliminar PII de logs y consola (backend y frontend), headers de `contracts.md` §1.7, enmascarado de `access_token` en logs de acceso, handler de excepciones sin PII.
  - Puerta: G-IMPL. Depende de: T033, T045.
  - Archivos: `backend/src/api/payments.py`, `backend/src/api/errors.py`, `backend/src/services/email.py`, `frontend/src/pages/checkout.tsx`, `frontend/src/services/api.ts`.
  - Aceptación: FR-083, FR-105, NFR-012.

- [x] **T056 [US5] Endurecimiento de administración.** Rate limit, registro de intentos fallidos sin PII.
  - Puerta: G-IMPL. Depende de: T023, T054.
  - Aceptación: `429` con `Retry-After` en login; intentos fallidos registrados sin credencial, hash ni IP completa; bloqueo temporal coherente con T054.

- [x] **T057 [US5] Observabilidad y alertas.** Logs estructurados; alertas de NFR-006.
  - Puerta: G-IMPL. Depende de: T039, T049.
  - Aceptación: un `late_approved`, un importe inconsistente y una diferencia de conciliación generan alerta correlacionable sin secretos.

- [x] **T058 [US5] Efectos de la devolución confirmada y registro de contracargos.** Implementar D-06 y B-08 (resueltas 2026-11-26): una devolución **confirmada** por Mercado Pago cancela las entradas `active` de la compra, invalida su QR y libera su capacidad una sola vez; una devolución no confirmada, una mediación o un contracargo solo registran y alertan.
  - Puerta: G-IMPL. Bloqueada por: P-01 (devolución parcial) y P-06 (compra con entradas ya usadas), solo para esos casos. Depende de: T053, T064, T110.
  - Aceptación: `data-model.md` §4.5; una confirmación repetida no libera dos veces; un `late_approved` devuelto no toca capacidad; nunca hay devolución masiva ni automática; invariante 14 se mantiene.

- [x] **T059 [US5] Pruebas del outbox.** Fallo de SMTP, error permanente, lease vencido, reenvío.
  - Puerta: G-IMPL. Depende de: T010, T038, T042.
  - Aceptación: SC-016, SC-022.

---

## Fase 4 — Scanner (post-MVP) y corrección de entradas (MVP)

> **D-20 (2026-11-06): el scanner queda postergado y no bloquea el MVP.** **Modificada el 2026-12-11**: el backend (T060, T061, T063) está implementado; la pantalla (T062) queda para la etapa de frontend. T064 (corrección administrativa de tickets) sigue siendo necesaria para el MVP porque el panel debe poder corregir entradas.

- [x] **T060 [US3] Endpoint nuevo de scanner.** `contracts.md` §6.1 con `validation_enabled`.
  - Puerta: G-IMPL. Depende de: T024, T037.
  - Aceptación: `WRONG_EVENT` no consume; `VALIDATION_NOT_ENABLED`; `ticket_ref` opaco; sin PII.

- [x] **T061 [US3] Rechazo sin contexto de evento.** `contracts.md` §6.2.
  - Puerta: G-IMPL. Depende de: T060.
  - Aceptación: sin `event_slug` → `409 EVENT_CONTEXT_REQUIRED`; no valida a ciegas.

- [ ] **T062 [US3] UI de scanner por evento.**
  - Puerta: G-IMPL. Depende de: T060.
  - Archivos: `frontend/src/pages/admin/events/[slug]/scanner.tsx`, `frontend/src/pages/admin/scanner.tsx`.
  - Aceptación: mobile-first; sin datos personales; sin almacenamiento inseguro de la credencial.

- [x] **T063 [US3] Pruebas de escaneo.**
  - Puerta: G-IMPL. Depende de: T010, T060, T061.
  - Aceptación: SC-009, SC-010, SC-024; un escaneo con evento incorrecto registra una entrada de seguridad `event=scan_event_mismatch` sin PII, según FR-061.

- [x] **T064 [US5] Corrección administrativa de entradas.** `contracts.md` §3.7: cancelación con decisión explícita de liberar capacidad por entrada.
  - Puerta: G-IMPL. Depende de: T023, T025, T037.
  - Aceptación: una transacción; invariante 14; auditoría; sin valor por defecto para `release_capacity`; el `UPDATE` de `tickets` es condicional (`WHERE id = :ticket_id AND payment_id = :payment_id AND status <> 'cancelled'`), el evento se deriva del ticket y la capacidad se decrementa solo por `rowcount`, con prueba de cancelaciones concurrentes; un ticket de otro pago responde `404` sin efecto.

---

## Fase 5 — Retirada: promociones (fuera del MVP)

> Las tareas de promociones (2x1 y bonificadas) **no se ejecutan**. D-05 y D-12 quedaron fuera del MVP y los requisitos FR-028..FR-036 fueron retirados. No hay tabla, endpoints ni configuración de promociones.
## Fase 6 — Evolución multi-evento (US6)

> No comienza hasta que las pruebas de US1, US2 y US5 pasen (dependencias de T080). US3 (scanner) es post-MVP por D-20 y no bloquea esta fase.

- [ ] **T080 [US6] Listado público.** `GET /v1/events`; en el MVP devuelve solo el evento activo publicado.
  - Puerta: G-IMPL. Depende de: T026, T047, T050, T051, T052, T053.
  - Aceptación: solo publicados; sin mezcla de eventos; admite varios eventos publicados (D-24; `ux_events_single_published` eliminado en la migración `0002`).

- [ ] **T081 [US6] Página de listado.**
  - Puerta: G-IMPL. Depende de: T030, T080.
  - Archivos: `frontend/src/pages/index.tsx`.
  - Aceptación: en el MVP muestra solo el evento activo publicado; estados de carga, error y vacío; sin datos de otro evento.

- [x] **T082 [US6] Evento obligatorio en compra.**
  - Puerta: G-IMPL. Depende de: T033, T080.
  - Aceptación: `EVENT_REQUIRED` cuando corresponde.

- [ ] **T083 [US6] Verificación del proyecto original.**
  - Puerta: G-IMPL. Depende de: T081.
  - Aceptación: el proyecto original no fue modificado ni importado; sus enlaces siguen funcionando en su propio despliegue.

- [x] **T084 [US6] Aislamiento multi-evento.**
  - Puerta: G-IMPL. Depende de: T082.
  - Aceptación: FR-086..FR-093, con la cláusula de scanner de FR-090 fuera del MVP (D-20); SC-013.

- [ ] **T085 [US6] Aislamiento del proyecto original.** El proyecto original y su base siguen intactos y separados; nada se reasigna.
  - Puerta: G-IMPL. Depende de: T015, T045.
  - Aceptación: SC-011; ninguna referencia a datos del proyecto original.

- [x] **T086 [US6] Sin endpoints legacy.** Verificar que la plataforma nueva no implementa rutas legacy (FR-121, FR-123).
  - Puerta: G-IMPL. Depende de: T083.
  - Aceptación: no existe `410 LEGACY_ENDPOINT_REMOVED`; una ruta desconocida responde `404`.

---

## Fase 7 — Validación final

- [ ] **T090 [P] Suite backend completa (fases 1–3, 6 y 8, más corrección de entradas).** `pytest backend/tests -q` con PostgreSQL. La UI del panel se valida en T109.
  - Puerta: G-IMPL. Depende de: T027, T047, **T048 (alcance MVP: listado, `annotate`, `close_review`)**, T050, T051, T052, T053, T057, T059, T064, T080, T081, T082, T083, T084, T085, T086, T100, T101, T102, T103. (T060–T063 son post-MVP por D-20; `issue_tickets` no está habilitada por B-08 y la suite verifica su `409 PAYMENT_STATE_CONFLICT`.)
  - Aceptación: todo verde; sin warnings críticos.

- [ ] **T091 [P] Ensayo del esquema inicial.** `quickstart.md` §3 sobre base descartable.
  - Puerta: G-IMPL. Bloqueada por: B-05. Depende de: T014, T090.
  - Aceptación: base vacía creada desde cero; una cabeza; downgrade documentado; sin importación.

- [ ] **T092 [P] Revisión de seguridad.** Secretos, PII, headers, auth, rate limits, perfiles.
  - Puerta: G-IMPL. Depende de: T018, T055, T056. (El scanner T060 es post-MVP por D-20.)
  - Aceptación: SC-017 en el árbol de trabajo; sin hallazgos críticos abiertos. B-02 se verifica en T095.

- [ ] **T093 [P] E2E con sandbox (MVP).** Configurar, comprar, pagar, emitir, email, recuperar ticket y pago tardío.
  - Puerta: G-IMPL. Depende de: T005, T090.
  - Aceptación: SC-012 (el paso de escaneo no forma parte del MVP, D-20); evidencia sin secretos ni PII.

- [ ] **T094 [P] Documentación operativa.** Completar `operations.md` con los procedimientos verificados; `docs/` solo si el propietario lo autoriza.
  - Puerta: G-IMPL. Depende de: T024, T049, T091.
  - Aceptación: un operador puede publicar, abrir venta y resolver revisiones sin tocar código. La validación en puerta es post-MVP (D-20).

- [ ] **T095 [HUMANO] Go/no-go.** Revisión independiente final y decisión del propietario.
  - Puerta: G-VENTA. Depende de: T001, T002, T003, T009, **T048 (alcance MVP: listado, `annotate`, `close_review`)**, T057, T090, T091, T092, T093, T094, T080, T081, T082, T083, T084, T085, T086, T100, T101, T102, T103, T104, T105, T106, **T107 (alcance MVP: listado, `annotate`, `close_review`, reenvío)**, T109. (T108 no bloquea la apertura de venta. `issue_tickets` no está habilitada por B-08.)
  - Aceptación: condiciones de G-VENTA (`decisions.md` §5) verificadas con evidencia; criterios de salida de `plan.md` y `quickstart.md` §6; decisión registrada.

---

## Fase 8 — Panel administrativo: compradores y datos opcionales (MVP, D-21..D-23)

- [x] **T100 [US4] Listado de compradores.** `contracts.md` §7.9; FR-127, FR-128.
  - Puerta: G-IMPL. Depende de: T023, T024, T025.
  - Aceptación: paginado; email enmascarado por defecto; sin tokens ni secretos; con `reveal_email=true` y motivo no vacío, email completo en el mismo listado y una entrada `buyer_email_revealed` por respuesta; `q` busca por nombre (parcial, sin distinguir mayúsculas ni acentos) o por email exacto, y la búsqueda por email exige `reveal_email=true` y motivo (`400 MISSING_REASON`); solo lectura.

- [ ] **T101 [US4] UI de compradores en el panel.**
  - Puerta: G-IMPL. Depende de: T100.
  - Archivos: `frontend/src/pages/admin/events/[slug]/buyers.tsx`.
  - Aceptación: estados de carga, error y vacío; responsive; sin PII en consola.

- [ ] **T102 [US1] Acompañantes opcionales.** FR-129.
  - Puerta: G-IMPL. Depende de: T033, T037.
  - Aceptación: `companion_names` opcional con longitud exacta a `quantity`; snapshot asignado por `ticket_sequence`; visible en la vista de la entrada; no se usa para identidad.

- [x] **T103 [US4] Métrica de entradas usadas sin check-in manual.** FR-130.
  - Puerta: G-IMPL. Depende de: T024, T106.
  - Aceptación: el panel muestra `used` como valor derivado; no existe acción de marcado manual (D-23). En el MVP `used = 0` porque el escaneo es post-MVP (D-20); una prueba fija ese `0` y la métrica queda preparada para cuando exista.

- [ ] **T104 [US4] Login y shell del panel (UI).** `contracts.md` §1.5 y §7.10; D-11. Rutas protegidas, formulario de credencial única, cierre de sesión y manejo de expiración.
  - Puerta: G-IMPL. Depende de: T023, T024.
  - Archivos: `frontend/src/services/api.ts`, `frontend/src/pages/admin/login.tsx`, `frontend/src/components/admin/AdminShell.tsx`.
  - Aceptación: sin sesión redirige al login; cookie `HttpOnly`/`Secure`/`SameSite=Strict`; nunca expone la credencial ni el hash; errores `401 INVALID_CREDENTIALS` sin filtrar detalles.

- [ ] **T105 [US4] Configurar evento, publicar y operar la venta (UI).** `contracts.md` §7.2–§7.4.
  - Puerta: G-IMPL. Depende de: T023, T024, T104.
  - Archivos: `frontend/src/pages/admin/events/[slug]/settings.tsx`, `frontend/src/pages/admin/events/[slug]/sales.tsx`.
  - Aceptación: edición con `If-Match` y `reason` obligatorio; `409 VERSION_CONFLICT` visible; `publish`/`unpublish` y transiciones de venta con los errores del contrato; `currency` no editable.

- [ ] **T106 [US4] Capacidad y métricas de disponibilidad (UI).** `contracts.md` §7.5, §7.7 y §7.8; B-04.
  - Puerta: G-IMPL. Depende de: T023, T024, T104.
  - Archivos: `frontend/src/pages/admin/events/[slug]/capacity.tsx`, `frontend/src/pages/admin/events/[slug]/dashboard.tsx`.
  - Aceptación: muestra vendidas, disponibles (`capacity - reserved - sold`), reservas y `used_quantity` (0 en el MVP, D-23); el ajuste de capacidad exige motivo y `If-Match`, y una capacidad menor que `reserved + sold` responde `409 CAPACITY_BELOW_COMMITTED` (también ante la violación concurrente de la restricción); un rechazo no altera la UI ni deja estado optimista.

- [ ] **T107 [US4] Revisiones y reenvío de email (UI).** `contracts.md` §3.4–§3.6.
  - Puerta: G-IMPL. Depende de: T048, T104.
  - Archivos: `frontend/src/pages/admin/payments/reviews.tsx`, `frontend/src/pages/admin/payments/[id]/resend.tsx`.
  - Aceptación: lista de revisiones con `review_reason`, `review_flags` y `review_opened_at`; `annotate`, `close_review` y `mark_refund_requested` con motivo; la UI no ofrece `issue_tickets` (B-08); reenvío con motivo, `EMAIL_IN_PROGRESS` y `409 EMAIL_ALREADY_SENT` visibles, nunca muestra el destinatario. Pruebas propias en Vitest, ejecutadas en T109. **Alcance MVP no condicionado**: listado, `annotate`, `close_review` y reenvío de email; integra la apertura de venta.

- [ ] **T108 [US4] Auditoría y conciliación (UI).** `contracts.md` §7.7 y `data-model.md` §7.
  - Puerta: G-IMPL. Depende de: T024, T049, T057, T109. (T058 no es requisito de esta pantalla.)
  - Archivos: `frontend/src/pages/admin/audit.tsx`, `frontend/src/pages/admin/reconciliation.tsx`.
  - Aceptación: auditoría filtrable por evento y fecha con actor y motivo; conciliación manual con resultado y `consistent` (respuesta de `contracts.md` §7.8); sin edición ni borrado; pruebas propias en Vitest, ejecutadas con el runner instalado por T109 (T108 no forma parte de la suite de T109). No bloquea la apertura de venta.

- [ ] **T109 [P] Runner de pruebas del frontend y suite del panel.** Instalar y configurar Vitest (o el runner aprobado) con script `test` en `frontend/package.json`, y cubrir los flujos de T104–T107.
  - Puerta: G-IMPL. Depende de: T030, T031, T032, T046, T101, T104, T105, T106, T107. (T108 queda fuera de esta suite y se prueba en su propia tarea: así G-VENTA no queda encadenada a la automatización.)
  - Aceptación: `npm test` existe y corre en CI local; login, configuración, venta y capacidad cubiertos; T107 cubierto (listado, `annotate`, `close_review`, `mark_refund_requested`, reenvío; sin `issue_tickets` por B-08); sin PII en consola; sin llamadas reales al proveedor.

- [x] **T110 [US5] Estado de realización del evento (backend).** FR-131; `data-model.md` §3.1 (`occurrence_status`); `contracts.md` §7.11; D-06.
  - Puerta: G-IMPL. Bloqueada por: P-05 (postergar sin fecha nueva), solo para ese caso. Depende de: T014, T023, T025.
  - Aceptación: columna `occurrence_status` con `ck_events_occurrence_status_valid` y default `scheduled` en una migración nueva; endpoint §7.11 con `If-Match`, `reason` y auditoría `event.occurrence`; repetir el mismo valor responde `changed: false`; no cancela tickets, no inicia devoluciones ni libera capacidad.

- [ ] **T111 [US4] Estado de realización del evento (UI).** Marca manual de suspendido/postergado en el panel.
  - Puerta: G-IMPL. Depende de: T104, T110.
  - Aceptación: exige motivo; muestra `409 VERSION_CONFLICT`; no promete devoluciones automáticas. Pruebas en Vitest con el runner de T109.

## Matriz de trazabilidad

| Requisitos | Tareas |
|---|---|
| FR-001..FR-012 | T013, T016, T017, T019, T023, T024, T025, T026, T030, T104 |
| FR-013..FR-023 | T014, T019, T021, T022, T024, T033, T039, T050, T064 |
| FR-024..FR-027 | T020, T033, T034 |
| FR-037..FR-048 | T030, T031, T032, T033, T034, T046, T047 |
| FR-049..FR-058 | T035, T036, T037, T039, T040, T051, T053 |
| FR-059..FR-061 | T018, T054, T055, T056, T057, T063 |
| FR-062..FR-072 | T037, T045, T060, T061, T062, T063 |
| FR-073..FR-076 | T038, T042, T059, T064 |
| FR-077..FR-085 | T030, T031, T032, T046, T055 |
| FR-086..FR-093 | T080, T081, T082, T083, T084, T085 |
| FR-094..FR-100 | T004, T011, T014, T091 |
| FR-101..FR-103 | T022, T039, T041, T048, T052 |
| FR-104..FR-112 | T004, T010, T014, T023, T024, T025, T033, T044, T042, T043, T055, T058, T064, T104, T105 |
| FR-113..FR-117 | T035, T036, T039, T040, T048, T051, T052, T053 |
| FR-118..FR-120 | T034, T038, T049, T059 |
| US4 — panel administrativo (T104–T109) | T104, T105, T106, T107, T108, T109 |
| FR-121..FR-126 | T018, T024, T026, T038, T060, T061, T086 |
| FR-127..FR-130 | T100, T101, T102, T103 |
| FR-131 | T110, T111 |

> Las filas que incluyen T060–T063 corresponden a requisitos del scanner, **post-MVP** por D-20: no bloquean G-IMPL, T090 ni T095. La mención a T062/T063 en FR-062..FR-072 solo cubre las partes de escaneo; la emisión y la vista del ticket (FR-062..FR-068) son MVP con T037/T045.

> Los identificadores T028–T029, T065–T079 (promociones retiradas) y T087–T089, T096–T099 no se usan: se reservaron y nunca se definieron. No hay tareas perdidas.

| SC | Tareas | SC | Tareas |
|---|---|---|---|
| SC-001 | T027 | SC-013 | T084 |
| SC-002 | T027 | SC-014 | T047 |
| SC-003 | T047 | SC-015 | T027 |
| SC-004 | T047 | SC-016 | T059 |
| SC-005 | T027 | SC-017 | T018, T092, T095 |
| SC-006 | T051 | SC-018 | T014, T091 |
| SC-007 | T053 | SC-019 | T052 |
| SC-008 | T050 | SC-020 | T051 |
| SC-009 | T063 | SC-021 | T053 |
| SC-010 | T063 | SC-022 | T059 |
| SC-011 | T085, T091 | SC-023 | T027 |
| SC-012 | T047, T093 | SC-024 | T063 |

## Orden mínimo

```text
T009 (revisión) -> G-PREP: T004, T005, T010
T009 -> T001 (enmienda) -> G-IMPL
Fase 1 -> Fase 2 -> Fase 3 -> Fase 6 -> Fase 8 -> T090 -> T091..T094 -> T095
Fase 4: T064 (corrección de entradas) en el MVP; el scanner (T060..T063) queda post-MVP por D-20 y no bloquea nada del MVP
Fase 6 solo después de T047 y T050..T053
```

## Reglas de ejecución

- No comenzar una tarea si su puerta, sus bloqueantes propios o sus dependencias no están cumplidos.
- No marcar una tarea como completa sin su criterio de aceptación verificado con evidencia.
- No ejecutar migraciones contra producción durante el desarrollo.
- No inventar datos comerciales ni políticas.
- No commitear secretos ni `.env`.
