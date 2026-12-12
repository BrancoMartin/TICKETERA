# Registro de decisiones y bloqueantes — Plataforma de Ticketing Multi-Evento

**Estado**: registro vivo para revisión independiente. **No aprobado. No autoriza implementación.**
**Fecha de corrección documental**: 2026-10-30 (actualización multi-evento; segunda ronda 2026-10-27; primera ronda 2026-10-25). **Tercera ronda: 2026-11-06** (decisiones del propietario D-20 a D-23, registradas por instrucción directa). **Revisión T009: 2026-11-08**. **Cuarta ronda: 2026-11-26** (D-06, D-16, D-17, D-18 y B-08 resueltas por el propietario, registradas por instrucción directa). **Quinta ronda: 2026-12-11** (P-01, P-04, P-05 y P-07 resueltos; D-20 modificada; D-25 a D-28 nuevas; registradas por instrucción directa del propietario). **Sexta ronda: 2026-12-12** (P-02 y P-03 resueltos con D-29 y D-30; D-31 fija los datos definitivos del evento).
**Alcance**: centraliza las decisiones del propietario (D-01 a D-23), los bloqueantes de gobernanza y operación (B-01 a B-08) y los **criterios de bloqueo unificados** (§5). Es la **única fuente** de criterios de bloqueo: `plan.md`, `tasks.md`, `traceability.md`, `quickstart.md`, `operations.md` y `checklists/requirements.md` remiten a este documento.

## 1. Reglas de este registro

1. Una propuesta técnica no equivale a una decisión aprobada.
2. Cada decisión tiene responsable, opciones, recomendación técnica (si corresponde), consecuencia de no decidir, **comportamiento seguro mientras está pendiente**, tareas bloqueadas y trabajo que puede prepararse.
3. Ningún agente puede marcar una decisión como aprobada, inventar un valor comercial ni elegir una política de reembolso, contracargo o pago tardío.
4. El "comportamiento seguro mientras está pendiente" es un requisito técnico conservador (no emitir, no liberar, registrar y derivar a revisión). **No es la política comercial** y no cierra la decisión.
5. Las operaciones de seguridad (rotación, purga de historia, backups reales) requieren autorización y un procedimiento operativo separado (`operations.md`). No se ejecutan en esta etapa.
6. Una decisión registrada debe incluir valor, fecha, responsable y evidencia (enlace, acta o mensaje).

## 2. Clasificación del trabajo

| Clase | Qué incluye | Requisito para avanzar |
|---|---|---|
| **Documental** | Especificaciones, contratos, modelo, tareas, checklists, trazabilidad, constitución enmendada (v1.1.0). | Ninguno (puerta **G-DOC**). |
| **Preparación técnica reversible** | Verificación del esquema inicial en PostgreSQL aislado (T004), verificación de sandbox y documentación oficial del proveedor (T005), infraestructura de pruebas PostgreSQL (T010). No implementa funcionalidad de `002`. | Puerta **G-PREP** (§5). |
| **Implementación de `002`** | Código de funcionalidades de `002` con valores de prueba explícitos; nunca valores comerciales definitivos hardcodeados. | Puerta **G-IMPL** + bloqueantes propios de cada tarea (§6). |
| **Operaciones con datos reales** | Credenciales productivas, backups de producción, SMTP real, configuración comercial real. | Puerta **G-OPS** (§5). |
| **Publicación y venta** | Evento publicado, venta abierta, cobros reales, emisión real. | Puerta **G-VENTA** (§5). |

## 3. Decisiones del propietario

> Ninguna de estas decisiones puede ser resuelta por un agente. Los valores "recomendados" son técnicos, no comerciales. D-01..D-04, D-07..D-09, D-14, D-15 y D-19 son comerciales/operativas del negocio; D-06, D-11, D-15, D-16 y D-19 combinan negocio y seguridad/infraestructura (el responsable figura en cada ficha). **D-05 y D-12 quedaron fuera del MVP; D-10 y D-13 están resueltas.** **D-20 a D-23 fueron resueltas por el propietario el 2026-11-06** (scanner postergado, listado de compradores, acompañantes opcionales, sin registro manual de ingresos). **D-11 y B-04 fueron aprobadas por el propietario el 2026-11-06.** **D-06, D-16, D-17, D-18 y B-08 fueron resueltas por el propietario y registradas el 2026-11-26.**

### D-01 — Fecha definitiva

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador. |
| **Opciones** | 12/12/2026; 13/12/2026; otra fecha; mantener pendiente. |
| **Recomendación técnica** | Ninguna comercial. |
| **Consecuencia de no decidir** | No se publica ni se vende. |
| **Comportamiento seguro mientras pendiente** | `event_date = NULL`; evento no publicable (FR-004); la API pública no lo expone (FR-122). |
| **Tareas bloqueadas** | Ninguna tarea de implementación. Bloquea **G-VENTA**. |
| **Trabajo seguro** | Modelo, contratos, vista administrativa con "fecha a confirmar", pruebas con fechas sintéticas. |

### D-02 — Capacidad total

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador. |
| **Opciones** | Definir N; mantener pendiente. Capacidad por sector queda fuera de alcance. |
| **Recomendación técnica** | Definir antes de abrir venta. `capacity IS NULL` nunca significa ilimitada. |
| **Consecuencia de no decidir** | No se vende. |
| **Comportamiento seguro mientras pendiente** | `capacity = NULL` bloquea publicación y compras. |
| **Tareas bloqueadas** | Ninguna tarea de implementación (las pruebas usan capacidad sintética). Bloquea **G-VENTA**. |
| **Trabajo seguro** | Invariantes y pruebas concurrentes con capacidad sintética en PostgreSQL aislado. |

### D-03 — Precio final

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador. |
| **Opciones** | Mantener ARS 10.000; otro valor. Precio por tramos fuera de alcance. |
| **Recomendación técnica** | Configurable por evento; ARS 10.000 es solo valor inicial de referencia informado por el negocio y debe marcarse como provisional. |
| **Consecuencia de no decidir** | No se publica ni se vende con precio definitivo. |
| **Comportamiento seguro mientras pendiente** | El evento en borrador no es público (FR-122); el precio provisional no se expone. |
| **Tareas bloqueadas** | Ninguna tarea de implementación. Bloquea **G-VENTA**. |
| **Trabajo seguro** | Snapshot, cálculo decimal, pruebas con precio sintético. |

### D-04 — Horario

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador. |
| **Opciones** | Hora de inicio; mantener pendiente. |
| **Consecuencia de no decidir** | No se publica ni se vende. |
| **Comportamiento seguro mientras pendiente** | `start_time = NULL`; no publicable. |
| **Tareas bloqueadas** | Ninguna tarea de implementación. Bloquea **G-VENTA**. |
| **Trabajo seguro** | Modelo con hora nullable y vista administrativa con "hora a confirmar". |

### D-05 — Activación y regla de 2x1 (fuera del MVP)

| Campo | Detalle |
|---|---|
| **Estado** | **Fuera del MVP; no aprobada.** No se implementa ni se habilita. |
| **Responsable** | Propietario/organizador (si algún día se propone). |
| **Consecuencia** | La compra funciona sin promociones: precio único por entrada. |
| **Comportamiento vigente** | No existen tablas, columnas, endpoints ni configuración de promociones (FR-028..FR-036 retirados). |
| **Tareas bloqueadas** | Ninguna: las tareas de promociones se retiraron del plan. |

### D-06 — Devoluciones, suspensiones, postergaciones y contracargos (resuelta)

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador (política comercial); criterio legal si corresponde. |
| **Estado** | **Resuelta por el propietario; registrada el 2026-11-26.** |
| **Evento realizado** | No se permiten devoluciones por motivos personales del comprador. Si el comprador no puede asistir, puede transferir o vender su entrada a otra persona **fuera de la plataforma**; el sistema no implementa transferencia ni reventa (D-22). No se devuelve el dinero por inasistencia. |
| **Evento suspendido** | El administrador DEBE poder marcar manualmente un evento como suspendido. Al suspenderse, los compradores **pueden solicitar** devoluciones. Solo se devuelve el dinero a quienes efectivamente presenten un reclamo. Únicamente son elegibles las entradas que no hayan sido utilizadas. **No** se inician devoluciones automáticas para todos los compradores. |
| **Evento postergado** | El administrador DEBE poder marcar manualmente un evento como postergado. Las entradas conservan automáticamente su validez para la nueva fecha. Los compradores también pueden solicitar una devolución. Si el comprador no reclama, conserva su entrada para la nueva fecha. Si reclama y la devolución se procesa, pierde el derecho a utilizar esa entrada. |
| **Procedimiento de devolución** | (1) El comprador presenta una solicitud. (2) El administrador verifica que el evento esté suspendido o postergado y que la entrada no haya sido utilizada. (3) El administrador autoriza e inicia la devolución. (4) La devolución se considera completada **solo** cuando Mercado Pago confirma que el dinero fue efectivamente devuelto. |
| **Mientras no hay confirmación** | No se invalida definitivamente la entrada ni se libera su capacidad. |
| **Devolución confirmada** | La entrada queda cancelada, su QR anterior deja de ser válido y el cupo correspondiente se libera para volver a venderse. |
| **Idempotencia** | Se evitan devoluciones duplicadas mediante controles de idempotencia y registro de operaciones (`payment_events`, `REFUND_REQUESTED` / `REFUND_DETECTED`). |
| **Contracargos y disputas** | Se gestionan manualmente. El sistema registra y alerta; **no** cancela automáticamente la entrada ni libera automáticamente la capacidad. Se espera una resolución confirmada antes de tomar medidas definitivas. |
| **Excepción explícita a B-04** | B-04 establece que una venta aprobada ocupa capacidad y que aprobar un pago nunca la libera. La devolución **confirmada por Mercado Pago** es una excepción explícita aprobada: al confirmarse, el cupo vuelve a estar disponible. B-04 no se modifica; la excepción no aplica a la aprobación ni a una devolución no confirmada. |
| **No cubierto por esta decisión** | Devolución parcial; evento `cancelled` (D-06 solo cubre suspendido y postergado); entradas ya utilizadas (declaradas no elegibles); canal concreto por el que el comprador presenta la solicitud. Ver §7. |
| **Tareas afectadas** | T058 (efectos de la devolución confirmada y registro de contracargos), T064 (corrección manual), T110/T111 (estado de realización del evento). |
| **Evidencia** | Instrucción directa del propietario en la sesión de trabajo del 2026-11-26. |

### D-07 — Ventana de venta

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador. |
| **Opciones** | Sin ventana (la venta abre y cierra por acción administrativa explícita); inicio/fin explícitos. |
| **Recomendación técnica** | Soportar `sale_starts_at`/`sale_ends_at` nulos. Publicar **no** abre la venta (FR-003); la venta abre solo con la acción `open`. |
| **Consecuencia de no decidir** | Se opera con apertura y cierre manuales. |
| **Tareas bloqueadas** | Ninguna. |

### D-08 — Dirección, ciudad y referencias del lugar

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador. |
| **Opciones** | Completar; dejar opcionales; ocultar. |
| **Recomendación técnica** | Campos opcionales; la UI y el email muestran solo lo disponible (FR-126). |
| **Tareas bloqueadas** | Ninguna de implementación. Contenido final antes de G-VENTA si el negocio lo exige. |

### D-09 — Descripción, artistas, textos e imágenes

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador. |
| **Opciones** | Proveer contenido; publicar sin él; no publicar. |
| **Recomendación técnica** | No inventar contenido; renderizado condicional. |
| **Tareas bloqueadas** | Ninguna de implementación. |

### D-10 — Plataforma nueva o reutilización del proyecto original (resuelta)

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-10-29).** |
| **Decisión** | Se construye una **plataforma multi-evento nueva**, sobre una **base de datos nueva**. No se importan datos del proyecto original y no se hace rebranding del mismo. |
| **Consecuencia** | No hay migración de datos, backfill ni renombrados. El nombre comercial, la fecha, el lugar, el precio y la capacidad del evento inicial siguen pendientes y se cargan desde el panel. |
| **Evidencia** | Decisión registrada en esta ficha y aplicada en `spec.md`, `data-model.md`, `plan.md` y `tasks.md`. |
| **Tareas afectadas** | T014 pasa a "esquema inicial desde cero"; T015 pasa a "cargar el evento inicial cuando el propietario confirme sus datos". |

### D-11 — Mecanismo de autenticación administrativa (resuelta)

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario + seguridad. |
| **Estado** | **Resuelta por el propietario (2026-11-06). Opción 1.** |
| **Decisión** | El panel administrativo usa **una credencial única**. La contraseña se almacena como **hash seguro** (nunca en claro ni en la base), la sesión se protege con cookie firmada y toda operación sensible queda registrada en `event_audit_log` con actor y motivo. No hay cuentas de comprador ni RBAC. |
| **Parámetros técnicos derivados** (no requieren nueva decisión) | Hash Argon2id (alternativa: bcrypt con costo ≥ 12) almacenado en variable de entorno; cookie `HttpOnly`, `Secure`, `SameSite=Strict`, expiración absoluta ≤ 12 h e inactividad ≤ 30 min; renovación del identificador de sesión al autenticar; comparación en tiempo constante; límite de intentos con bloqueo temporal. |
| **Limitación aceptada** | La auditoría identifica la **credencial**, no a una persona (SC-015). Aceptado al elegir la opción 1. |
| **Custodia y rotación** | El hash vive solo en el entorno del servidor (nunca en Git); rotación al menos cada 90 días y ante cualquier sospecha; el procedimiento se documenta en `operations.md` (T006). |
| **Consecuencia** | La decisión ya no bloquea T023. Queda pendiente el cierre documental de B-06 (T006: procedimiento de custodia y rotación). |

### D-12 — ¿El máximo por compra incluye bonificadas? (fuera del MVP)

| Campo | Detalle |
|---|---|
| **Estado** | **Fuera del MVP; no aprobada.** No existen entradas bonificadas. |
| **Comportamiento vigente** | La validación técnica cuenta la cantidad total de la compra contra `max_tickets_per_purchase` (FR-018). |
| **Tareas bloqueadas** | Ninguna: las tareas de promociones se retiraron del plan. |

### D-13 — ¿El proyecto original sigue accesible? (resuelta)

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-10-29).** |
| **Decisión** | El proyecto original (Festival Wachín) permanece **intacto y separado**. La plataforma nueva no modifica, no migra y no retira sus rutas. |
| **Consecuencia** | La base nueva no tiene tickets ni enlaces legacy; no se implementan endpoints legacy (FR-123). |
| **Evidencia** | Decisión registrada en esta ficha y aplicada en `spec.md`, `data-model.md`, `contracts.md` y `operations.md`. |
| **Tareas afectadas** | T083, T085 y T086 se cancelan o se limitan a verificar que el proyecto original no fue tocado. |

### D-14 — Cuenta de Mercado Pago

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador + finanzas. |
| **Opciones** | Misma cuenta; cuenta nueva para la plataforma. |
| **Consecuencia de no decidir** | No hay pagos reales ni conciliación. |
| **Tareas bloqueadas** | Ninguna de implementación (sandbox). Bloquea **G-OPS** y **G-VENTA**. |

### D-15 — Proveedor y remitente de email

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario + infraestructura. |
| **Opciones** | SMTP existente; proveedor transaccional. |
| **Tareas bloqueadas** | T007. Bloquea **G-OPS** y **G-VENTA**. |
| **Trabajo seguro** | Outbox y pruebas con buzón de pruebas. |

### D-16 — Vencimiento del enlace de acceso a la entrada (resuelta)

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario + seguridad. |
| **Estado** | **Resuelta por el propietario; registrada el 2026-11-26.** |
| **Decisión** | El enlace privado de acceso a una entrada (`access_token`) **no tiene vencimiento por tiempo** mientras el evento siga vigente. Si el evento se posterga, el enlace continúa funcionando hasta la nueva fecha. Una vez pasada la fecha definitiva del evento, el enlace deja de permitir el acceso. Si una entrada fue devuelta y Mercado Pago confirmó el reembolso, el acceso correspondiente queda invalidado. |
| **No implica** | No se define un período de vencimiento adicional ni una revocación administrativa general. La invalidación por reembolso confirmado es parte de D-06. |
| **Pendiente técnico** | El instante exacto de corte ("pasada la fecha definitiva") no fue especificado; ver §7. |
| **Tareas afectadas** | T044. Ya no bloquea **G-VENTA**. |
| **Evidencia** | Instrucción directa del propietario en la sesión de trabajo del 2026-11-26. |

### D-17 — Límite de entradas por comprador (resuelta)

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador. |
| **Estado** | **Resuelta por el propietario; registrada el 2026-11-26.** |
| **Decisión** | Máximo de **5 entradas por compra** (`max_tickets_per_purchase = 5`). **No** existe límite acumulado por comprador. **No** se limita la cantidad de compras realizadas con un mismo correo electrónico. **No** se exige verificación de identidad para comprar varias veces. |
| **Alcance** | Mantiene la regla existente de máximo 5 por compra; no crea cuentas de comprador ni identidad verificada. |
| **Tareas afectadas** | T043 pasa a documentar que solo existe límite por compra. Ya no bloquea. |
| **Evidencia** | Instrucción directa del propietario en la sesión de trabajo del 2026-11-26. |

### D-18 — Medios de pago permitidos (resuelta)

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario/organizador + finanzas. |
| **Estado** | **Resuelta por el propietario; registrada el 2026-11-26.** |
| **Decisión** | La ticketera permitirá **únicamente medios de pago de acreditación inmediata**. No se habilitarán medios de acreditación diferida. |
| **Verificación pendiente** | La selección concreta de medios debe verificarse contra la documentación oficial y las posibilidades de configuración de Mercado Pago (V-02, V-03). **No** se fija aquí una lista de medios ni se modifican credenciales o configuraciones productivas. |
| **Consecuencia** | La vigencia de la preferencia sigue alineada con la reserva (FR-118). Al no haber medios diferidos, el pago tardío queda como caso excepcional regulado por B-08. |
| **Tareas afectadas** | Configuración productiva de T034, sujeta a **G-OPS**/**G-VENTA** y a la verificación de medios. |
| **Evidencia** | Instrucción directa del propietario en la sesión de trabajo del 2026-11-26. |

### D-19 — Retención de datos personales y backups

| Campo | Detalle |
|---|---|
| **Responsable** | Propietario + criterio legal. |
| **Opciones** | Plazo de retención de compradores, logs y backups; RPO/RTO. |
| **Comportamiento seguro mientras pendiente** | No se eliminan datos; se minimiza lo recolectado y lo registrado (FR-105). |
| **Tareas bloqueadas** | Ninguna de implementación. Debe decidirse o aceptarse explícitamente como pendiente antes de **G-VENTA**. |

### D-20 — Scanner QR postergado (no bloqueante para el MVP)

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-11-06).** |
| **Decisión** | La validación de entradas en puerta queda **postergada** y **no bloquea** la entrega del MVP. El MVP debe completarse sin scanner operativo. Cuando se implemente, el escaneo marcará las entradas como `used` de forma automática (sin registro manual de ingresos). |
| **Consecuencia documental** | US3 pasa a prioridad P3 (post-MVP). FR-069..FR-072, FR-121 y FR-123 se conservan como especificación del módulo futuro; los requisitos de emisión y vista del ticket (FR-062..FR-068) siguen en el MVP. El esquema conserva `qr_token`, `validation_enabled` y el estado `used` para no cerrar la arquitectura. |
| **No implica** | No elimina la obligación de que ningún ticket se marque `used` sin validación atómica cuando el módulo exista; no habilita marcar ingresos a mano. |
| **Evidencia** | Instrucción directa del propietario, 2026-11-06. |
| **Modificación (2026-12-11)** | El propietario decide implementar ahora el **backend** del scanner (T060, T061, T063): `POST /v1/events/{event_slug}/tickets/{qr_token}/validate` con la credencial `SCANNER_SECRET`, consumo atómico de uso único y respuesta sin datos personales; la ruta sin evento responde `409 EVENT_CONTEXT_REQUIRED`. La **pantalla** de escaneo (T062) queda para la etapa de frontend. Mientras `SCANNER_SECRET` no esté configurado, toda validación responde `401`. |

### D-21 — Listado de compradores obligatorio en el MVP

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-11-06).** |
| **Decisión** | El panel administrativo **debe** incluir un listado de compradores del evento (compras con datos de contacto, cantidad, estado del pago, estado de las entradas y fecha). Es obligatorio para el MVP. |
| **Límites** | El listado es de solo lectura, autenticado y paginado. No expone tokens ni secretos. El email se muestra enmascarado por defecto y el detalle completo se obtiene por acción administrativa explícita y auditada (FR-128). |
| **Consecuencia documental** | Nuevos FR-127 y FR-128; contrato §7.9; tareas T100 y T101. |
| **Evidencia** | Instrucción directa del propietario, 2026-11-06. |

### D-22 — Nombres de acompañantes opcionales

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-11-06).** |
| **Decisión** | Cada entrada puede llevar el nombre de su acompañante. El dato es **opcional**, se captura por entrada al iniciar la compra y se conserva como snapshot. |
| **Límites** | No crea cuentas de comprador, no habilita transferencia ni reventa y no cambia el límite de 5 entradas por compra. No se usa para validar identidad en puerta. |
| **Consecuencia documental** | Nuevo FR-129; columna `tickets.companion_name`; contrato §3.1 y §5.1; tarea T102. |
| **Evidencia** | Instrucción directa del propietario, 2026-11-06. |

### D-23 — Registro manual de ingresos fuera del MVP

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-11-06).** |
| **Decisión** | El MVP **no** incluye registro manual de ingresos ni check-in manual. La marcación de entradas usadas será exclusivamente automática cuando exista el módulo de validación (D-20). |
| **Consecuencia documental** | El panel administrativo muestra `used` como métrica derivada, sin acción de marcado manual. FR-021 sigue existiendo solo como corrección administrativa auditada de tickets, no como check-in. |
| **Evidencia** | Instrucción directa del propietario, 2026-11-06. |

### D-25 — Solo pagos aprobados o rechazados (`binary_mode`)

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-12-11).** |
| **Decisión** | La preferencia se crea con `binary_mode = true`: el pago queda aprobado o rechazado, sin estados intermedios de revisión del proveedor. |
| **Consecuencia** | Complementa D-18 (solo acreditación inmediata). El dinero en cuenta de Mercado Pago (`account_money`) nunca se excluye, porque el proveedor no lo permite; `MP_ALLOWED_PAYMENT_TYPES` excluye el resto de los tipos no listados, incluido `crypto_transfer`. |
| **Evidencia** | Instrucción directa del propietario, 2026-12-11. |

### D-26 — Un evento suspendido no vende

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-12-11).** |
| **Decisión** | Un evento `suspended` bloquea las compras nuevas automáticamente (`409 EVENT_NOT_ON_SALE`, `details.reason = SUSPENDED`), sin cambiar `sales_status`. Al volver a `scheduled`, la venta queda como estaba. Un evento `postponed` sin fecha tampoco vende (`details.reason = POSTPONED`) hasta que se cargue la nueva fecha. |
| **Evidencia** | Instrucción directa del propietario, 2026-12-11. |

### D-27 — Límites de compra por minuto

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-12-11).** |
| **Decisión** | Inicio de compra: 60 por minuto por IP y 5 por minuto por email. Vista del ticket y estado del pago: 300 por minuto por IP (muchos teléfonos comparten la IP pública del lugar o de la red móvil). Administración: 60 por minuto. Scanner: 120 por minuto. Todos configurables (`RATE_LIMIT_*`, `operations.md` §2.2). |
| **No implica** | Los contadores viven en cada proceso: con dos procesos de la API el límite efectivo puede duplicarse. No se agrega infraestructura compartida para esto. |
| **Evidencia** | Instrucción directa del propietario, 2026-12-11. |

### D-28 — Aviso al propietario por compras que requieren atención

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-12-11).** |
| **Decisión** | Cada vez que una compra abre revisión, el sistema envía un email a `ALERT_EMAIL` (sin datos del comprador: solo referencia del pago, evento y motivo), además de mostrarla en el panel y en los logs. Un email por compra y por revisión abierta. Si `ALERT_EMAIL` no está configurado, quedan el panel y los logs. |
| **Evidencia** | Instrucción directa del propietario, 2026-12-11. |

### D-29 — Evento cancelado: devolución automática a todos

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-12-12).** Resuelve P-02. |
| **Decisión** | "cuando un evento es cancelado, le debemos devolver la plata a cada uno de los compradores automaticamente." Al cancelar la venta (`sales_status = 'cancelled'`, acción `cancel` con confirmación y motivo), el sistema pide a Mercado Pago la devolución total de cada compra cobrada del evento (`approved`, `partially_refunded` por el saldo restante, `late_approved`), sin otro paso del administrador. Un pago aprobado después de la cancelación no emite entradas y también se devuelve. |
| **Límites** | Las compras con una disputa abierta (`in_mediation`, `charged_back`) no se devuelven por la API: abren revisión y avisan al propietario. Mercado Pago solo acepta devoluciones dentro de los 180 días posteriores a la aprobación y con saldo suficiente en la cuenta; si rechaza, el sistema reintenta y, al agotar los intentos, abre revisión y avisa. Las entradas y la capacidad cambian solo cuando Mercado Pago confirma la devolución (D-06). |
| **Modifica** | D-06 decía "No se realizan devoluciones masivas automáticas" para eventos suspendidos o postergados; esa regla sigue vigente para esos estados. La cancelación es el único caso de devolución masiva. |
| **Evidencia** | Instrucción directa del propietario, 2026-12-12. |

### D-30 — Botón de devolución para eventos postergados o suspendidos

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-12-12).** Resuelve P-03. |
| **Decisión** | "el boton para que el usuario pida la devolucion del dinero debe aparecer cuando un evento es postergado o suspendido y debe estar a la vista de todos cuando se presenta el evento en la ticketera". Ante la pregunta de qué pasa al pedirla, el propietario eligió: "Se devuelve automático al confirmar el email". |
| **Funcionamiento** | El comprador escribe el email de la compra; la respuesta es siempre la misma, haya comprado o no. Si tiene compras que pueden devolverse, recibe un enlace por compra, válido 24 horas y de un solo uso. Al confirmarlo, el sistema pide a Mercado Pago la devolución total de esa compra y avisa al propietario (sin datos del comprador). No se puede pedir si alguna entrada de la compra ya se usó ni después del corte de acceso (P-04). |
| **Evidencia** | Instrucción directa del propietario, 2026-12-12. Identificación por email y devolución de la compra entera: criterio técnico informado al propietario en la misma consulta. |

### D-31 — Datos definitivos del evento actual

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-12-12).** |
| **Decisión** | "la fecha definitiva del evento actual y el unico hasta ahora, sera el 27 de febrero de 2027, la capacidad total es 100 personas, el precio sera de 8000 pesos". Ventana de venta: "apertura manual". El evento Festival Wachín queda publicado, sin ventana de venta, y el administrador abre la venta desde el panel. |
| **Evidencia** | Instrucción directa del propietario, 2026-12-12. Cargado por `backend/scripts/seed_festival_wachin.py`. |

### D-24 — Varios eventos publicados a la vez

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario (2026-11-30).** |
| **Decisión** | Se elimina el límite de un único evento publicado. Pueden estar publicados y en venta varios eventos simultáneamente; cada uno tiene su página `/eventos/{slug}` y aparece en `GET /v1/events`. |
| **Consecuencia documental** | La migración `0002` elimina `ux_events_single_published`. `publish` ya no responde `409 EVENT_ALREADY_PUBLISHED` (el código queda reservado, sin uso). `POST /v1/payments/start` sin `event_slug` responde `409 EVENT_REQUIRED` cuando hay más de un evento en venta (regla ya vigente de §3.1). El `downgrade` a `0001` se rechaza si hay más de un evento publicado. |
| **Evidencia** | Instrucción directa del propietario, 2026-11-30: "sisi hace eso para que pueda haber publicado varios eventos". |

## 4. Bloqueantes de gobernanza y operación
### B-01 — Enmienda constitucional

| Campo | Detalle |
|---|---|
| **Estado** | **Cerrado en esta copia (2026-10-29).** |
| **Responsable** | Propietario del proyecto. |
| **Hecho verificado** | El propietario autorizó actualizar la constitución **solo en la copia multi-evento**. Se aplicó la enmienda B-01 y la constitución pasó a **v1.1.0** (ratificada 2026-09-04, enmendada 2026-10-29), con changelog y sin falsificar fechas. |
| **Problema resuelto** | Los principios I y XII y las exclusiones limitaban el sistema a Festival Wachín y excluían múltiples eventos. La v1.1.0 define la plataforma multi-evento con un evento activo inicial y sin promociones en el MVP. |
| **Evidencia** | `.specify/memory/constitution.md` v1.1.0 y `constitution-amendment-proposal.md` (estado APROBADA Y APLICADA). |
| **Alcance** | La enmienda rige **solo en esta copia**. El proyecto original conserva su constitución v1.0.0. |
| **No implica** | No aprueba decisiones comerciales ni técnicas: B-02, B-03 y B-05..B-07 y D-01..D-04, D-07..D-09, D-14, D-15 y D-19 siguen abiertas (B-04 y D-11 se aprobaron el 2026-11-06; D-06, D-16, D-17, D-18 y B-08 se resolvieron el 2026-11-26). |
| **Bloquea** | Ya no bloquea **G-IMPL**. |

### B-02 — Rotación de credenciales y decisión sobre la historia de Git

| Campo | Detalle |
|---|---|
| **Estado** | **Abierto. Ninguna operación ejecutada.** |
| **Responsable** | Propietario + infraestructura/seguridad. |
| **Exposición registrada (sin valores)** | `backend/src/config.py` (valores por defecto de credenciales de Mercado Pago y del scanner); `.env.example` (credenciales de Mercado Pago, scanner y SMTP); `docker-compose.yml` (valores por defecto en la interpolación de `POSTGRES_PASSWORD`, `SCANNER_SECRET` y la cadena `DATABASE_URL`); historia de Git (los archivos anteriores figuran en commits previos). |
| **Operaciones requeridas** | (1) Rotar en los proveedores toda credencial expuesta, asumiendo compromiso. (2) Reemplazar valores por placeholders en `.env.example`, eliminar defaults utilizables de `config.py` y de `docker-compose.yml` (T018). (3) **Decisión del propietario**: purgar o no la historia de Git. (4) Verificar arranque seguro sin credenciales (FR-124). |
| **Criterio único de cierre** | Rotación realizada e informada sin valores; árbol de trabajo sin credenciales reales; **y** la decisión sobre la historia registrada aquí: si se decide purgar, búsqueda en la historia sin coincidencias; si se decide no purgar, constancia de que todas las credenciales que aparecen en la historia fueron rotadas y quedaron inválidas. |
| **Bloquea** | Despliegue en cualquier entorno compartido, **G-OPS**, **G-VENTA**. |

### Decisiones del propietario — seguimiento (sin identificador de bloqueante)

| Campo | Detalle |
|---|---|
| **Estado** | **Abierto.** |
| **Problema** | Las decisiones abiertas (D-01..D-04, D-07..D-09, D-14, D-15, D-19) no están cerradas. D-05 y D-12 quedaron fuera del MVP; D-10, D-11 y D-13 están resueltas; D-06, D-16, D-17, D-18 y B-08 se resolvieron el 2026-11-26. |
| **Evidencia de cierre** | Cada decisión registrada con valor, fecha, responsable y evidencia. No se cierra en bloque: cada decisión desbloquea lo indicado en §6. |

> Este seguimiento **no es un bloqueante con identificador**: cada decisión bloquea lo que §6 indica. El identificador B-03 corresponde únicamente a la verificación en PostgreSQL (T050..T059), como figura en §6.

### B-03 — Verificación en PostgreSQL

| Campo | Detalle |
|---|---|
| **Estado** | **Abierto.** |
| **Problema** | La documentación no puede probar en un PostgreSQL real las concurrencias, los CHECK y el tipo de `payments.status`; hoy los tests usan SQLite. |
| **Responsable** | Propietario técnico (ejecuta `T050..T059` con base aislada). |
| **Evidencia de cierre** | `T050..T059` ejecutadas con evidencia observada: contadores sin sobreventa bajo concurrencia, restricciones activas, tipo de `payments.status` alineado y una sola cabeza de migraciones. |
| **Bloquea** | **G-VENTA** (no bloquea el desarrollo ni la apertura de G-IMPL). |

### B-04 — Aprobación del cambio de semántica de capacidad (cerrado)

| Campo | Detalle |
|---|---|
| **Estado** | **Cerrado por el propietario (2026-11-06).** |
| **Decisión** | Se aprueba el modelo de capacidad de 002: `capacity` es el límite total de unidades; la disponibilidad es `capacity - reserved_quantity - sold_quantity`; aprobar un pago convierte la reserva en venta (`reserved -= q`, `sold += q`) y **nunca** libera capacidad. |
| **Excepción aprobada (D-06, 2026-11-26)** | Una devolución **confirmada por Mercado Pago** libera la capacidad correspondiente. No modifica la regla de aprobación: aprobar un pago nunca libera capacidad. |
| **Alcance** | Aprobación de negocio. Su verificación técnica en PostgreSQL sigue correspondiendo a B-03 (T050–T059). |
| **Evidencia** | Aprobación del propietario del 2026-11-06; aplicada en `spec.md` §6.2 y `data-model.md` §4.2–§4.3. |
| **Bloquea** | Ya no bloquea T014 ni T021. |

### B-05 — Verificación del esquema inicial, tipo y backup

| Campo | Detalle |
|---|---|
| **Estado** | **Abierto.** No verificado en PostgreSQL. |
| **Responsable** | Infraestructura/backend. |
| **Problema** | `payments.status` difiere entre modelo (Enum `create_type=False`) y migración (`VARCHAR(20)`). |
| **Evidencia de cierre** | T004 completado con evidencia. |
| **Bloquea** | T011, T014, T091. |

### B-06 — Autenticación administrativa

| Campo | Detalle |
|---|---|
| **Estado** | **Abierto.** La decisión D-11 ya está resuelta; resta el procedimiento de custodia y rotación (T006). |
| **Responsable** | Propietario (decide la custodia) con ejecución técnica en T006. |
| **Evidencia de cierre** | Mecanismo aprobado, custodia y rotación documentadas (T006). |
| **Bloquea** | T023. |

### B-07 — Cuenta de Mercado Pago y proveedor de email

| Campo | Detalle |
|---|---|
| **Estado** | **Abierto.** Depende de D-14, D-15. |
| **Responsable** | Propietario (cuenta del proveedor y remitente de email). |
| **Evidencia de cierre** | Cuenta confirmada, credenciales rotadas, remitente verificado (T005, T007). |
| **Bloquea** | **G-OPS**, **G-VENTA**. |

### B-08 — Política de compras vencidas y pagos tardíos (resuelta)

| Campo | Detalle |
|---|---|
| **Estado** | **Resuelta por el propietario; registrada el 2026-11-26.** Relacionada con D-06 y D-18. |
| **Reserva** | Una compra tiene una reserva de capacidad de **15 minutos**. Si el pago no se completa dentro de ese plazo, la compra vence: se cancela la operación y se libera la capacidad reservada. El comprador debe iniciar una compra nueva si todavía desea adquirir entradas. |
| **Compra vencida** | No puede generar una nueva emisión de entradas. |
| **Prevención del cobro tardío** | El sistema DEBE impedir, en la medida que permita la integración, que se complete un cobro asociado a una compra cuya reserva ya venció. No alcanza con ignorar una notificación tardía: se DEBE contemplar el estado real del pago en Mercado Pago. |
| **Cobro confirmado sobre compra vencida (excepcional)** | Si Mercado Pago confirma un cobro asociado a una compra vencida, el sistema lo registra como un caso de revisión/devolución: **no** emite entradas; **no** ocupa nuevamente capacidad; **no** genera una segunda compra automáticamente. El administrador gestiona la devolución del dinero; la devolución queda registrada y sigue el criterio de confirmación de Mercado Pago de D-06. |
| **Prohibición** | Una compra vencida **nunca** se aprueba normalmente por recibir una notificación tardía. La acción `issue_tickets` queda **no habilitada**: B-08 resuelta no autoriza emisión tardía. |
| **Tareas afectadas** | T008 (registro), T048 (`issue_tickets` no habilitada), T058 (efectos de la devolución). |
| **Evidencia** | Instrucción directa del propietario en la sesión de trabajo del 2026-11-26. |

## 5. Puertas de bloqueo unificadas

| Puerta | Condición | Habilita |
|---|---|---|
| **G-DOC** | Ninguna. | Trabajo documental. |
| **G-PREP** | Revisión independiente de la documentación aprobada (T009). | T004, T005, T010. No implementa funcionalidad de `002`. |
| **G-IMPL** | G-PREP + B-01 cerrado en esta copia (T001). | Tareas de implementación de las fases 1 a 8, cada una sujeta además a sus bloqueantes propios (§6). La Fase 8 (compradores y acompañantes) es parte del MVP por D-21 y D-22. |
| **G-OPS** | G-IMPL + B-02, B-07 cerrados y D-14, D-15 decididas. | Operaciones con datos y credenciales reales. |
| **G-VENTA** | G-OPS + D-01, D-02, D-03, D-04, D-11, D-16, D-18 decididas; D-19 decidida o aceptada explícitamente como pendiente por el propietario; B-03, B-04, B-05, B-06 cerrados; criterios de salida de `plan.md` verificados con evidencia; go/no-go del propietario (T095). | Publicar el evento y abrir la venta. |

Condicionales: D-05 y D-12 están **fuera del MVP** (no bloquean ni habilitan nada). **D-06 y B-08 están resueltas (2026-11-26)**: no bloquean la venta inicial; habilitan T058, bloquean permanentemente la emisión tardía (`issue_tickets`) y dejan como pendientes derivados los puntos de §7. D-07, D-08, D-09 y D-17 no bloquean la venta, pero no se inventan. **D-10 y D-13 están resueltas.** **D-20 a D-23 están resueltas (2026-11-06) y no bloquean el MVP**: D-20 reduce alcance, D-21 y D-22 agregan requisitos obligatorios, D-23 excluye el registro manual de ingresos. **D-11 (2026-11-06) y B-04 (2026-11-06) están resueltas**: la autenticación administrativa ya no bloquea T023 y el modelo de capacidad ya no bloquea T014 ni T021. **D-16, D-17 y D-18 están resueltas (2026-11-26)**: el acceso no vence por tiempo, no hay límite acumulado por comprador y solo se habilitan medios de acreditación inmediata. B-06 sigue abierto solo por el procedimiento de custodia y rotación (T006).

### Habilitación de G-IMPL por decisión del propietario (2026-11-13)

| Campo | Detalle |
|---|---|
| **Estado** | **G-IMPL abierta por decisión explícita del propietario (2026-11-13).** |
| **Decisión** | El propietario autoriza iniciar la implementación de las fases 1 a 8 aunque las quince rondas de ratificación independiente de T009 fueron no favorables. Los hallazgos documentales de esas rondas fueron corregidos (salvo R14-11 y R15-10, resueltos abajo). |
| **R14-11** | Resuelta: la aprobación del propietario y esta orden explícita sustituyen la ratificación favorable como condición de G-PREP para esta copia. No se ejecutan más rondas como condición previa al desarrollo. |
| **R15-10** | Resuelta en alcance: la validación de uso único (scanner, T060–T063) deja de ser condición de G-IMPL y queda como condición de **G-VENTA** hasta que el propietario decida una enmienda constitucional que autorice el orden de D-20. |
| **No implica** | No cierra G-OPS ni G-VENTA, ni B-02, B-03, B-05, B-06, B-07, ni decide D-01..D-04, D-07..D-09, D-14, D-15, D-19. D-06, D-16, D-17, D-18 y B-08 ya están resueltas (2026-11-26). Los bloqueantes propios de cada tarea (§6) siguen vigentes; las tareas bloqueadas se implementan con el comportamiento seguro documentado y quedan marcadas como pendientes de la decisión. |
| **Evidencia** | Instrucción del propietario en la sesión de desarrollo del 2026-11-13. |

## 6. Matriz de decisiones, bloqueantes y tareas

| ID | Tareas bloqueadas | Puerta afectada |
|---|---|---|
| D-01 Fecha | — | G-VENTA |
| D-02 Capacidad | — | G-VENTA |
| D-03 Precio | — | G-VENTA |
| D-04 Horario | — | G-VENTA |
| D-05 2x1 | — | Fuera del MVP |
| D-06 Reembolsos/contracargos | — (habilitada T058; `issue_tickets` de T048 queda no habilitada) | **Resuelta** (2026-11-26) |
| D-07 Ventana | — | — |
| D-08 Lugar | — | — |
| D-09 Contenido (incluye nombre comercial) | — | — |
| D-10 Plataforma nueva / base nueva | — | **Resuelta** |
| D-11 Auth admin | T023 (sujeta a B-06) | **Resuelta** (2026-11-06) |
| D-12 Bonificadas en el máximo | — | Fuera del MVP |
| D-13 Proyecto original intacto | — | **Resuelta** |
| D-14 Cuenta MP | — | G-OPS, G-VENTA |
| D-15 Email | T007 | G-OPS, G-VENTA |
| D-16 Token de acceso | — | **Resuelta** (2026-11-26; ya no bloquea G-VENTA) |
| D-17 Límite por persona | — | **Resuelta** (2026-11-26; sin límite acumulado) |
| D-18 Medios de pago | Configuración productiva de T034 (sujeta a verificación V-02/V-03) | **Resuelta** (2026-11-26; solo acreditación inmediata) |
| D-19 Retención | — | G-VENTA (decidida o aceptada) |
| D-20 Scanner postergado | T062 (pantalla, etapa de frontend) | **Resuelta**; modificada 2026-12-11: backend implementado (T060, T061, T063) |
| D-21 Listado de compradores | T100, T101 | **Resuelta** (obligatoria en el MVP) |
| D-22 Acompañantes opcionales | T102 | **Resuelta** (obligatoria en el MVP) |
| D-23 Sin registro manual de ingresos | — | **Resuelta** |
| B-01 | — (cerrado en esta copia) | G-IMPL desbloqueado |
| B-02 | Despliegue compartido | G-OPS, G-VENTA |
| B-03 | T050..T059 (verificación en PostgreSQL) | G-VENTA |
| B-04 | — | **Cerrado** (2026-11-06; no bloquea T014/T021) |
| B-05 | T011, T014, T091 | G-VENTA |
| B-06 | T023 | G-VENTA |
| B-07 | — | G-OPS, G-VENTA |
| B-08 | — (habilitada T058; `issue_tickets` de T048 queda no habilitada) | **Resuelta** (2026-11-26) |

## 7. Pendientes derivados de D-06, D-16, D-17, D-18 y B-08

Estos puntos **no** estaban resueltos por las decisiones registradas el 2026-11-26. El 2026-12-11 el propietario resolvió P-01, P-04, P-05 y P-07; P-06 conserva el comportamiento por defecto documentado. P-02 y P-03 se resolvieron el 2026-12-12 (D-29 y D-30). No quedan pendientes derivados abiertos.

| ID | Pendiente | Por qué | Tarea afectada |
|---|---|---|---|
| P-01 | Devolución parcial | D-06 solo define la devolución total. No se especifica qué ocurre con una devolución parcial, ni cómo afecta entradas y capacidad. **Resuelto (2026-12-11)**: se registra el importe devuelto y se abre revisión (`PARTIAL_REFUND`); el administrador elige qué entrada cancelar (T064). No hay cancelación automática. | T058, T064 |
| P-02 | Evento `cancelled` | D-06 cubre evento suspendido y postergado, pero no el estado `cancelled` (`sales_status='cancelled'`), que es distinto de ambos. **Resuelto (2026-12-12)**: D-29, devolución automática de todas las compras. | T033, T058 |
| P-03 | Canal de solicitud del comprador | No existen cuentas de comprador en el MVP; no se definió por qué medio concreto el comprador presenta la solicitud de devolución. **Resuelto (2026-12-12)**: D-30, botón público con confirmación por email y devolución automática. | T058 |
| P-04 | Corte exacto del acceso | D-16 dice "pasada la fecha definitiva", sin especificar el instante exacto (fin del día, horario del evento, zona horaria). **Resuelto (2026-12-11)**: el enlace y el QR funcionan hasta el **fin del día siguiente** a `event_date`, en la zona horaria del evento; la compra se corta en el mismo instante. Pasado ese momento, `410 TICKET_ACCESS_ENDED` (`details.reason = EVENT_ENDED`). | T044 |
| P-05 | Evento postergado sin fecha nueva | El estado `postponed` sin nueva fecha choca con `ck_events_published_requires_data`, que exige `event_date` no nulo para eventos publicados. Debe decidirse si se permite postergar sin fecha y cómo se representa. **Resuelto (2026-12-11)**: se permite postergar sin fecha ("fecha a confirmar"). El evento sigue visible, las entradas siguen válidas y no vencen, y no se vende hasta cargar la nueva fecha; la fecha puede darse en el mismo paso. La migración `0003` relaja `ck_events_published_requires_data` para exigir `event_date` solo con `occurrence_status = 'scheduled'`. | T110, T111 |
| P-06 | Devolución confirmada con entradas ya utilizadas | D-06 declara no elegibles las entradas utilizadas, pero no define qué ocurre si la devolución se confirma cuando parte de las entradas de la compra ya fue usada. **Comportamiento por defecto vigente (2026-12-11)**: las entradas `used` nunca se tocan; la devolución confirmada cancela solo las activas y libera solo su capacidad. | T058 |
| P-07 | Lista concreta de medios de pago | D-18 fija la política (solo acreditación inmediata) pero la lista concreta depende de verificar V-02/V-03 contra la documentación oficial de Mercado Pago. **Resuelto (2026-12-11)**: V-02/V-03 verificadas en la documentación oficial; lista recomendada `credit_card,debit_card,prepaid_card` más dinero en cuenta (siempre aceptado por el proveedor) y `binary_mode` (D-25). Falta la prueba de punta a punta en sandbox. | T034 |
