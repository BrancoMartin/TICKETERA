# INFORME DE AUDITORÍA INDEPENDIENTE DE SDD — MUSIC GOD FESTIVAL

**Repositorio:** Festival Wachin MultiEvento  
**Fecha de auditoría:** 2026-10-25  
**Rol del auditor:** Arquitecto de software senior / auditor técnico independiente (SDD, ticketing, pagos, seguridad web)  
**Alcance:** Auditoría documental y técnica de las SDD `specs/001-compra-entrada/` (histórica) y `specs/002-multi-evento/` (propuesta), contrastadas con el código real del backend, frontend, migraciones de Alembic y pruebas.  
**Estado del informe:** Entregable final. No se modificó código, SDD, migraciones, `.env`, ni se ejecutaron operaciones destructivas.

---

## A. Resumen ejecutivo

Las SDD `002-multi-evento` son extensas, bien estructuradas y cubren la mayoría de los requisitos funcionales y no funcionales del flujo de compra para Music God Festival. Sin embargo, **NO están listas para pasar a implementación**.

El veredicto es **RECHAZADO** (ver sección I). Existen defectos críticos documentados en la SDD, defectos críticos comprobados en la implementación actual que la SDD debe corregir, y bloqueantes humanos (enmienda constitucional, rotación de secretos, decisiones comerciales D-01 a D-15) que ningún agente implementador puede resolver por su cuenta.

### Hallazgos más críticos (P0)

| ID | Hallazgo breve | Bloquea |
|----|----------------|---------|
| H-001 | Constitución v1.0.0 referenciada pero **no existe** en el repositorio (`.specify/memory/constitution.md` ausente). El bloqueante B-01 no puede resolverse. | Sí |
| H-002 | Secretos reales de Mercado Pago y scanner embebidos en `backend/src/config.py` y `.env.example` (versión controlada). | Sí |
| H-003 | Sobreventa estructural: la capacidad se **libera** al aprobar el pago en lugar de convertirse en vendida (`webhooks.py:116`). | Sí |
| H-004 | Webhook no atómico ni idempotente bajo concurrencia (no hay lock ni `UPDATE ... WHERE status='pending'`). | Sí |
| H-005 | Webhook no verifica importe ni moneda contra la compra. | Sí |
| H-006 | Preferencia de Mercado Pago construida con precio vigente, sin snapshot. | Sí |
| H-007 | Desajuste de tipo `payments.status`: modelo usa Enum con `create_type=False` sobre columna `VARCHAR(20)`; riesgo de fallo en PostgreSQL. | Sí |

### Conclusión del resumen

La especificación `002` diagnostica correctamente los problemas del código actual y propone una arquitectura sólida (snapshot, `reserved`+`sold`, idempotencia, contexto de evento en scanner, outbox de email). Pero el tercer agente **no puede implementar de forma segura** las SDD tal como están porque:

1. La Constitución que rige el proyecto no se encuentra en el repositorio, por lo que la enmienda requerida (B-01) es imposible de ejecutar.
2. Los secretos comprometidos deben rotarse antes de cualquier despliegue (B-02).
3. Las decisiones comerciales D-01 a D-15 (fecha, capacidad, precio, 2x1, modelo de evento, cuenta MP, email) siguen pendientes y bloquean la publicación y venta.
4. El código actual contiene defectos críticos (sobreventa, webhook no atómico, sin verificación de importe, secretos expuestos) que la SDD debe exigir corregir antes de vender.

Recomendación: corregir los hallazgos P0 y P1 listados en la sección G, resolver los bloqueantes B-01 a B-07, y volver a someter las SDD a revisión antes de autorizar al tercer agente.

---

## B. Hallazgos priorizados

Cada hallazgo lleva un identificador único, prioridad, categoría, documento/apartado, evidencia, problema, consecuencia, corrección recomendada, si bloquea y evidencia de resolución.

### P0 — Crítico

#### H-001 — Constitución de referencia inexistente
- **Prioridad:** P0 — Crítico
- **Categoría:** proceso / documentación
- **Documento y apartado:** `specs/002-multi-evento/plan.md` §6 (Constitution Check), `traceability.md` §1 (jerarquía de fuentes, punto 2) y §6 (bloqueante B-01); `specs/002-multi-evento/spec.md` §11 (dependencia 1).
- **Evidencia concreta:** El glob `.specify/**/*` no devuelve archivos; el archivo `.specify/memory/constitution.md` (Constitución v1.0.0, 2026-09-04) referenciado en `traceability.md` y `plan.md` **no existe en el repositorio**. Solo existe `.ai/agent-rules.md`, que es un documento distinto.
- **Problema y escenario:** `plan.md` establece que la implementación viola la Constitución si no se aprueba una enmienda versionada que reconozca Music God Festival y autorice multi-evento. Como la Constitución no está en el repositorio, no se sabe qué contiene exactamente, no se puede versionar una enmienda, y el bloqueante B-01 no puede cerrarse.
- **Consecuencia potencial:** Cualquier implementación de `002` violaría un gobernanza cuyo texto no es verificable; el tercer agente no tiene autoridad documental para proceder.
- **Corrección recomendada:** Localizar o recrear el documento de Constitución en `.specify/memory/constitution.md`, versionarlo, y que el propietario apruebe una enmienda explícita antes de cualquier tarea de código.
- **Bloquea la implementación:** Sí (bloqueante B-01).
- **Evidencia de resolución:** Archivo de Constitución presente, versionado, con enmienda aprobada registrada (fecha, motivo, firmante).

#### H-002 — Secretos reales embebidos en archivos versionados
- **Prioridad:** P0 — Crítico
- **Categoría:** seguridad
- **Documento y apartado:** `backend/src/config.py:18-23`; `.env.example:21-26`; `specs/002-multi-evento/traceability.md` §4.1 (A-01); `research.md` R9.
- **Evidencia concreta:** `config.py` contiene `MERCADO_PAGO_ACCESS_TOKEN`, `MERCADO_PAGO_PUBLIC_KEY`, `MERCADO_PAGO_WEBHOOK_SECRET` y `SCANNER_SECRET` con valores reales. `.env.example` repite los mismos valores reales.
- **Problema y escenario:** Cualquier persona con acceso al repositorio (o a un fork/clon) puede operar la cuenta de Mercado Pago, falsificar webhooks, validar entradas como personal de puerta y acceder a credenciales de SMTP.
- **Consecuencia potencial:** Robo de fondos, entradas falsificadas, exposición de credenciales de pago y email.
- **Corrección recomendada:** Rotar todas las credenciales comprometidas; eliminar valores reales de `.env.example` y de los defaults de código (usar placeholders obligatorios); exigir que la aplicación falle al iniciar en producción si falta una credencial obligatoria; revisar y purgar la historia de Git si corresponde.
- **Bloquea la implementación:** Sí (bloqueante B-02).
- **Evidencia de resolución:** `grep` del árbol de trabajo y de la historia de Git sin secretos reales; aplicación falla al iniciar en producción sin credenciales; `.env.example` solo con placeholders.

#### H-003 — Sobreventa estructural: la capacidad se libera al aprobar el pago
- **Prioridad:** P0 — Crítico
- **Categoría:** modelo de datos / negocio
- **Documento y apartado:** `backend/src/api/webhooks.py:109-116`; `specs/001-compra-entrada/data-model.md:176-176` y `research.md`; `specs/002-multi-evento/traceability.md` §4.1 (A-02) y §5 (C-01, C-02); `specs/002-multi-evento/research.md` R1.
- **Evidencia concreta:** En `webhooks.py`, al aprobar (`mp_status == "approved"`) se ejecuta `_decrement_reservation(db, event.id, payment.quantity)`, que decrementa `reserved_quantity`. La disponibilidad se calcula como `capacity - reserved_quantity` (001), por lo que al aprobar el pago el cupo vuelve a quedar disponible aunque ya existan tickets emitidos.
- **Problema y escenario:** Se pueden vender más entradas que la capacidad real del evento. Dos compras concurrentes que consuman la última capacidad disponible pueden ambas aprobarse porque la reserva se libera al aprobar la primera.
- **Consecuencia potencial:** Sobreventa, entradas emitidas sin cupo, rechazos en la puerta, daño reputacional y posible obligación legal de reembolsar.
- **Corrección recomendada:** Implementar dos contadores `reserved_quantity` (pendientes) y `sold_quantity` (emitidos no cancelados); disponibilidad = `capacity - reserved - sold`; al aprobar, convertir reserva en venta (`reserved -= q`, `sold += q`) sin liberar cupo. Corregir tal como especifica `002` `data-model.md` §4.2-4.3 y `FR-013` a `FR-023`.
- **Bloquea la implementación:** Sí.
- **Evidencia de resolución:** Prueba concurrente en PostgreSQL con capacidad N y M>N solicitudes: `reserved_quantity + sold_quantity <= capacity` siempre; ningún pago aprobado devuelve capacidad.

#### H-004 — Webhook no atómico ni idempotente bajo concurrencia
- **Prioridad:** P0 — Crítico
- **Categoría:** pagos / seguridad
- **Documento y apartado:** `backend/src/api/webhooks.py:88-92` y `:100-123`; `specs/002-multi-evento/traceability.md` §4.1 (A-03); `research.md` R6.
- **Evidencia concreta:** El webhook lee el pago con `select(Payment).where(Payment.id == payment_id)` sin `FOR UPDATE`, decide con `if payment.status == "pending"` y no usa `UPDATE ... WHERE status = 'pending'`. No registra notificaciones en `webhook_events` ni deduplica por `provider_event_id` o `payload_hash`.
- **Problema y escenario:** Dos notificaciones de Mercado Pago concurrentes para el mismo pago pueden leer ambas `status = pending`, ambas pasar a `approved`, y ambas emitir juegos completos de tickets.
- **Consecuencia potencial:** Tickets duplicados, sobreemisión, cobros incorrectos, pérdida de integridad transaccional.
- **Corrección recomendada:** Bloquear fila del pago (`SELECT ... FOR UPDATE`), transición condicional `UPDATE payments SET status='approved' WHERE id=? AND status='pending'` (verificar rowcount), tabla `webhook_events` con unicidad por `provider_event_id` y `payload_hash`, responder 200 sin reprocesar duplicados. Conforme a `002` `FR-049` a `FR-058` y `data-model.md` §4.3.
- **Bloquea la implementación:** Sí.
- **Evidencia de resolución:** 10 webhooks duplicados concurrentes producen exactamente 1 conjunto de tickets y 1 cambio de estado (SC-006).

#### H-005 — Webhook no verifica importe ni moneda contra la compra
- **Prioridad:** P0 — Crítico
- **Categoría:** pagos / seguridad
- **Documento y apartado:** `backend/src/api/webhooks.py:94-123`; `specs/002-multi-evento/traceability.md` §4.1 (A-04); `research.md` R6; `contracts.md` §4.1.
- **Evidencia concreta:** El webhook consulta el pago real en MP pero nunca compara `transaction_amount` ni `currency_id` con el snapshot de la compra. Solo usa el estado.
- **Problema y escenario:** Un pago de menor importe (o en otra moneda) marcado como aprobado por MP emitiría tickets al precio completo del snapshot.
- **Consecuencia potencial:** Emisión de entradas por cobros incompletos o en moneda distinta; pérdida de ingresos; disputas de contracargo.
- **Corrección recomendada:** Verificar `external_reference`, `transaction_amount`, `currency_id` contra el snapshot; si no coinciden, no emitir tickets, marcar `review_required = true`, registrar `payment_event`, responder 200 para evitar reintentos infinitos. Conforme a `FR-051`, `FR-054`, `EC-12`, `SC-014`.
- **Bloquea la implementación:** Sí.
- **Evidencia de resolución:** Webhook con importe distinto al snapshot no emite tickets, deja `review_required = true` y registra auditoría.

#### H-006 — Preferencia de Mercado Pago construida con precio vigente, sin snapshot
- **Prioridad:** P0 — Crítico
- **Categoría:** pagos / negocio
- **Documento y apartado:** `backend/src/api/payments.py:41` y `:59`; `specs/002-multi-evento/traceability.md` §4.2 (A-05); `research.md` R3; `contracts.md` §3.1.
- **Evidencia concreta:** `_build_start_response` llama a `mercadopago.create_preference(..., unit_price=float(event.price), ...)` usando el precio vigente del evento en el momento de la respuesta, no un snapshot guardado. `payment.amount` se calcula como `float(event.price) * quantity` en `:112` pero no hay columnas de snapshot (`unit_price`, `paid_quantity`, `bonus_quantity`, `promotion_snapshot`, `pricing_snapshot`).
- **Problema y escenario:** Si el precio cambia entre el inicio de la compra y la respuesta idempotente, o si cambia mientras el pago está pendiente, el importe cobrado puede diferir del importe acordado; una promoción futura cobraría mal.
- **Consecuencia potencial:** Cobros incorrectos, disputa del comprador, imposibilidad de auditoría y conciliación.
- **Corrección recomendada:** Guardar snapshot inmutable de precio, promoción, unidades pagas/bonificadas, subtotal, descuento y total en `payments` al iniciar la compra; construir la preferencia MP y verificar el webhook a partir del snapshot, nunca del precio vigente del evento. Conforme a `FR-024` a `FR-027`, `FR-034`.
- **Bloquea la implementación:** Sí.
- **Evidencia de resolución:** Un cambio de `event.price` no altera una compra iniciada; el importe de la preferencia MP y el webhook coinciden con el snapshot guardado.

#### H-007 — Desajuste de tipo `payments.status` entre modelo y migración
- **Prioridad:** P0 — Crítico
- **Categoría:** modelo de datos / migraciones
- **Documento y apartado:** `backend/src/models/payment.py:40-50` (Enum con `create_type=False`); `alembic/versions/20260101_0001_initial.py:46` (`VARCHAR(20)`); `specs/002-multi-evento/traceability.md` §4.2 (A-11); `data-model.md` §3.3 (nota sobre `status`); `research.md` R12.
- **Evidencia concreta:** El modelo SQLAlchemy declara `status` como `SQLAlchemyEnum(PaymentStatus, ..., create_type=False)`, mientras la migración crea la columna como `sa.VARCHAR(length=20)`. En PostgreSQL, `create_type=False` sobre una columna varchar puede producir un desajuste de tipo entre lo que SQLAlchemy espera (enum) y lo que existe (varchar).
- **Problema y escenario:** Fallos de tipo en producción al insertar o consultar pagos; comportamiento distinto entre SQLite (pruebas) y PostgreSQL (producción).
- **Consecuencia potencial:** Errores en tiempo de ejecución en producción; imposibilidad de aplicar la migración `0002` de forma segura.
- **Corrección recomendada:** Verificar el tipo real en PostgreSQL y alinear modelo y migración (opción recomendada: `VARCHAR(20)` + CHECK constraint, evitando migraciones de tipo innecesarias). Probar la migración `0002` en base aislada antes de producción.
- **Bloquea la implementación:** Sí (bloqueante B-05).
- **Evidencia de resolución:** `alembic heads` una sola cabeza; `upgrade` y `downgrade` exitosos en base aislada PostgreSQL; tipo de `payments.status` consistente entre modelo y esquema real.

---

### P1 — Alto

#### H-008 — Frontend genera una nueva Idempotency-Key en cada llamada
- **Prioridad:** P1 — Alto
- **Categoría:** negocio / pagos
- **Documento y apartado:** `frontend/src/services/api.ts:55`; `specs/002-multi-evento/traceability.md` §4.2 (A-08); `research.md` R5.
- **Evidencia concreta:** `startPayment` ejecuta `const idempotencyKey = crypto.randomUUID()` en cada invocación, sin persistir la clave. Un reintento de red después de crear el pago genera una nueva clave y, por tanto, un nuevo pago y reserva.
- **Problema y escenario:** El comprador hace doble clic o reintenta por error de red; se crean dos pagos, dos reservas y dos preferencias de MP para la misma intención de compra.
- **Consecuencia potencial:** Duplicado de pagos y reservas, doble cobro potencial, capacidad bloqueada dos veces.
- **Corrección recomendada:** El frontend debe generar una clave por intento de compra y persistirla (por ejemplo, en estado/localStorage) hasta que la compra se complete o el usuario reinicie explícitamente. Conforme a `FR-042`, `contracts.md` §1.4.
- **Bloquea la implementación:** No (puede corregirse en Fase 2), pero es condición para evitar duplicados en producción.
- **Evidencia de resolución:** Doble clic y reintento de red reutilizan la misma clave y el mismo `payment_id`; no se duplica reserva ni pago.

#### H-009 — `qr_token` y email completo expuestos en la vista del ticket
- **Prioridad:** P1 — Alto
- **Categoría:** seguridad / negocio
- **Documento y apartado:** `backend/src/api/tickets.py:57-59` y `:66`; `specs/002-multi-evento/traceability.md` §4.2 (A-09) y §5 (C-04); `research.md` R9.
- **Evidencia concreta:** `get_ticket` construye `qr_code_url` con `ticket.qr_token` expuesto y devuelve `buyer_email` completo en `TicketResponse`.
- **Problema y escenario:** Cualquiera con el enlace del ticket (que se comparte por email) puede obtener el `qr_token` y generar copias del QR; además se expone el email del comprador innecesariamente.
- **Consecuencia potencial:** Suplantación de entrada, reutilización de QR, exposición de datos personales (PII).
- **Corrección recomendada:** No devolver `qr_token` ni email completo; devolver email enmascarado; servir el QR mediante `GET /v1/tickets/{access_token}/qr.png`; el QR contiene solo un token opaco. Conforme a `FR-064`, `FR-067`, `FR-068`, `contracts.md` §5.
- **Bloquea la implementación:** No (corregir en Fase 2), pero es requisito de seguridad antes de producción.
- **Evidencia de resolución:** `GET /v1/tickets/{access_token}` no incluye `qr_token` ni `buyer_email` completo; QR accesible solo por endpoint basado en `access_token`.

#### H-010 — Scanner sin contexto de evento
- **Prioridad:** P1 — Alto
- **Categoría:** seguridad / negocio
- **Documento y apartado:** `backend/src/api/scanner.py:27-83`; `specs/002-multi-evento/traceability.md` §4.2 (A-10); `research.md` R10; `contracts.md` §6.
- **Evidencia concreta:** El endpoint `POST /v1/tickets/{qr_token}/validate` valida cualquier `qr_token` sin filtrar por `event_id`. No existe la ruta con `event_slug`.
- **Problema y escenario:** En un entorno multi-evento (o incluso con el evento histórico Festival Wachín presente), una entrada de otro evento sería aceptada si su token es válido.
- **Consecuencia potencial:** Acceso no autorizado con entrada de otro evento; fallo operativo y de seguridad en la puerta.
- **Corrección recomendada:** Ruta nueva `POST /v1/events/{event_slug}/tickets/{qr_token}/validate` que verifique `ticket.event_id = event.id` antes de consumir; si no coincide, responder `valid: false`, `reason: WRONG_EVENT`, sin cambiar estado. Ruta legacy solo en modo de un solo evento. Conforme a `FR-071`, `SC-010`.
- **Bloquea la implementación:** No (corregir en Fase 4), pero bloqueante para operación con varios eventos.
- **Evidencia de resolución:** Entrada del Evento A escaneada con contexto del Evento B es rechazada y no se consume (SC-010).

#### H-011 — Email síncrono por ticket después del commit, sin reintento
- **Prioridad:** P1 — Alto
- **Categoría:** pagos / negocio
- **Documento y apartado:** `backend/src/api/webhooks.py:125-127`; `backend/src/services/email.py:68-85`; `specs/002-multi-evento/traceability.md` §4.3 (A-15); `research.md` R8.
- **Evidencia concreta:** `send_ticket_email` se llama por ticket después de `db.commit()`, de forma síncrona. Si falla SMTP o el proceso muere, el email se pierde; no hay reintento ni outbox.
- **Problema y escenario:** Pago aprobado y tickets emitidos, pero el comprador nunca recibe el email con la entrada; no hay mecanismo de reenvío.
- **Consecuencia potencial:** Compradores sin entrada a pesar de haber pagado; consultas y reclamos; pérdida de confianza.
- **Corrección recomendada:** Tabla `email_outbox` con una fila por compra/plantilla, creada en la misma transacción de aprobación; remitente liviano con reintentos y backoff; un solo email por compra; la emisión no depende del éxito del email. Conforme a `FR-073` a `FR-075`, `SC-016`.
- **Bloquea la implementación:** No (corregir en Fase 2), pero bloqueante para entrega confiable.
- **Evidencia de resolución:** Fallo de SMTP no revierte la emisión; email queda en `failed` con `next_attempt_at`; reenvío sin duplicar (SC-016).

#### H-012 — PII en logs y consola del navegador
- **Prioridad:** P1 — Alto
- **Categoría:** seguridad / privacidad
- **Documento y apartado:** `backend/src/api/payments.py:70` (`print("DATOS DENTRO DEL BACKEND: ", body)`); `frontend/src/pages/checkout.tsx:43`; `frontend/src/services/api.ts:57-63`; `backend/src/services/email.py:71` y `:83`; `specs/002-multi-evento/traceability.md` §4.2 (A-12).
- **Evidencia concreta:** El backend imprime el cuerpo completo de la solicitud de compra (incluyendo nombre, apellido, email) a stdout; el frontend registra datos del comprador en consola; el email service loguea el email del destinatario en errores.
- **Problema y escenario:** Datos personales de compradores quedan en logs del servidor y DevTools del navegador.
- **Consecuencia potencial:** Exposición de PII; incumplimiento de minimización de datos; posible incumplimiento normativo.
- **Corrección recomendada:** Eliminar logs de PII y tokens; logging estructurado sin datos personales; no registrar cuerpos de solicitud completos. Conforme a `FR-059`, `FR-061`, `NFR-001`, `NFR-009`, `SC-017`.
- **Bloquea la implementación:** No, pero condición de seguridad antes de producción.
- **Evidencia de resolución:** `grep` de logs y consola sin emails, nombres ni tokens; SC-017 cumplido.

#### H-013 — No existe autenticación de administrador ni API admin
- **Prioridad:** P1 — Alto
- **Categoría:** seguridad / negocio
- **Documento y apartado:** `specs/002-multi-evento/traceability.md` §4.2 (A-13) y §6 (B-06); `specs/002-multi-evento/spec.md` FR-008, FR-009; `contracts.md` §7.
- **Evidencia concreta:** No existe endpoint de administración, ni `ADMIN_SECRET`, ni control de versión optimista (`If-Match`), ni auditoría de cambios en el código actual. La SDD los define pero dependen de D-11 (quién administra y con qué credencial).
- **Problema y escenario:** Los datos comerciales (nombre, precio, fecha, capacidad) solo se pueden cambiar modificando código y desplegando. No hay forma operativa de configurar Music God Festival sin despliegue.
- **Consecuencia potencial:** Inabilidad para operar el evento sin toque de código; riesgo al agregar endpoints admin sin autenticación definida.
- **Corrección recomendada:** Implementar autenticación Bearer con `ADMIN_SECRET` separado de `SCANNER_SECRET`, comparación en tiempo constante, `If-Match` para control de versión optimista, y `event_audit_log` inmutable. Conforme a `FR-008`, `FR-009`, `contracts.md` §7.
- **Bloquea la implementación:** Parcial (bloqueante B-06 humano; la tarea T023/T024 depende de D-11).
- **Evidencia de resolución:** `GET /v1/admin/...` sin token devuelve 401; token inválido 401; cada cambio genera fila inmutable en `event_audit_log`.

#### H-014 — Reembolsos y contracargos tras `approved` ignorados
- **Prioridad:** P1 — Alto
- **Categoría:** pagos / negocio
- **Documento y apartado:** `backend/src/api/webhooks.py:100-120` (solo actúa si `status == "pending"`); `specs/002-multi-evento/traceability.md` §4.2 (A-14); `data-model.md` §4.5; `spec.md` FR-021, EC-14.
- **Evidencia concreta:** El webhook solo procesa transiciones desde `pending`. Un reembolso o contracargo posterior a un pago `approved` no se refleja: el pago sigue `approved` y los tickets siguen `active`.
- **Problema y escenario:** Un comprador solicita reembolso o MP notifica contracargo; las entradas siguen válidas y la capacidad no se libera (o se libera incorrectamente).
- **Consecuencia potencial:** Entradas usadas sin pago; capacidad no liberada cuando corresponde; disputa de contracargo sin respuesta del sistema.
- **Corrección recomendada:** Implementar transición `approved -> refunded` según política aprobada (D-06): si ningún ticket usado, cancelar tickets y liberar capacidad una sola vez; si algún ticket usado, no cancelar automáticamente, no liberar, marcar `review_required = true`. Conforme a `FR-021`, `data-model.md` §4.5.
- **Bloquea la implementación:** Parcial (bloqueado por D-06; la política de reembolsos no está definida).
- **Evidencia de resolución:** Reembolso sin uso cancela tickets y libera capacidad una vez; reembolso con uso no cancela ni libera automáticamente y deriva a revisión.

#### H-015 — Pruebas usan SQLite y `create_all`, no migraciones ni PostgreSQL
- **Prioridad:** P1 — Alto
- **Categoría:** pruebas / modelo de datos
- **Documento y apartado:** `backend/tests/conftest.py:3, 22-52`; `specs/002-multi-evento/traceability.md` §4.3 (A-22) y §9 (afirmación "Los tests pasan" no verificada); `research.md` R12; `plan.md` § Estrategia de pruebas (regla: no SQLite para concurrencia).
- **Evidencia concreta:** `conftest.py` establece `DATABASE_URL = sqlite+pysqlite:///./.pytest_festival.db`, usa `Base.metadata.drop_all`/`create_all` y seed manual. No ejecuta migraciones de Alembic. No prueba locks, constraints de PostgreSQL ni semántica de concurrencia.
- **Problema y escenario:** SC-008 (50 intentos concurrentes, capacidad 10, sin sobreventa) no puede demostrarse en SQLite porque SQLite no replica el comportamiento de locking de PostgreSQL bajo concurrencia real.
- **Consecuencia potencial:** La garantía de no-sobreventa no está probada en el motor de producción; riesgos de concurrencia no detectados antes del evento.
- **Corrección recomendada:** Agregar suite de pruebas contra PostgreSQL real en base descartable; mantener SQLite solo para unitarios sin dependencia de locks; ejecutar pruebas de concurrencia, migración y contra-restricciones contra PostgreSQL. Conforme a `plan.md` y `quickstart.md` §5.
- **Bloquea la implementación:** No para iniciar desarrollo, pero bloqueante para validar la garantía crítica de capacidad antes de producción.
- **Evidencia de resolución:** Prueba de concurrencia en PostgreSQL pasa (SC-008); `alembic upgrade/downgrade` probado en base aislada.

#### H-016 — Claves foráneas con `ondelete=CASCADE`
- **Prioridad:** P1 — Alto
- **Categoría:** modelo de datos
- **Documento y apartado:** `alembic/versions/20260101_0001_initial.py:78-79`; `backend/src/models/ticket.py:32-39`; `specs/002-multi-evento/traceability.md` §4.3 (A-24).
- **Evidencia concreta:** Las FKs de `tickets.payment_id` y `tickets.event_id` usan `ondelete='CASCADE'`.
- **Problema y escenario:** Borrar un pago o un evento (por error o operación administrativa) borraría en cadena los tickets históricos asociados.
- **Consecuencia potencial:** Pérdida de datos históricos de entradas y pagos; imposibilidad de auditoría y conciliación.
- **Corrección recomendada:** Cambiar a `RESTRICT` y prohibir el borrado lógico de pagos, tickets y eventos con historial (usar estados). Conforme a `FR-095`, `data-model.md` §1 (convención de borrado).
- **Bloquea la implementación:** No (corregir en migración 0002).
- **Evidencia de resolución:** FKs `RESTRICT`; ningún borrado en cascada de tickets históricos.

---

### P2 — Medio

#### H-017 — Importes en `float` en schemas y modelos
- **Prioridad:** P2 — Medio
- **Categoría:** modelo de datos / pagos
- **Documento y apartado:** `backend/src/schemas.py:31` (`total: float`); `backend/src/models/payment.py:39` (`amount: Mapped[float]`); `backend/src/models/event.py:24` (`price: Mapped[float]`); `specs/002-multi-evento/traceability.md` §4.3 (A-18).
- **Evidencia concreta:** Los importes se modelan y serializan como `float`; los contratos de `002` exigen cadena decimal exacta (`"10000.00"`) y `Decimal` en backend.
- **Problema y escenario:** Pérdida de precisión en cálculos monetarios; errores de conciliación; contratos de API incompatibles con el código actual.
- **Corrección recomendada:** Usar `NUMERIC(12,2)` en DB, `Decimal` en backend, serialización decimal string en la API. Conforme a `FR-011`, `FR-012`, `contracts.md` §1.1.
- **Bloquea:** No.

#### H-018 — Límite de 5 entradas hardcodeado
- **Prioridad:** P2 — Medio
- **Categoría:** negocio / modelo de datos
- **Documento y apartado:** `backend/src/schemas.py:14` (`le=5`); `backend/src/models/payment.py:72` (`BETWEEN 1 AND 5`); `alembic/versions/20260101_0001_initial.py:54`; `specs/002-multi-evento/traceability.md` §4.3 (A-19).
- **Evidencia concreta:** El máximo de 5 está fijado en el schema Pydantic, el modelo SQLAlchemy y la migración, no en una columna configurable por evento.
- **Problema y escenario:** No se adapta a `max_tickets_per_purchase` configurable por evento (FR-017).
- **Corrección recomendada:** Reemplazar el valor hardcodeado por `event.max_tickets_per_purchase` validado en backend. Conforme a `FR-017`, `FR-018`.
- **Bloquea:** No.

#### H-019 — No hay expiración activa de reservas
- **Prioridad:** P2 — Medio
- **Categoría:** negocio / modelo de datos
- **Documento y apartado:** `specs/002-multi-evento/traceability.md` §4.3 (A-20); `specs/001-compra-entrada/spec.md:281-287` (expiración lazy); `data-model.md` §3.3 (`expires_at` existe pero no hay tarea de liberación).
- **Evidencia concreta:** Los pagos `pending` tienen `expires_at`, pero no hay mecanismo que libere la reserva de forma proactiva; solo se evalúa al llegar un webhook ("lazy").
- **Problema y escenario:** Una compra iniciada y abandonada bloquea capacidad hasta que llegue otro webhook para ese pago o se ejecute una limpieza manual.
- **Corrección recomendada:** Implementar liberación idempotente de reservas vencidas (tarea programada o comando), sin Redis ni colas. Conforme a `EC-10`, `T022`.
- **Bloquea:** No.

#### H-020 — No hay rate limiting
- **Prioridad:** P2 — Medio
- **Categoría:** seguridad
- **Documento y apartado:** `specs/002-multi-evento/traceability.md` §4.3 (A-21); `spec.md` FR-060; `contracts.md` §1.6.
- **Evidencia concreta:** No existe middleware ni dependencia de rate limiting en `main.py` ni en los endpoints.
- **Problema y escenario:** Abuso de inicio de compra, scanner y fuerza bruta sin respuesta explícita.
- **Corrección recomendada:** Límites por endpoint (compra, scanner, ticket, admin) con respuesta 429 y `Retry-After`. Conforme a `contracts.md` §1.6.
- **Bloquea:** No.

#### H-021 — Asunto y datos de email hardcodeados
- **Prioridad:** P2 — Medio
- **Categoría:** negocio
- **Documento y apartado:** `backend/src/services/email.py:24` ("Tu entrada para el Festival Wachín"); `specs/002-multi-evento/traceability.md` §4.3 (A-16).
- **Evidencia concreta:** El asunto y el cuerpo del email están hardcodeados para Festival Wachín; si `event_date` o `start_time` son nulos, `_format_date`/`_format_time` fallarían con `AttributeError`.
- **Problema y escenario:** No soporta Music God Festival ni eventos con fecha/hora pendientes.
- **Corrección recomendada:** Plantilla por evento con datos de la configuración y manejo de valores nulos ("fecha a confirmar"). Conforme a `EC-02`, `FR-005`.
- **Bloquea:** No.

#### H-022 — Validación de nombres acepta solo espacios
- **Prioridad:** P2 — Medio
- **Categoría:** negocio
- **Documento y apartado:** `backend/src/schemas.py:16-23`; `specs/002-multi-evento/traceability.md` §4.3 (A-17).
- **Evidencia concreta:** `NAME_PATTERN` permite solo letras y espacios; `strip()` se aplica después del `fullmatch`, por lo que `"   "` pasa el regex y queda vacío tras el recorte.
- **Problema y escenario:** Se acepta un nombre inválido (vacío tras recorte).
- **Corrección recomendada:** Validar que el nombre no esté vacío después del `strip()`. Conforme a `FR-039`.
- **Bloquea:** No.

#### H-023 — `TicketStatus` es una clase `str`, no un enum
- **Prioridad:** P2 — Medio
- **Categoría:** modelo de datos
- **Documento y apartado:** `backend/src/models/ticket.py:18-21`; `specs/002-multi-evento/traceability.md` §4.4 (A-26).
- **Evidencia concreta:** `TicketStatus` define constantes como atributos de clase `str`, no como `enum.Enum`. Menos validación estática.
- **Corrección recomendada:** Opcional; mantener estados y constraints de DB es suficiente para MVP.
- **Bloquea:** No.

#### H-024 — No hay mecanismo de recuperación si el webhook de Mercado Pago nunca llega
- **Prioridad:** P2 — Medio
- **Categoría:** pagos / negocio (brecha documental en 002)
- **Documento y apartado:** `specs/002-multi-evento/spec.md` §6 (FR-050, FR-056); `contracts.md` §3.2 (`GET /v1/payments/{id}/status` lee estado local, no MP).
- **Evidencia concreta:** La confirmación de pago depende exclusivamente del webhook. Si el webhook nunca llega (red caída, MP no notifica), el pago queda `pending` para siempre y los tickets nunca se emiten. `GET /v1/payments/{id}/status` solo refleja el estado local, no consulta MP.
- **Problema y escenario:** Comprador paga, vuelve al sitio, ve "pendiente" indefinidamente, no recibe entrada.
- **Consecuencia potencial:** Clientes insatisfechos, pagos realizados sin entrada, necesidad de intervención manual no documentada.
- **Corrección recomendada:** Definir un mecanismo de recuperación: endpoint de verificación bajo demanda que consulte MP (con autenticación del comprador por token de compra), o acción administrativa para consultar y aprobar pagos varados, con registro de auditoría.
- **Bloquea:** No, pero recomendado antes de producción.
- **Evidencia de resolución:** Existe un camino documentado para resolver pagos `pending` cuyo webhook no llegó.

#### H-025 — Documentación operativa vacía
- **Prioridad:** P3 — Bajo
- **Categoría:** documentación
- **Documento y apartado:** `specs/002-multi-evento/traceability.md` §2 ("docs/*.md siguen en 0 bytes (12 archivos)"); `quickstart.md` T094.
- **Evidencia concreta:** 12 archivos en `docs/` con longitud 0.
- **Corrección recomendada:** Actualizar `docs/` con configuración, despliegue, backup, migración, rollback y operación del evento (T094).
- **Bloquea:** No.

#### H-026 — Handler no controlado loguea mensaje de excepción
- **Prioridad:** P3 — Bajo
- **Categoría:** seguridad
- **Documento y apartado:** `backend/src/api/errors.py:36-42`; `traceability.md` §4.4 (A-27).
- **Evidencia concreta:** `unhandled_error_handler` loguea `exc` con `.exception()`, lo que podría incluir PII si una excepción la contiene.
- **Corrección recomendada:** Revisar logging; no incluir PII ni secretos en mensajes de excepción.
- **Bloquea:** No.

#### H-027 — `preference_id` no persistido
- **Prioridad:** P3 — Bajo
- **Categoría:** modelo de datos / pagos
- **Documento y apartado:** `specs/002-multi-evento/traceability.md` §4.3 (A-25); `contracts.md` §3.1 (respuesta incluye `preference_id`).
- **Evidencia concreta:** El modelo `Payment` no tiene columna `preference_id`; no se puede reutilizar ni auditar la preferencia de MP.
- **Corrección recomendada:** Agregar `preference_id` a `payments` (ya en `data-model.md` §3.3).
- **Bloquea:** No.

#### H-028 — `access_token` nunca expira (decisión de spec con riesgo de seguridad)
- **Prioridad:** P3 — Bajo
- **Categoría:** seguridad
- **Documento y apartado:** `specs/001-compra-entrada/spec.md:196-199` (validez nunca expira); `specs/002-multi-evento/spec.md` §6 (FR-066 no define expiración); `checklists/requirements.md` §6 ("expiración/revocación del access_token está definida. Pospuesta").
- **Evidencia concreta:** El token de acceso nunca expira y no hay mecanismo de revocación.
- **Problema y escenario:** Si un enlace de ticket se filtra, da acceso perpetuo a la vista del ticket.
- **Corrección recomendada:** Considerar expiración o revocación futura; por MVP, mantener sin expiración pero documentar el riesgo.
- **Bloquea:** No.

---

## C. Matriz de trazabilidad

| Requisito | Spec (002) | Contrato | Modelo de datos | Tareas | Pruebas (evidencia) | Estado |
|-----------|-----------|----------|-----------------|--------|---------------------|--------|
| FR-001..FR-012 Identidad y configuración del evento | §6.1 | §2, §7 | §3.1 | T018–T026 | test_events_api, test_admin_api | No implementado |
| FR-013..FR-023 Capacidad | §6.2 | §3.1, §7.7 | §3.1, §4.2–4.5 | T021, T022, T050 | test_capacity, test_capacity_concurrency | No implementado (actual: defectuoso H-003) |
| FR-024..FR-036 Precio y promoción | §6.3 | §3.1, §7.5 | §3.2–3.3, §4.1 | T020, T070–T074 | test_pricing, test_promotions | No implementado |
| FR-037..FR-048 Compra | §6.4 | §3 | §3.3, §4.2 | T030–T034, T039, T040 | test_payments_api, test_purchase_flow | Parcial (actual defectuoso: H-006, H-008) |
| FR-049..FR-061 Pagos/seguridad | §6.5 | §4, §1.5–1.6 | §3.3, §3.5 | T035, T051–T057 | test_webhooks | No implementado (actual defectuoso: H-004, H-005) |
| FR-062..FR-076 Tickets/QR/email | §6.6 | §5, §6 | §3.4, §3.6 | T036–T038, T060–T63 | test_tickets_api, test_scanner | Parcial (actual defectuoso: H-009, H-010, H-011) |
| FR-077..FR-085 Frontend | §6.7 | §2, §3, §5, §6 | — | T030, T031, T039, T062, T072, T081 | — | No implementado (actual: hardcodeado H-021) |
| FR-086..FR-093 Multi-evento | §6.8 | §2, §3, §6 | §3.1, §3.3 | T080–T085 | test_multi_event | No implementado (preparado) |
| FR-094..FR-100 Migraciones | §6.9 | — | §6 | T011–T015, T085, T091 | test_migration | No ejecutado |
| SC-006 Webhook duplicado | §9 | — | §3.5, §4.3 | T035, T051 | test_webhooks (duplicado) | No implementado (actual: H-004) |
| SC-008 Concurrencia capacidad | §9 | — | §3.1, §4.2 | T050 | test_capacity_concurrency | No ejecutado en PostgreSQL (H-015) |
| SC-009 Doble escaneo | §9 | §6 | §3.4, §4.6 | T063 | test_scanner | No implementado |
| SC-010 Entrada otro evento | §9 | §6 | §3.4 | T060, T063 | test_scanner | No implementado (actual: H-010) |
| SC-011 Conservación histórica | §9 | — | §3.3–3.4, §8 | T014, T085, T091 | test_migration | No ejecutado |
| SC-014 Importe distinto | §9 | §4 | §3.3 | T052 | test_webhooks | No implementado (actual: H-005) |
| SC-017 Sin secretos | §9 | §1.5, §1.7 | — | T002, T018, T055, T092 | — | No resuelto (actual: H-002) |
| SC-018 Una cabeza de Alembic | §9 | — | §6 | T004, T014, T091 | `alembic heads` | No verificado en PostgreSQL |

**Partes faltantes en la trazabilidad:**
- No hay prueba que vincule `FR-050` (consultar pago real en MP) con un mock de MP sandbox en el repo actual.
- No hay prueba de `FR-056` (política de reembolsos/contracargos) porque D-06 está pendiente.
- No hay prueba de `FR-060` (rate limiting) porque no existe implementación.
- `GET /v1/payments/{id}/status` no tiene prueba de que no se confíe en el retorno del navegador (FR-045).
- No hay prueba de recuperación de pagos varados sin webhook (H-024).

---

## D. Decisiones pendientes

### Decisiones comerciales (responsable: organizador/propietario; ninguna puede ser resuelta por el agente implementador)

| ID | Decisión | Bloquea | Notas |
|----|----------|---------|-------|
| D-01 | Fecha definitiva: 12 o 13 de diciembre de 2026 | Publicación y venta | Evento queda en `draft` sin fecha |
| D-02 | Capacidad total del evento | Publicación, venta, control de sobreventa | Sin capacidad válida no se vende (FR-013) |
| D-03 | Precio final (referencia ARS 10.000) | Precio, promoción, comunicación | Valor inicial configurable |
| D-04 | Horario del evento | Publicación y página del evento | |
| D-05 | Activación de 2x1 y regla para impares/compra de 1 | Habilitar promoción | Deshabilitada por defecto; regla propuesta `ceil(q/2)` |
| D-06 | Política de devoluciones/reembolsos y liberación de capacidad | Implementar reembolsos | Regla conservadora por defecto: no liberar si hubo uso |
| D-07 | Ventana de venta (inicio/fin) | Operación | Puede quedar abierta por defecto |
| D-08 | Dirección, ciudad del lugar | Página y email | Opcional |
| D-09 | Descripción, artistas, textos, imágenes | Página | Opcional |
| D-10 | Music God: evento nuevo o rebranding del mismo | Asignación de datos históricos | Afecta backfill de la migración |
| D-11 | Quién administra y con qué credencial | Seguridad y operación | Define `ADMIN_SECRET` |
| D-12 | ¿Máximo de 5 incluye bonificadas? | Límite y promoción | Spec asume que sí |
| D-13 | ¿Festival Wachín sigue accesible? | Compatibilidad y URLs | |
| D-14 | ¿Misma cuenta de Mercado Pago? | Conciliación y credenciales | Hipótesis a validar |
| D-15 | Proveedor/remitente de email definitivo | Entrega en producción | |

### Decisiones técnicas (responsable: equipo técnico; algunas dependen de comerciales)

| ID | Decisión | Bloquea | Notas |
|----|----------|---------|-------|
| B-01 | Enmienda constitucional (Constitución v1.0.0 inexistente en repo) | Toda implementación de 002 | La Constitución referenciada no se encuentra en `.specify/memory/constitution.md` |
| B-02 | Rotación y purga de secretos | Despliegue seguro | Secretos reales en `config.py` y `.env.example` |
| B-03 | Decisiones D-01 a D-15 | Publicación y venta | |
| B-04 | Aprobación del cambio de semántica de capacidad | Migración y venta | `reserved` + `sold` |
| B-05 | Verificación de migración/enum y backup | Aplicar migración 0002 | Desajuste `payments.status` (H-007) |
| B-06 | Administrador y autenticación | API admin | Depende de D-11 |
| B-07 | Cuenta MP y proveedor de email | Credenciales/conciliación | Depende de D-14, D-15 |

**Ninguna fase de `tasks.md` puede comenzar hasta cerrar B-01 a B-07** (según `traceability.md` §6 y `tasks.md` encabezado).

---

## E. Riesgos de implementación (si el tercer agente implementa las SDD tal como están)

1. **Sobreventa en producción (H-003).** Si el agente copia la lógica actual de `webhooks.py` (decrementar `reserved_quantity` al aprobar) en lugar de implementar `reserved`+`sold`, se venderá por encima de la capacidad. Riesgo demostrado por el código actual.

2. **Tickets duplicados por webhooks concurrentes (H-004).** Si el agente no implementa lock + `UPDATE ... WHERE status='pending'` + deduplicación, dos notificaciones de MP emitirán tickets duplicados. Riesgo demostrado por el código actual.

3. **Cobros por importe incorrecto (H-005, H-006).** Si el agente construye la preferencia MP con `event.price` vigente y no verifica el importe del webhook, un cambio de precio o un pago menor generarán cobros incorrectos y tickets sin cobertura. Riesgo demostrado.

4. **Exposición de credenciales (H-002).** Si el agente no rota los secretos embebidos antes de desplegar, cualquiera con acceso al repo compromete la cuenta de MP. Riesgo demostrado.

5. **Fallo de migración por tipo de dato (H-007).** Si el agente aplica la migración `0002` sin alinear `payments.status` entre modelo (Enum) y esquema real (VARCHAR), la migración puede fallar en PostgreSQL. Riesgo potencial no comprobado en este entorno (no hay PostgreSQL corriendo).

6. **Pérdida de emails (H-011).** Si el agente mantiene el envío síncrono por ticket después del commit, los emails se perderán ante fallos de SMTP. Riesgo demostrado.

7. **Entradas de otro evento aceptadas (H-010).** Si el agente despliega el scanner sin contexto de evento en un contexto con el evento histórico presente, se aceptarán entradas de Festival Wachín para Music God. Riesgo demostrado.

8. **Pruebas de concurrencia inválidas (H-015).** Si el agente valida la no-sobreventa solo con SQLite, la garantía no se demuestra para PostgreSQL. Riesgo potencial.

9. **Implementar multi-evento antes de estabilizar US1–US5.** Las SDD separan las fases, pero el agente podría sentirse tentado a construir el listado de eventos y la UI multi-evento (Fase 6) antes de que la compra y el pago sean confiables, diluyendo el foco y retrasando la entrega para diciembre. Las SDD lo desaconsejan explícitamente (`tasks.md` reglas de ejecución), pero no lo impiden técnicamente.

10. **Activar 2x1 sin D-05.** Las SDD dejan la promoción deshabilitada por defecto, pero nada impide que el agente la habilite prematuramente con una regla errónea, generando cobros incorrectos.

---

## F. Incompatibilidades con el proyecto real

| # | SDD / 002 dice | Código real | Tipo de incompatibilidad |
|---|---------------|-------------|--------------------------|
| F-01 | Precio y capacidad configurables por evento, sin hardcodeo (FR-002, FR-007) | `index.tsx` hardcodea "Festival Wachín", fechas, lugar, ARS 7.000, 150, 5; `checkout.tsx` hardcodea "Festival Wachín" y rango 1-5 | Frontend ignora la autoridad del backend |
| F-02 | `available = capacity - reserved - sold` (FR-014) | No existe contador `sold_quantity`; disponibilidad no se expone; `reserved_quantity` se decrementa al aprobar | Modelo y API no cumplen el contrato de disponibilidad |
| F-03 | Snapshot de precio y promoción (FR-024 a FR-027) | No hay columnas de snapshot; `payment.amount = float(event.price) * quantity`; preferencia usa `float(event.price)` | Incompatibilidad total con el requisito de precio inmutable |
| F-04 | Webhook atómico, idempotente, con verificación de importe/moneda (FR-049 a FR-051) | Webhook sin lock, sin dedupe, sin verificación de importe/moneda | Implementación actual no cumple el contrato de seguridad |
| F-05 | `qr_token` no expuesto; email enmascarado; QR por `access_token` (FR-064, FR-067, FR-068) | `tickets.py:57-59` expone `qr_token` en URL; `:66` devuelve `buyer_email` completo | Contrato de ticket incompatibles |
| F-06 | Scanner con contexto de evento y rechazo `WRONG_EVENT` (FR-071) | `scanner.py` valida sin `event_id` | Incompatibilidad de seguridad |
| F-07 | Email outbox por compra con reintentos (FR-073 a FR-075) | Email síncrono por ticket después del commit, sin reintento | Incompatibilidad de entrega |
| F-08 | Importes como cadena decimal, `Decimal` en backend (FR-011, FR-012) | `float` en schemas y modelos | Incompatibilidad de tipo y precisión |
| F-09 | Límite por compra configurable `max_tickets_per_purchase` (FR-017) | Límite 5 hardcodeado en schema, modelo y migración | Incompatibilidad de configuración |
| F-10 | `payments.event_id` obligatorio (data-model §3.3) | `payments` no tiene `event_id` | Incompatibilidad de modelo para multi-evento |
| F-11 | FKs `RESTRICT`, no borrado en cascada (data-model §1) | FKs con `ondelete=CASCADE` | Incompatibilidad de integridad de datos históricos |
| F-12 | `payments.status` alineado entre modelo y migración | Modelo: Enum con `create_type=False`; migración: `VARCHAR(20)` | Riesgo de fallo de tipo en PostgreSQL |
| F-13 | Secretos fuera del repositorio, sin defaults utilizables (NFR-001, SC-017) | Valores reales de MP y scanner en `config.py` y `.env.example` | Incompatibilidad crítica de seguridad |
| F-14 | Constitución v1.0.0 como fuente de autoridad | Archivo `.specify/memory/constitution.md` no existe en el repositorio | Incompatibilidad documental/gobernanza |
| F-15 | Pruebas contra PostgreSQL para concurrencia y migración (plan.md) | Pruebas en SQLite con `create_all` | Incompatibilidad de estrategia de pruebas |

---

## G. Correcciones requeridas antes de aprobar

El primer agente debe realizar, como mínimo, los siguientes cambios en las SDD (sin modificar código de aplicación):

1. **G-1 (P0):** Localizar o recrear `.specify/memory/constitution.md` (Constitución v1.0.0) y registrar la enmienda aprobada que reconozca Music God Festival y autorice multi-evento como objetivo posterior. Sin esto, `plan.md` sigue en estado "NO PASA".

2. **G-2 (P0):** Exigir explícitamente en las SDD (o en `tasks.md` Fase 0) la rotación y purga de todos los secretos embebidos (`config.py`, `.env.example`, historia de Git) antes de cualquier despliegue. Marcar como bloqueante B-02.

3. **G-3 (P0):** Reafirmar en `spec.md` y `data-model.md` que la corrección de capacidad (`reserved`+`sold`, no liberar al aprobar) es una condición previa a vender, no una mejora pospuesta.

4. **G-4 (P0):** Reafirmar que el webhook debe ser atómico (`SELECT ... FOR UPDATE` + `UPDATE ... WHERE status='pending'`), idempotente (tabla `webhook_events`, dedupe por `provider_event_id`/`payload_hash`) y verificar importe/moneda contra el snapshot.

5. **G-5 (P0):** Exigir snapshot inmutable de precio, promoción, unidades pagas/bonificadas, subtotal, descuento y total en `payments`, y que la preferencia MP y el webhook usen exclusivamente ese snapshot.

6. **G-6 (P0):** Exigir alineación del tipo de `payments.status` entre modelo SQLAlchemy y esquema PostgreSQL real antes de aplicar la migración `0002`, con prueba en base aislada.

7. **G-7 (P1):** Exigir que el frontend persista la `Idempotency-Key` por intento de compra (no generar una nueva en cada llamada).

8. **G-8 (P1):** Exigir que la vista del ticket no devuelva `qr_token` ni email completo; QR por endpoint basado en `access_token`.

9. **G-9 (P1):** Exigir el endpoint de scanner con contexto de evento (`/v1/events/{slug}/tickets/{qr_token}/validate`) y rechazo `WRONG_EVENT` sin consumir.

10. **G-10 (P1):** Exigir `email_outbox` con reintentos, un email por compra, y que la emisión no dependa del envío de email.

11. **G-11 (P1):** Exigir autenticación de administrador (`ADMIN_SECRET` separado de `SCANNER_SECRET`), control de versión optimista (`If-Match`) y `event_audit_log` inmutable antes de exponer la API de configuración.

12. **G-12 (P1):** Exigir pruebas de concurrencia y migración contra PostgreSQL real (no SQLite) como criterio de salida obligatorio (SC-008, SC-018).

13. **G-13 (P2):** Definir un mecanismo de recuperación para pagos `approved` cuyo webhook nunca llegó (comprador atrapado en pending).

14. **G-14 (P2):** Exigir rate limiting en endpoints sensibles (compra, scanner, admin).

15. **G-15 (P2):** Exigir que los datos comerciales dejen de estar hardcodeados en el frontend (`index.tsx`, `checkout.tsx`) y se consuman de la API pública.

16. **G-16 (P2):** Cambiar FKs de `ondelete=CASCADE` a `RESTRICT` y prohibir borrado en cascada de datos históricos.

17. **G-17 (Documento):** Marcar claramente qué decisiones de `spec.md` §13 son comerciales (D-01 a D-15) y cuáles son técnicas (B-01 a B-07), y dejar explícito que ninguna puede ser resuelta por el agente implementador.

---

## H. Mejoras no bloqueantes (posponibles)

| ID | Mejora | Prioridad | Puede posponerse hasta |
|----|--------|-----------|------------------------|
| H-017 | `Decimal`/cadena decimal en importes | P2 | Fase 1 (T016) |
| H-018 | Límite por compra configurable | P2 | Fase 1/2 |
| H-019 | Expiración activa de reservas | P2 | Fase 2 (T022) |
| H-020 | Rate limiting | P2 | Fase 3 (T054) |
| H-021 | Plantilla de email por evento | P2 | Fase 2 (T038) |
| H-022 | Validación de nombre tras recorte | P2 | Fase 2 (T033) |
| H-023 | `TicketStatus` como enum | P3 | Opcional |
| H-025 | Documentación operativa (`docs/`) | P3 | Fase 7 (T094) |
| H-026 | Logging seguro sin PII | P3 | Fase 3 (T055, T057) |
| H-027 | Persistir `preference_id` | P3 | Fase 1 (T013) |
| H-028 | Expiración/revocación de `access_token` | P3 | Futuro |
| Multi-evento completo (listado, administración multi-evento, RBAC) | P3 | Fase 6 (posterior al evento) |

---

## I. Veredicto final

### Veredicto: RECHAZADO

Las SDD `002-multi-evento` no están en condiciones de pasar a implementación. El veredicto es **RECHAZADO** (no **APROBADO CON OBSERVACIONES**) porque existen defectos críticos (P0) que hacen inseguro comenzar la implementación, y bloqueantes humanos que ningún agente puede resolver por su cuenta.

### Justificación

1. **Bloqueante documental irreductible:** La Constitución v1.0.0 referenciada como autoridad (`traceability.md`, `plan.md`) no existe en el reposatorio (`.specify/memory/constitution.md` ausente). El bloqueante B-01 (enmienda constitucional) no puede cerrarse, por lo que la implementación de `002` carece de autorización de gobernanza verificable.

2. **Defectos críticos demostrados en el código actual que las SDD deben corregir antes de vender:** sobreventa estructural (H-003), webhook no atómico ni idempotente (H-004), falta de verificación de importe/moneda (H-005), ausencia de snapshot de precio (H-006), desajuste de tipo `payments.status` (H-007) y secretos embebidos (H-002). Implementar sobre esta base sin corregir estos puntos arriesga cobros incorrectos, emisión indebida de entradas y exposición de credenciales.

3. **Decisiones comerciales pendientes:** D-01 a D-15 (fecha, capacidad, precio, 2x1, modelo de evento, cuenta MP, email) están sin definir y bloquean la publicación y venta. No corresponde al agente inventarlas.

### Condiciones necesarias para avanzar (para alcanzar APROBADO CON OBSERVACIONES o APROBADO)

1. Cerrar B-01: Constitución presente y enmienda aprobada (G-1).
2. Cerrar B-02: secretos rotados y eliminados del repositorio y la historia (G-2).
3. Cerrar B-03 a B-07: decisiones comerciales D-01 a D-15, cambio de capacidad, verificación de migración, administrador, cuenta MP y email (G-17).
4. Aplicar G-3 a G-16 (correcciones P0 y P1) en las SDD y `tasks.md`.
5. Ejecutar pruebas de concurrencia y migración contra PostgreSQL real (G-12).
6. Resolver D-06 (política de reembolsos) antes de implementar T053.
7. Resolver D-05 antes de habilitar 2x1 (T074).

Solo después de cumplir estas condiciones, el tercer agente podrá implementar el alcance autorizado (Fase inmediata: Music God Festival, evento único, sin multi-evento completo) estrictamente según las SDD corregidas, sin inventar requisitos ni tomar decisiones comerciales.

---

**Fin del informe.** Este documento es un informe de revisión independiente; no altera las SDD originales, no modifica código, no ejecuta migraciones y no realiza commits. Queda a la espera de instrucciones antes de cualquier modificación posterior.
