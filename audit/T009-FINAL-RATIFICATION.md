# T009 — Ratificación final independiente de la SDD

**Proyecto**: Festival Wachín MultiEvento
**Rama**: `feature/multi-evento`
**Fecha**: 2026-11-13
**Objeto**: `specs/002-multi-evento/` (12 archivos), `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md`, `audit/T009-INDEPENDENT-REVIEW-REPORT.md`, más `constitution.md` v1.1.0 como autoridad.
**Modo**: solo lectura documental. Los revisores no modificaron documentos ni código; no se ejecutaron migraciones, pruebas, builds ni despliegues. Este informe es el único archivo creado y lo escribe el orquestador, no los revisores.

---

## 1. Independencia de esta ratificación

Cada ronda usó **dos revisores nuevos**, sin participación previa en la redacción ni en las correcciones, con contextos separados y sin acceso al informe del otro. Cada uno recibió el mismo objeto y una lente distinta:

| Revisor | Lente | Cobertura |
|---|---|---|
| R-A | Gobernanza y consistencia interna | Jerarquía, fuente única de puertas, estados de decisiones y bloqueantes, trazabilidad, referencias, ausencia de autoaprobación. |
| R-B | Ejecutabilidad | Capacidad, autenticación, alcance MVP/scanner, contratos vs modelo, migraciones, operación, dependencias entre tareas. |

**Límite**: revisión documental estática. No sustituye pruebas de comportamiento, migraciones reales ni verificación en PostgreSQL.

---

## 2. Método de verificación

1. Lectura íntegra de los 14 documentos del objeto por cada revisor.
2. Contraste de cada corrección registrada contra el texto vigente.
3. Búsqueda de contradicciones nuevas, referencias a archivos inexistentes, requisitos sin trazabilidad y dependencias cruzadas entre tareas.
4. Verificación puntual de cada hallazgo crítico por el orquestador, leyendo el texto citado en el repositorio (no se aceptaron por autoridad del revisor).
5. `git status` antes y después de la revisión documental.

---

## 3. Rondas ejecutadas

| Ronda | Revisores | Veredicto | Resultado |
|---|---|---|---|
| Ronda 1 | 2 nuevos (R-A, R-B) | **NO FAVORABLE** | 4 contradicciones críticas (C-01..C-04) y 19 observaciones (O-01..O-19). Todas corregidas después. |
| Ronda 2 | 2 nuevos (R-A′, R-B′) | **NO FAVORABLE** | 2 contradicciones críticas (R2-01, R2-02) y 5 advertencias (R2-03..R2-07). Todas corregidas después. |
| Ronda 3 | 2 nuevos (R-A″, R-B″) | **NO FAVORABLE** | 2 contradicciones críticas (R3-01, R3-02) y 9 advertencias (R3-03..R3-11). Todas corregidas después. |
| Ronda 4 | 2 nuevos (R-A‴, R-B‴) | **NO FAVORABLE** | 3 contradicciones críticas (R4-01..R4-03) y 6 advertencias (R4-04..R4-09). Todas corregidas después. |
| Ronda 5 | 2 nuevos (R-A⁗, R-B⁗) | **NO FAVORABLE** | 1 contradicción crítica de ejecutabilidad (R5-01) y 13 advertencias (R5-02..R5-14). Todas corregidas después. |
| Ronda 6 | 2 nuevos (R-A⁵, R-B⁵) | **NO FAVORABLE** | 4 contradicciones críticas (R6-01..R6-04) y 18 advertencias (R6-05..R6-22). Todas corregidas después. |
| Ronda 7 | 2 nuevos (R-A⁶, R-B⁶) | **NO FAVORABLE** | 9 contradicciones críticas (R7-01..R7-09) y 9 advertencias (R7-10..R7-18). Todas corregidas después. |
| Ronda 8 | 2 nuevos (R-A⁷, R-B⁷) | **NO FAVORABLE** | 2 contradicciones críticas (R8-01, R8-02) y 12 advertencias (R8-03..R8-14). Todas corregidas después. |
| Ronda 9 | 2 nuevos (R-A⁸, R-B⁸) | **NO FAVORABLE** | 8 contradicciones críticas (R9-01..R9-08) y 8 advertencias (R9-09..R9-16). Todas corregidas después. |
| Ronda 10 | 2 nuevos (R-A⁹, R-B⁹) | **NO FAVORABLE** | 8 contradicciones críticas (R10-01..R10-08) y 9 advertencias (R10-09..R10-17). Todas corregidas después. |
| Ronda 11 | 2 nuevos (R-A¹⁰, R-B¹⁰) | **NO FAVORABLE** | 9 contradicciones críticas (R11-01..R11-09) y 11 advertencias (R11-10..R11-20). Todas corregidas después. |
| Ronda 12 | 2 nuevos (R-A¹¹, R-B¹¹) | **NO FAVORABLE** | 6 contradicciones críticas (R12-01, R12-02, R12-08..R12-11) y 15 advertencias (R12-03..R12-07, R12-12..R12-21). Todas corregidas después. |
| Ronda 13 | 2 nuevos (R-A¹², R-B¹²) | **NO FAVORABLE** | 7 contradicciones críticas (R13-01..R13-03, R13-06..R13-09) y 9 advertencias (R13-04, R13-05, R13-10..R13-16). Todas corregidas después. |
| Ronda 14 | 2 nuevos (R-A¹³, R-B¹³) | **NO FAVORABLE** | 10 contradicciones críticas (R14-01..R14-10) y 13 advertencias (R14-11..R14-23); 12 corregidas y R14-11 pendiente de aclaración del propietario. |
| Ronda 15 | 2 nuevos (R-A¹⁴, R-B¹⁴) | **NO FAVORABLE** | 10 contradicciones críticas (R15-01..R15-10) y 9 advertencias (R15-11..R15-19); 18 corregidas y R15-10 pendiente de decisión del propietario (conflicto D-20 / constitución). |

**Veredicto vigente: NO FAVORABLE. G-PREP: NO CUMPLIDA.**

No existe todavía una ratificación favorable del árbol corregido. Este informe **no** declara la SDD aprobada ni lista para implementación, migraciones, despliegue o venta.

---

## 4. Ronda 1 — hallazgos críticos y corrección aplicada

### C-01 — `unpublish` violaba una restricción de la base

- **Ubicación**: `contracts/contracts.md` §7.3 contra `data-model.md` (`ck_events_on_sale_requires_published`).
- **Problema**: el contrato autorizaba despublicar un evento con `sales_status = 'scheduled'`, que el esquema obliga a mantener publicado.
- **Corrección aplicada**: `unpublish` exige `sales_status` en `draft`, `closed` o `cancelled`; si no, `409 SALES_STATUS_CONFLICT`, con `cancel`/`close` previos como camino.

### C-02 — La Fase 6 del MVP dependía del scanner post-MVP

- **Ubicación**: `tasks.md` (orden mínimo).
- **Problema**: "Fase 6 solo después de T047, T050..T053 y T063" reintroducía T063, post-MVP por D-20.
- **Corrección aplicada**: la Fase 6 depende solo de T047 y T050..T053; se agregó que la Fase 4 (scanner) queda post-MVP y no bloquea nada del MVP.

### C-03 — Fase 8 (MVP) fuera de G-IMPL y de la validación final

- **Ubicación**: `decisions.md` §5 (G-IMPL) y `tasks.md` T090/T095.
- **Problema**: T100–T103 eran obligatorias del MVP por D-21/D-22 y quedaban fuera de la puerta y del go/no-go.
- **Corrección aplicada**: G-IMPL cubre las fases 1 a 8; T090 y T095 incluyen T100–T103.

### C-04 — Condiciones de venta del informe final omitían B-07 y G-OPS

- **Ubicación**: `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md` §10.
- **Problema**: la prosa se presentaba como remisión a `decisions.md` §5 sin serlo.
- **Corrección aplicada**: remisión literal a `decisions.md` §5, con G-OPS y B-07 explícitos.

**Observaciones O-01..O-19**: las 19 quedaron corregidas (estados de decisiones y bloqueantes, alcance del scanner, SC-012, tabla canónica de errores, idempotencia con `companion_names`, regla de inferencia de evento, variables de entorno, D-06 abierta, alcance D-01..D-23 y estados de readiness). Detalle en el historial de correcciones de cada documento.

---

## 5. Ronda 2 — hallazgos y corrección aplicada

### R2-01 — CRÍTICO: el informe final afirmaba una ratificación sin contradicciones que no existía

- **Ubicación**: `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md` §1 y §10.
- **Problema**: afirmaba "sin contradicciones conocidas abiertas en la última ratificación independiente" citando este mismo informe, que registraba NO FAVORABLE con C-01..C-04. Estado falso sobre la evidencia de G-PREP, incluso con la puerta marcada como no cumplida.
- **Corrección aplicada**: el informe final declara ahora que las ratificaciones ejecutadas fueron **no favorables**, que las correcciones se aplicaron y que falta una ratificación favorable; no usa un literal de readiness sin calificar.

### R2-02 — CRÍTICO: T009 se describía como "falta ratificación" cuando ya se había ejecutado

- **Ubicación**: `tasks.md` (T009) y `traceability.md` §15.
- **Problema**: decían "falta ratificación independiente del árbol corregido" mientras este informe ya existía con veredicto emitido. Confundía "ratificación ejecutada" con "ratificación favorable".
- **Corrección aplicada**: ambos registros citan este informe, el veredicto NO FAVORABLE de las rondas ejecutadas y distinguen explícitamente ambos estados.

### R2-03 — `research.md` desactualizado en idempotencia y alcance

- **Problema**: el hash canónico de R5 omitía `companion_names` (el contrato sí los incluye) y la tabla de decisiones abiertas no listaba D-20..D-23; R10 describía el scanner como decisión vigente.
- **Corrección aplicada**: el hash incluye `companion_names` con la misma regla del contrato; la tabla incorpora D-20..D-23 resueltas; R10 lleva nota de alcance post-MVP por D-20.

### R2-04 — Mapeo de estado público con reglas solapadas

- **Problema**: un pago `pending` con `review_required = true` podía mostrarse como `processing` o `under_review` según la implementación.
- **Corrección aplicada**: se fijó precedencia — `under_review` se evalúa primero — y se documentó el orden.

### R2-05 — Matriz de trazabilidad y alcance de T090

- **Problema**: filas de requisitos mezclaban tareas post-MVP sin aclararlo y T090 declaraba cubrir la Fase 6 sin depender de T080–T086.
- **Corrección aplicada**: nota explícita de que las filas con T060–T063 son del scanner post-MVP; T090 y T095 dependen de T080–T086.

### R2-06 — Cookie de sesión sin clave de firma definida

- **Problema**: se exigía una cookie firmada sin definir con qué clave, y la rotación invalidaba sesiones sin explicar el mecanismo.
- **Corrección aplicada**: la cookie se firma con HMAC-SHA256 usando una clave derivada de `ADMIN_CREDENTIAL_HASH` (HKDF-SHA256, `info` `admin-session`), sin variable secreta nueva; rotar la credencial invalida las sesiones.

### R2-07 — Versión de PostgreSQL no unificada

- **Problema**: `data-model.md` decía 14+ y `quickstart.md` fijaba 16.
- **Corrección aplicada**: `data-model.md` declara mínimo 14 y versión fijada 16 (`postgres:16-alpine`).

---

### Ronda 3 — críticos

- **R3-01 (gobernanza)**: la tabla de §8 de este informe omitía B-05 entre las condiciones de G-VENTA, contradiciendo `decisions.md` §5 y el informe final. Corregido: G-VENTA exige B-03, B-05 y B-06 cerrados.
- **R3-02 (ejecutabilidad)**: la Fase 6 (MVP) seguía condicionada a "US1–US5" en `tasks.md` y `plan.md`, incluyendo US3 (scanner post-MVP). Corregido: la Fase 6 depende de US1, US2 y US5; US3 no bloquea.

### Ronda 3 — advertencias corregidas

| # | Hallazgo | Corrección |
|---|---|---|
| R3-03 | `reveal_email=true` sin campo de respuesta definido y "detalle" inexistente | §7.9 devuelve `buyer_email` completo en el mismo listado con `reason` válido; `data-model.md` §7 y T100 alineados; códigos `MISSING_REASON`/`INVALID_REASON` agregados. |
| R3-04 | Auditoría de autenticación incompatible con `event_id`/`reason` NOT NULL | `event_audit_log.event_id` admite nulo para `admin.login`/`admin.logout`; `reason` usa `authentication`. |
| R3-05 | Orden mínimo omitía T064 (MVP) | Se explicitó: T064 en el MVP, scanner T060–T063 post-MVP. |
| R3-06 | FR-123 ambigua entre MVP y post-MVP | `decisions.md` D-20 la ubica en el módulo post-MVP; el MVP no expone esa ruta y responde `404` (R4-01). |
| R3-07 | `SOLD_OUT` vs `CAPACITY_EXCEEDED` sin precedencia | Regla agregada en `contracts.md` §1.3 y `data-model.md`. |
| R3-08 | T090/T095 sin T048 ni T057 | Ambas dependencias agregadas. |
| R3-09 | Cookie sin claims ni mecanismo de inactividad | Claims `sub`/`iat`/`exp`/`last` y reemisión definidos en `operations.md` §2.4. |
| R3-10 | Cabeceras con fechas viejas; informe final fechado antes de la ratificación que cita | Las 9 cabeceras registran "revisión T009: 2026-11-08"; el informe final indica fecha y actualización. |
| R3-11 | "Cuarta ronda" inexistente, snapshot de Git obsoleto, D-12 como "No aplica" | Referencia corregida, snapshot fechado y estado de D-12 alineado a la fuente única. |

### Ronda 4 — críticos

- **R4-01 (ejecutabilidad)**: FR-123 se había declarado MVP con `409`, pero la única tarea que lo implementa (T061) es post-MVP y T086 solo prevé `404`. Corregido: FR-123 vuelve al módulo post-MVP; en el MVP la ruta no existe (`404`) y `contracts.md` §6.2 lo declara.
- **R4-02 (gobernanza)**: el relato de las rondas decía "dos" mientras la tabla registraba tres. Corregido: en ese momento todos los documentos declararon **cuatro** rondas (R1..R4), todas no favorables, con sus hallazgos enumerados; las rondas posteriores elevaron el recuento hasta once.
- **R4-03 (gobernanza)**: `audit/T009-INDEPENDENT-REVIEW-REPORT.md` admitía la ratificación del propietario como sustituto de la revisión independiente. Corregido: G-PREP exige veredicto independiente favorable; la aprobación del propietario es una puerta separada.

### Ronda 4 — advertencias corregidas

| # | Hallazgo | Corrección |
|---|---|---|
| R4-04 | §8 de este informe no era literal respecto de `decisions.md` §5 | Tabla reescrita con G-OPS y G-VENTA literales (D-11, B-04 incluidos). |
| R4-05 | El informe final agrupaba B-08/D-06 como bloqueantes de venta | Movidos a "Grupo B2 — No bloquean la venta inicial" según `decisions.md` §5. |
| R4-06 | E-06 declaraba corregido "tres" cuando `plan.md` dice "dos" | Registro de trazabilidad alineado a `plan.md`. |
| R4-07 | La matriz FR-077..FR-085 (MVP) incluía T062, post-MVP | T062 retirada de esa fila. |
| R4-08 | `companion_names` sin semántica de ausencia | `data-model.md`: `NULL` si no se envía; longitud exacta si se envía. |
| R4-09 | Auditoría de login/logout ausente del contrato y de la aceptación de T023 | Agregada a §7.10 y a la aceptación de T023. |

### Ronda 5 — dos revisores frescos (2026-11-08)

Resultado: **NO FAVORABLE**. El revisor de gobernanza devolvió solo advertencias; el de ejecutabilidad devolvió 1 hallazgo crítico y advertencias. Se aplicaron estas correcciones:

| # | Hallazgo | Corrección |
|---|---|---|
| R5-01 | **Crítico (ejecutabilidad)**: la emisión tardía no verificaba referencia, importe y moneda contra el snapshot antes de emitir (FR-051, FR-054) | `data-model.md` §4.8 y §4.3, `contracts.md` §3.5 y T048: verificación obligatoria antes de emitir; inconsistencia → `422 PAYMENT_VERIFICATION_FAILED`, el pago sigue en revisión y solo `close_review` lo cierra. |
| R5-02 | Idempotencia de `issue_tickets` ambigua (`contracts.md:351`, `data-model.md:517`) | Repetir una acción aplicada responde `200` con `changed: false`, sin efecto adicional; `409 PAYMENT_STATE_CONFLICT` solo si el estado no admite la acción. |
| R5-03 | Cerrar la revisión no limpiaba `review_required` | `close_review` y el cierre automático fijan `review_required = false`, `review_resolved_at` y `review_resolution`. |
| R5-04 | `events.currency` era modificable por PATCH | Fija `ARS` en el MVP y excluida de `PATCH /v1/admin/events/{slug}` (`422 INVALID_EVENT_DATA`). |
| R5-05 | US6 (P3) contradecía la Fase 6 obligatoria del MVP | `spec.md` US6: el aislamiento y el listado con un evento activo son MVP; el marketplace y la operación simultánea quedan post-MVP. |
| R5-06 | El scanner aparecía en un criterio de salida y en la aceptación de rate limiting | `plan.md` y T054: rate limiting en compra, ticket y administración; el scanner queda fuera por D-20. |
| R5-07 | §9 enumeraba `R4-01..R4-05` y la tabla registra `R4-01..R4-09` | Corregido a `R4-01..R4-09`. |
| R5-08 | Citas a `decisions.md` §5.5, subsección inexistente | Sustituidas por §5 en el informe final y en este documento. |
| R5-09 | `data-model.md` y `decisions.md` sin cabecera de revisión T009 | Agregada "Revisión T009: 2026-11-08" en ambos. |
| R5-10 | Tamaño declarado de `specs/002-multi-evento/` desactualizado | La cifra exacta se retiró del informe final; se declara el recuento estable de 12 archivos y la verificación se hace sobre el árbol vigente. |
| R5-11 | T015 se declaraba bloqueada por D-01..D-09 que §6 marca "—" | Aclarado: son datos del evento que carga el propietario, no bloqueos de puerta. |
| R5-12 | E-11 describía D-12 como "recomendación pendiente" | Alineado a "fuera del MVP (no aprobada)". |
| R5-13 | Outbox `cancelled` sin fila en la tabla de reenvío | `409 EMAIL_CANCELLED` sin `force`; reencola con `force: true`. |
| R5-14 | La tabla de errores estaba partida por el párrafo de precedencia | Tabla completa y párrafo de precedencia al final. |

### Ronda 6 — dos revisores frescos (2026-11-08)

Resultado: **NO FAVORABLE**. 4 contradicciones críticas (R6-01..R6-04) y 18 advertencias (R6-05..R6-22). Correcciones aplicadas:

| # | Hallazgo | Corrección |
|---|---|---|
| R6-01 | **Crítico (gobernanza)**: `quickstart.md` §6 incluía el scanner post-MVP como criterio de salida y T095 dependía de ese §6, convirtiéndolo en requisito de venta | Scanner retirado de §6 y declarado post-MVP en una nota; `plan.md:181` y `quickstart.md` coinciden. |
| R6-02 | **Crítico (gobernanza)**: el informe final decía "Eliminación autorizada" mientras el mismo informe la marca pendiente | Corregido a "pendiente de autorización del propietario". |
| R6-03 | **Crítico (ejecutabilidad)**: US4 (panel del propietario, P1) no tenía tareas de UI salvo el listado de compradores | Nuevas T104–T108 (login y shell, configuración y venta, capacidad y métricas, revisiones y reenvío, auditoría y conciliación) y T109 (suite frontend); T090, T095 y la matriz actualizados. |
| R6-04 | **Crítico (gobernanza)**: se atribuía al propietario una decisión sobre `docs/` que no existe en ningún registro | Reescrito: `research.md` H-025 y T094 solo dejan constancia; no hay decisión del propietario. |
| R6-05 | El orden recomendado omitía la Fase 4/T064 | Agregada entre Fase 3 y Fase 6. |
| R6-06 | La estrategia de pruebas seguía incluyendo "escaneo" | Retirado de la fila de concurrencia. |
| R6-07 | El relato de R4-02 decía en presente "cuatro rondas" | Aclarado como estado histórico; desde la ronda 5 son cinco y desde la 6, seis. |
| R6-08 | US6 seguía rotulada solo P3 pese al aislamiento mínimo en MVP | Cabecera: "P3, evolución; aislamiento mínimo en el MVP". |
| R6-09 | La tabla de residuos negaba referencias a `docs/NN_*` que el propio informe contiene | Corregida la afirmación. |
| R6-10 | D-05 figuraba entre las "cerradas" | Reclasificada como fuera del MVP (no aprobada). |
| R6-11 | El resumen ejecutivo omitía D-16 y D-18 entre los bloqueos de venta | Agregadas. |
| R6-12 | La verificación de T009 omitía la Fase 4 en T090/T095 | Corregida a "fases 1–3, 4 (T064), 6 y 8". |
| R6-13 | `review_reason` es un único campo y no admite motivos combinados | Nuevo `payments.review_flags` (JSONB) para motivos secundarios; `review_reason` queda como principal. |
| R6-14 | Abrir una revisión no limpiaba `review_resolved_at`/`review_resolution` | El paso a `late_approved` y la apertura de revisión los limpian explícitamente. |
| R6-15 | El vencimiento decrementaba capacidad sin comprobar `rowcount` | `rowcount = 0` → rollback e incidente crítico, igual que §4.3. |
| R6-16 | La reserva atómica no validaba la ventana de venta (TOCTOU) | `sale_starts_at`/`sale_ends_at` incluidos en el `UPDATE` condicional; el rechazo usa `409 EVENT_NOT_ON_SALE` con `details.reason` `SALE_NOT_STARTED`/`SALE_ENDED`. |
| R6-17 | FR-110 prohibía duplicar correos entregados y el reenvío `force` lo hacía | FR-110 admite la excepción forzada del propietario, con motivo y auditoría. |
| R6-18 | `annotate` y `mark_refund_requested` no decían dónde se persisten | Persistidos como filas de `payment_events` con actor y motivo. |
| R6-19 | `email_outbox.status = 'cancelled'` no tenía productor | Definido: el worker (T040) lo fija cuando el pago expira o se rechaza antes del envío. |
| R6-20 | La matriz FR-013..FR-023 omitía T033 | Agregada. |
| R6-21 | T003, T017, T043, T056 y T081 sin criterio de aceptación | Agregados criterios verificables. |
| R6-22 | El filtro `q` permitía inferir emails por búsqueda parcial sin auditoría | Solo nombre (parcial, sin distinguir mayúsculas ni acentos) o email exacto; email exacto exige `reveal_email=true` y motivo, y se audita. |

### Ronda 7 — dos revisores frescos (2026-11-08)

Resultado: **NO FAVORABLE**. 9 contradicciones críticas (R7-01..R7-09) y 9 advertencias (R7-10..R7-18). Correcciones aplicadas:

| # | Hallazgo | Corrección |
|---|---|---|
| R7-01 | **Crítico (gobernanza)**: la afirmación "todos los hallazgos corregidos" era falsa por residuos del scanner en FR-060, `plan.md` y `quickstart.md` | FR-060 declara el scanner post-MVP; `plan.md` y `quickstart.md` alineados; `spec.md`, `decisions.md`, `plan.md`, `quickstart.md` y `tasks.md` coinciden. |
| R7-02 | **Crítico (gobernanza)**: G-VENTA (T095) dependía de T107/T108, encadenados a D-06/B-08, que §5 declara no bloqueantes | T107/T108 salen de las dependencias de T095 y se declaran no bloqueantes de la apertura; T108 deja de depender de T058. |
| R7-03 | **Crítico (gobernanza)**: la Fase 8 de `plan.md` y `traceability.md` no incluían T104–T109 | Fase 8 reescrita con T100–T109; fila US4 en la matriz de trazabilidad. |
| R7-04 | **Crítico (gobernanza) / R7-05 (ejecutabilidad)**: `email_outbox.cancelled` no tenía productor alcanzable y estaba mal atribuido a T040 | Estado `cancelled`, código `EMAIL_CANCELLED` y sus filas eliminados del modelo y del contrato. |
| R7-06 | **Crítico (ejecutabilidad)**: dos `issue_tickets` concurrentes podían incrementar `sold_quantity` dos veces | Bloqueo de fila (`FOR UPDATE`) + `UPDATE payments ... WHERE status = 'late_approved'` con `rowcount`; luego la capacidad; se agregó prueba concurrente a T048/T052. |
| R7-07 | **Crítico (ejecutabilidad)**: la reducción de capacidad exigía `409` sin código de error | Nuevo `409 CAPACITY_BELOW_COMMITTED` en §1.3, §7.2, T024, T106 y en el quickstart. |
| R7-08 | **Crítico (ejecutabilidad)**: `close_review` sobre un `late_approved` limpio dejaba la emisión indefinida | `issue_tickets` exige `review_required = true`; después de `close_review` responde `409 PAYMENT_STATE_CONFLICT`. |
| R7-09 | **Crítico (ejecutabilidad)**: T109 exigía `npm test` sin tarea que instalara el runner | T109 incluye instalar/configurar Vitest y el script `test` en `frontend/package.json`. |
| R7-10 | `review_flags` sin consumidor y cobro duplicado invisible | La rama de `DUPLICATE_CHARGE` acumula el flag; §3.6 y T107 lo exponen. |
| R7-11 | `q` sin semántica de nombre | Nombre parcial sin distinguir mayúsculas ni acentos; email exacto; T100 actualizado. |
| R7-12 | `version` no se incrementaba ni se devolvía | §7.2: `version = version + 1` en la misma transacción y devuelta en el `200`. |
| R7-13 | T064 podía liberar capacidad dos veces | `UPDATE tickets` condicional con `rowcount`; capacidad decrementada solo por `rowcount`. |
| R7-14 | La matriz no incluía T106–T109 | Fila US4 agregada. |
| R7-15 | T084 aceptaba la cláusula de scanner de FR-090, post-MVP | Aceptación limitada; el scanner queda fuera por D-20. |
| R7-16 | Idempotencia administrativa sin decisión | §10: sin `Idempotency-Key`; repetir devuelve `200 changed:false`. |
| R7-17 | "Evento activo" sin definición frente a `is_published` | Índice único parcial `ux_events_single_published` y `409 EVENT_ALREADY_PUBLISHED`; T080 falla cerrado. |
| R7-18 | Recuentos y rótulos desalineados en este informe y en `quickstart.md` | Corregidos los conteos de la ronda 6 y el rótulo US1–US5. |

### Ronda 8 — dos revisores frescos (2026-11-08)

Resultado: **NO FAVORABLE**. 2 contradicciones críticas (R8-01, R8-02) y 12 advertencias (R8-03..R8-14). Correcciones aplicadas:

| # | Hallazgo | Corrección |
|---|---|---|
| R8-01 | **Crítico**: `issue_tickets` seguía sin exigir `review_required = true` en `data-model.md` §4.8 y podía emitir después de `close_review` | Precondición y `UPDATE payments ... AND review_required` corregidos; prueba concurrente agregada a T048. |
| R8-02 | **Crítico**: la declaración "todos los hallazgos corregidos" no estaba respaldada por el árbol | Este informe ahora declara la ronda 8; el estado real es NO FAVORABLE y cada fila cita la corrección aplicada. |
| R8-03 | T095 → T109 → T107/T108 seguía encadenando G-VENTA a D-06/B-08 | T109 depende de T030, T031, T032, T046, T101 y T104–T106; las pruebas de T107/T108 quedan en sus tareas. |
| R8-04 | El quickstart no contenía `CAPACITY_BELOW_COMMITTED` | Agregado en el paso 4. |
| R8-05 | Conteos de las rondas 6 y 7 desalineados entre prosa y tabla | Prosa alineada a 4+18 y 9+9. |
| R8-06 | Se afirmaba una prueba concurrente de `issue_tickets` que no existía | Agregada a la aceptación de T048. |
| R8-07 | Residuos de alcance del scanner en NFR-004 y `plan.md` | NFR-004 y objetivos de performance marcados post-MVP; `ScannerService` etiquetado. |
| R8-08 | FR-090 no llevaba la nota post-MVP | Anotada explícitamente. |
| R8-09 | El informe final rotulaba condiciones de G-VENTA como "sobre G-OPS" | Rótulo corregido. |
| R8-10 | El reenvío sobre `sent` usaba `PAYMENT_STATE_CONFLICT` | Nuevo `409 EMAIL_ALREADY_SENT`. |
| R8-11 | FR-109 sin tarea en la matriz | T004 y T014 agregadas a FR-104..FR-112. |
| R8-12 | `details.reason` del rechazo de venta omitía `CLOSED` | Agregado en el modelo y en el contrato. |
| R8-13 | `review_resolution` sin consumidor | Expuesto en §3.6. |
| R8-14 | Idempotencia de `/sales` sin definir y `used` sin productor en el MVP | Repetición definida (`200 changed:false`); T103 aclara que en el MVP `used = 0`. |

### Ronda 9 — dos revisores frescos (2026-11-08)

Resultado: **NO FAVORABLE**. 8 contradicciones críticas (R9-01..R9-08) y 8 advertencias (R9-09..R9-16). Correcciones aplicadas:

| # | Hallazgo | Corrección |
|---|---|---|
| R9-01 | **Crítico**: `contracts.md:122` exigía el scanner "antes de producción", contra D-20 y FR-060 | Requisito inmediato limitado a compra y administración; scanner post-MVP. |
| R9-02 | **Crítico**: T109 decía cubrir T104–T108 y a la vez excluía T107/T108, que quedaban sin pruebas | T109 cubre T104–T106; T107 y T108 declaran sus pruebas propias. |
| R9-03 | **Crítico**: `issue_tickets` devolvía `200 changed:false` también tras `close_review`, contra el `409` del contrato | Algoritmo distingue ya emitido (`200`) de revisión cerrada sin emisión (`409 PAYMENT_STATE_CONFLICT`). |
| R9-04 | **Crítico**: FR-061 sin aceptación ejecutable (firma inválida, intento admin, evento incorrecto) | Entradas de seguridad definidas en T035/T054/T056; el escaneo de evento incorrecto queda en T063 (post-MVP). |
| R9-05 | **Crítico**: FR-113 no abría revisión con estado de proveedor desconocido | `review_required`, `review_reason = UNKNOWN_PROVIDER_STATUS` y `review_opened_at` en §3.3.1 y §4.3. |
| R9-06 | **Crítico**: FR-046/FR-082 exigían estados públicos que el contrato no exponía | §3.2 con `pending`, `rejected` y `error`; T046 actualizada. |
| R9-07 | **Crítico**: las revisiones por *mismatch* no persistían `review_opened_at` | Asignado en §4.3. |
| R9-08 | **Crítico**: el listado público seguía rotulado "Fase P3" contra el MVP | Rotulado como MVP (US6, T080). |
| R9-09 | `CAPACITY_UNAVAILABLE` no persistía tras el rollback | Se escribe en una transacción nueva antes de responder `409`. |
| R9-10 | T108 citaba `§7.8` (capacidad) en lugar de `§7.7` (auditoría) | Referencia corregida. |
| R9-11 | Búsqueda `q` "sin acentos" sin mecanismo | Normalización `lower(unaccent(...))` con extensión e índice declarados. |
| R9-12 | `SCANNER_SECRET` obligatorio en producción con scanner post-MVP | Marcado como requerido solo con el scanner habilitado. |
| R9-13 | §6.1 y las notas de alcance del scanner no eran explícitas | Nota de alcance en `contracts.md` §6, en `traceability.md` y en la matriz de `tasks.md`. |
| R9-14 | `traceability.md` afirmaba un cambio en `research.md` que no era literal | Redacción ajustada al contenido real. |
| R9-15 | `PROVIDER_REGRESSION` sin definir si abre revisión | Declarado explícitamente que no la abre. |
| R9-16 | El "Paso 1" del cierre se atribuía a `decisions.md` §5, que no lo enuncia | Reformulado como salvaguarda del propietario, no como puerta. |

### Ronda 10 — dos revisores frescos (2026-11-08)

Resultado: **NO FAVORABLE**. 8 contradicciones críticas (R10-01..R10-08) y 9 advertencias (R10-09..R10-17). Correcciones aplicadas:

| # | Hallazgo | Corrección |
|---|---|---|
| R10-01 | **Crítico**: B-03 tenía dos definiciones incompatibles en `decisions.md` | El seguimiento de decisiones del propietario dejó de usar el identificador B-03; B-03 queda solo para la verificación en PostgreSQL. |
| R10-02 | **Crítico**: T048 "bloqueada" por B-08/D-06 encadenaba T090/T095 a esas decisiones | T048 no está bloqueada; solo dos acciones quedan condicionadas y el resto es requisito de apertura. |
| R10-03 | **Crítico**: el escaneo de evento incorrecto se asignaba a T056, que no lo cubre | Aceptación agregada a T063 y T063 incorporada a FR-059..FR-061. |
| R10-04 | **Crítico**: `unaccent` sin esquema ni tarea, atribuido a B-05 | Paso 5b en `data-model.md` §6 con extensión, wrapper `IMMUTABLE` e índice; T014 lo verifica. |
| R10-05 | **Crítico**: faltaban transiciones de `late_approved` con devolución parcial, mediación y contracargo | Filas agregadas en §3.3.2. |
| R10-06 | **Crítico**: `issue_tickets` podía cerrar una revisión de cobro duplicado | Rechazo `409 REVIEW_POLICY_PENDING` cuando hay `DUPLICATE_CHARGE`; cubierto por T048 y T053. |
| R10-07 | **Crítico**: el estado público `error` no tenía productor | Derivado de `payment_events.result = 'error'` y verificado en T046. |
| R10-08 | **Crítico**: los estados post-aprobación no abrían revisión ni fijaban `review_opened_at` | SQL explícito en las filas de §3.3.2. |
| R10-09 | `used` sin productor en `/capacity` | Campo `used_quantity` con valor 0 en el MVP (D-23). |
| R10-10 | Violación concurrente de capacidad sin mapeo al `409` | Declarado en `contracts.md` §7.8 y en T106. |
| R10-11 | T106 citaba §7.6, de promociones inexistentes | Referencias acotadas a §7.5, §7.7 y §7.8. |
| R10-12 | T107/T108 prometían pruebas antes de que existiera el runner | Ejecución diferida hasta T109, sin bloqueo mutuo. |
| R10-13 | `RESERVATION_TTL_MINUTES` citada en `operations.md` sin aceptación en T018 | Agregada a la aceptación de T018. |
| R10-14 | IP completa en el log de seguridad contra FR-105 | Truncada a /24. |
| R10-15 | Nota de la matriz demasiado amplia y fila huérfana | Nota acotada a las partes de escaneo y fila fusionada en la tabla. |
| R10-16 | `plan.md` omitía SC-009 entre los escenarios post-MVP | Agregado. |
| R10-17 | Redacciones de las rondas 8 y 9 no literales (dependencias de T109, nota del scanner) | Ajustadas al contenido real. |

### Ronda 11 — dos revisores frescos (2026-11-08)

Resultado: **NO FAVORABLE**. 9 contradicciones críticas (R11-01..R11-09) y 11 advertencias (R11-10..R11-20). Correcciones aplicadas:

| # | Hallazgo | Corrección |
|---|---|---|
| R11-01 | **Crítico**: FR-116 exige revisión en devoluciones y §3.3.2 decía "no abre revisión" | Devolución parcial y total abren revisión con motivo y `review_opened_at`; §4.5 alineado. |
| R11-02 | **Crítico**: FR-055 exige marcar revisión ante regresión del proveedor y el modelo lo prohibía | La regresión marca `review_required` con `PROVIDER_REGRESSION`. |
| R11-03 | **Crítico**: el estado público `error` se derivaba de una columna inexistente | Derivado de `webhook_events.result = 'error'` con `external_reference`, y precedencia `under_review` → `error` → resto. |
| R11-04 | **Crítico**: B-03 se citaba en G-VENTA sin ficha, responsable ni criterio | Ficha B-03 agregada; el seguimiento de decisiones del propietario ya no usa ese identificador. |
| R11-05 | **Crítico**: `REVIEW_POLICY_PENDING` significaba dos cosas | Nuevo `409 DUPLICATE_CHARGE_UNRESOLVED` para el cobro duplicado; `REVIEW_POLICY_PENDING` queda solo para decisiones pendientes. |
| R11-06 | **Crítico**: el índice `unaccent` apuntaba a `events.name`, no a `payments.buyer_name` | Índices de expresión y GIN `gin_trgm_ops` sobre `buyer_name`/`buyer_lastname`; extensiones `unaccent` y `pg_trgm` en §6. |
| R11-07 | **Crítico**: `refunded_amount`, `refunded_at` y `charged_back_at` no se asignaban en ninguna transición | Asignados en las filas correspondientes de §3.3.2. |
| R11-08 | **Crítico**: pares (desde, hacia) no listados quedaban sin efecto definido | Fila por defecto: sin cambio de estado, `payment_events`, alerta y revisión `UNMAPPED_TRANSITION`. |
| R11-09 | **Crítico**: `issue_tickets` exigía verificación de snapshot sin fuente en tiempo administrativo | La verificación se decide por `review_reason`/`review_flags` (`*_MISMATCH` → `422`). |
| R11-10 | Reabrir una revisión no limpiaba `review_resolved_at`/`review_resolution` | Limpieza explícita en todas las filas que abren revisión. |
| R11-11 | `review_reason` se escribía con `review_required = false` | Corregido junto con R11-01. |
| R11-12 | `rejected` era un estado sin productor | Documentado como legado; el MVP nunca lo produce y T046 prueba el mapeo con una fila legada. |
| R11-13 | `ux_events_single_published` no especificaba la expresión indexada | Expresión `((true)) WHERE is_published` explicitada. |
| R11-14 | `MISSING_REASON`/`INVALID_REASON` solo cubrían §7.9 | Ampliados a `PATCH`, acciones de revisión y cancelación de tickets. |
| R11-15 | `annotate` prometía idempotencia | Declarado que agrega una nota por llamada; la idempotencia aplica a las demás acciones. |
| R11-16 | La búsqueda parcial no podía usar un índice btree de expresión | `pg_trgm` con GIN agregado. |
| R11-17 | §4.2 asumía "el mismo snapshot" en READ COMMITTED | Semántica de lectura explícita, sin suponer snapshot único. |
| R11-18 | El snippet de T064 no escribía `cancellation_reason` | Agregado junto con `cancelled_at`. |
| R11-19 | "T048 completa" como dependencia no estaba definida | T090 y T095 dependen del subconjunto no condicionado, explícito. |
| R11-20 | Se señaló que T025 aparecía antes de T024 | **No era un defecto**: T024 depende de T025, así que T025 debe aparecer antes. Se mantiene y se documenta. |

### Ronda 12 — dos revisores frescos (2026-11-13)

Resultado: **NO FAVORABLE**. Lente de gobernanza: 2 contradicciones críticas (R12-01, R12-02) y 5 advertencias (R12-03..R12-07). Lente de ejecutabilidad: 4 contradicciones críticas (R12-08..R12-11) y 10 advertencias (R12-12..R12-21). Correcciones aplicadas:

| # | Hallazgo | Corrección |
|---|---|---|
| R12-01 | **Crítico**: FR-115 mandaba `late_approved` para un segundo cobro sobre una compra con tickets, contra §3.3.2 e invariante 7 | FR-115 separa ambos casos: sin tickets → `late_approved`; con tickets → sin cambio de estado, revisión `DUPLICATE_CHARGE`, alerta y cero emisiones. |
| R12-02 | **Crítico**: el "arreglo" R11-20 invirtió el orden correcto de T024/T025 | Restaurado T025 antes de T024; R11-20 registrado como falso positivo. |
| R12-03 | `research.md` citaba `unit_price_snapshot` inexistente | Afirmación corregida a `payments.unit_price`. |
| R12-04 | El informe final sobreafirmaba sobre `ticket_kind` | Acotado a los lugares donde realmente aparece. |
| R12-05 | B-06 y B-07 sin fila **Responsable** | Agregada en `decisions.md` §4. |
| R12-06 | D-07, D-08, D-09, D-14, D-16 y D-17 sin "comportamiento seguro" declarado | Checklist ajustado para afirmar solo lo que las fichas declaran. |
| R12-07 | `payment_event` singular en `data-model.md` | Cambiado a `payment_events`. |
| R12-08 | **Crítico**: `annotate` era idempotente en §3.5 y no idempotente en `contracts.md` §3.5 | §3.5 limita la idempotencia a las acciones con transición; `annotate` inserta una fila por llamada. |
| R12-09 | **Crítico**: `late_approved` → `refunded` no registraba importe ni fecha | Fila con `refunded_amount = amount`, `refunded_at = now()` y `LATE_REFUNDED`. |
| R12-10 | **Crítico**: `in_mediation` → `approved` creaba un pago aprobado sin tickets e irresoluble | Restringido a pagos convertidos con tickets; desde `late_approved` se mantiene `late_approved` con revisión. |
| R12-11 | **Crítico**: el "subconjunto no condicionado" de T048 no era ejecutable en T090/T095/T107 | T048 declara alcance MVP y condicionado; T090/T095/T107 dependen del alcance MVP y la UI condicionada sale de T090. |
| R12-12 | `provider_status`/`approved_at` no se escribían en todas las transiciones | Agregados en `late_approved` e `issue_tickets`. |
| R12-13 | Reaperturas de revisión no usaban `COALESCE` ni limpiaban resolución | Aplicado en verificación fallida, estado desconocido y par no listado. |
| R12-14 | Par no listado sin `UPDATE` explícito ni forma de `review_flags` | `UPDATE` explícito con `{"from": ..., "to": ...}` acumulado. |
| R12-15 | Idempotencia de `mark_refund_requested` sin mecanismo | Marca `REFUND_REQUESTED` en `payment_events` consultada bajo lock. |
| R12-16 | Campos escritos sin consumidor (`refunded_at`, `charged_back_at`, `review_resolved_at`, `cancellation_reason`) | Expuestos en §3.6 y en la respuesta de cancelación. |
| R12-17 | Derivación de `error` sin timestamps exactos | Fijada a `received_at` del último evento y ausencia de `ok` posterior. |
| R12-18 | Aceptación de T014 omitía `pg_trgm` y el segundo índice | Nombra ambas extensiones y ambos índices GIN. |
| R12-19 | Criterios de salida no cubrían D-21/D-22 | Ítem 15 en `plan.md` y tres viñetas en `quickstart.md` §6. |
| R12-20 | Ajuste de capacidad sin receta de lock/`rowcount` | `UPDATE ... WHERE version = :if_match AND :nueva >= reserved + sold` con mapeo a `409`. |
| R12-21 | `UNAUTHORIZED`/`FORBIDDEN` sin respuesta por grupo administrativo | Regla explícita en §7: 401 sin sesión válida, 403 para sesión de scanner. |

### Ronda 13 — dos revisores frescos (2026-11-13)

Resultado: **NO FAVORABLE**. Lente de gobernanza: 3 contradicciones críticas (R13-01..R13-03) y 2 advertencias (R13-04, R13-05). Lente de ejecutabilidad: 4 contradicciones críticas propias (R13-06..R13-09) y 7 advertencias (R13-10..R13-16); la segunda lente confirmó además R13-01 y R13-03. Correcciones aplicadas:

| # | Hallazgo | Corrección |
|---|---|---|
| R13-01 | **Crítico**: el criterio de salida 15 exigía el panel de revisión, pero T107 —su única tarea— quedaba fuera de G-VENTA | T107 declara alcance MVP (listado, `annotate`, `close_review`, reenvío) y entra en T095 y T109; solo sus acciones condicionadas quedan fuera. |
| R13-02 | **Crítico**: las viñetas nuevas de `quickstart.md` §6 citaban tareas y FR equivocados | Corregidas a T100/T101, T107 alcance MVP y FR-129/T102. |
| R13-03 | **Crítico**: `research.md:253` seguía diciendo `unit_price_snapshot` | Corregido a `payments.unit_price`; la fila del informe se vuelve literal. |
| R13-04 | `quickstart.md:8` decía "secciones 1–3" para G-PREP | Corregido a "secciones 1–2". |
| R13-05 | T107/T108 sin dependencia de T109 y con pruebas huérfanas | T109 cubre T107 alcance MVP y depende de él; T108 sigue fuera por automatización. |
| R13-06 | **Crítico**: la derivación de `error` usaba `provider_status_at` inexistente y `result='ok'` fuera de enum | Reescrita con el último `webhook_events.result='error'` y ausencia de `payment_events` posterior. |
| R13-07 | **Crítico**: `review_flags` mezclaba strings y objetos | Esquema único de objetos `{"code": ...}` (con `from`/`to` en `UNMAPPED_TRANSITION`) y `issue_tickets` normaliza `review_reason` a la misma forma. |
| R13-08 | **Crítico**: §3.3.2 no asignaba `provider_status` ni timestamps de forma uniforme | Regla global por fila; `approved → refunded`, `in_mediation → approved` y cobro duplicado completados. |
| R13-09 | **Crítico**: T017 usaba `{code, message}` contra el envelope `{error, code, details?}` | T017 alineado al contrato. |
| R13-10 | T109 no explicitaba el alcance MVP de T107 | Agregado en su aceptación. |
| R13-11 | T033 omitía `SOLD_OUT`, `EVENT_NOT_ON_SALE` y su precedencia | Agregados con la precedencia del contrato. |
| R13-12 | T018 no verificaba FR-125 | Aceptación exige credenciales productivas y rechazo de sandbox en `production`. |
| R13-13 | El marcador de devolución de `mark_refund_requested` no tenía código | `REFUND_REQUESTED` / `REFUND_DETECTED` definidos con la consulta. |
| R13-14 | `review_resolution` sin enum cerrado y `close_review` repetido ambiguo | Valores `ISSUED`/`CLOSED`/`LATE_REFUNDED`, CHECK y matriz de repetición. |
| R13-15 | Faltaba caso de prueba de precedencia `under_review` | Caso obligatorio `late_approved` → `in_mediation` → `under_review`. |
| R13-16 | `used_quantity = 0` sin prueba que lo fije | Aceptación de T103 exige la prueba del `0`. |

### Ronda 14 — dos revisores frescos (2026-11-13)

Resultado: **NO FAVORABLE**. 10 contradicciones críticas (R14-01..R14-10) y 13 advertencias (R14-11..R14-23). 12 advertencias corregidas; R14-11 queda pendiente de una aclaración del propietario sobre el texto de G-PREP.

| # | Hallazgo | Corrección |
|---|---|---|
| R14-01 | **Crítico**: §4.3 seguía escribiendo `review_flags` como strings | SQL del cobro duplicado en objetos `{"code": ...}`. |
| R14-02 | **Crítico**: el resumen de la ronda 13 no coincidía con su tabla | Recuento y rangos corregidos: 7 críticas y 9 advertencias. |
| R14-03 | **Crítico**: los rangos de la ronda 12 no coincidían con su tabla | Recuento 6/15 con rangos exactos. |
| R14-04 | **Crítico**: la precedencia pública usaba `confirmed` y `charged_back`, inexistentes en la tabla | Orden alineado a `approved`/`refunded` y caso de prueba corregido. |
| R14-05 | **Crítico**: `plan.md` y `quickstart.md` omitían reenvío y T107 en el panel MVP | Agregados con T107 alcance MVP. |
| R14-06 | **Crítico**: `error` comparaba contra `received_at`, no contra el último intento | Usa `last_attempt_at`. |
| R14-07 | **Crítico**: las transiciones desde `late_approved` no limpiaban la resolución | `review_resolved_at`/`review_resolution = NULL` en ambas filas. |
| R14-08 | **Crítico**: T064 podía cancelar un ticket de otro pago y decrementar el evento equivocado | `payment_id` en el `WHERE` y `:e` derivado del ticket; prueba de `404`. |
| R14-09 | **Crítico**: `close_review` se contradecía entre modelo y contrato | Precondición unificada con `409 DUPLICATE_CHARGE_UNRESOLVED`. |
| R14-10 | **Crítico**: la verificación fallida no actualizaba `provider_status` | Excepción explícita en la regla global. |
| R14-11 | **Abierta**: el texto de G-PREP admite leer que exige aprobación del propietario | Requiere aclaración del propietario; registrada en §7 y §8. |
| R14-12 | `quickstart.md` omitía T005 en el alcance de G-PREP | Agregado. |
| R14-13 | CHECK de `review_resolution` sin aceptación en tareas | Agregado a T014. |
| R14-14 | Tipo de `payments.status` sin aceptación en T014 | Agregado a T014. |
| R14-15 | Índice único parcial sin aceptación en T014 | Agregado a T014. |
| R14-16 | 401/403 ambiguo en quickstart y T023 | Fijado 403 para credencial de scanner en §7. |
| R14-17 | T108 usaba el runner de T109 sin declararlo | Dependencia agregada. |
| R14-18 | T033 no enumeraba todos los códigos | Agregados. |
| R14-19 | T017 no normalizaba errores de FastAPI | Agregado. |
| R14-20 | T014 no exigía los dos índices GIN explícitos | Expresiones exactas agregadas. |
| R14-21 | `tickets.event_id = payments.event_id` sin prueba | Agregada a T037. |
| R14-22 | `review_reason` sin CHECK de valores | `ck_payments_review_reason_valid` agregado. |
| R14-23 | `issue_tickets` no exigía `reason` | `400 MISSING_REASON` agregado en §4.8, alineado con `contracts.md` §1.3. |

### Ronda 15 — dos revisores frescos (2026-11-13)

Resultado: **NO FAVORABLE**. Lente de gobernanza: 5 contradicciones críticas (R15-01..R15-05) y 4 advertencias (R15-06..R15-09). Lente de ejecutabilidad: 5 críticas nuevas (R15-10, R15-12..R15-15) y 6 advertencias (R15-11, R15-16..R15-19); el listado de advertencias de esa lente llegó truncado y solo se registran las identificadas con evidencia. 18 corregidas; R15-10 queda pendiente de decisión del propietario.

| # | Hallazgo | Corrección |
|---|---|---|
| R15-01 | **Crítico**: los cinco documentos afirmaban que "todos" los hallazgos R14 estaban corregidos, con R14-11 abierta | "Todos salvo R14-11" en `T009-FINAL-RATIFICATION.md` §9, informe final §13/§9, `tasks.md` T009, `traceability.md` §15 y el informe de revisión dual. |
| R15-02 | **Crítico**: §8 negaba que la aprobación del propietario fuera condición de G-PREP, contra `decisions.md` §5 | Fila 1 de §8 condicionada a la aclaración R14-11: no se cuenta como cumplida ni se omite. |
| R15-03 | **Crítico**: cabeceras fechadas 2026-11-08 con rondas 12–15 fechadas 2026-11-13 | Fechas actualizadas en ambos informes. |
| R15-04 | **Crítico**: `UNMAPPED_TRANSITION` insertaba un objeto sin `code`, violando el esquema de `review_flags` | SQL con `'code', 'UNMAPPED_TRANSITION'`. |
| R15-05 | **Crítico**: `external_reference` (VARCHAR) se comparaba con `payments.id` (UUID) | `external_reference = payments.id::text` y exclusión de `NULL`. |
| R15-06 | `T009-FINAL-RATIFICATION.md` describía R11-20 con la dependencia invertida | Redacción corregida: T024 depende de T025, por eso T025 va primero. |
| R15-07 | El informe final citaba el informe de revisión dual como fuente del estado corregido | Cita primaria a este informe; el dual queda como revisión inicial. |
| R15-08 | T107 declaraba "Bloqueada por" aunque su alcance MVP abre la venta | Reescrito como "Alcance condicionado", igual que T048. |
| R15-09 | `contracts.md` §3.6 no definía el esquema de `review_flags` | Ejemplo con `code` obligatorio y claves adicionales. |
| R15-10 | **Abierta**: D-20 (scanner post-MVP) choca con `constitution.md` (validación de uso único antes de producción) sin enmienda | Requiere enmienda constitucional o restituir la validación como condición de G-VENTA; decisión del propietario, registrada en §7. |
| R15-11 | `quickstart.md:245` citaba T105 como parte del panel de revisión MVP | Cita corregida a T104/T107/T109. |
| R15-12 | **Crítico**: `mark_refund_requested` y `close_review` exigían precondición antes de evaluar la rama idempotente | Rama idempotente primero, luego precondición, en `data-model.md` §4.8 y `contracts.md` §3.5. |
| R15-13 | **Crítico**: `issue_tickets` devolvía `422 MISSING_REASON` contra el `400` del contrato | Unificado en `400 MISSING_REASON`. |
| R15-14 | **Crítico**: no existía marca que resolviera un `DUPLICATE_CHARGE`, y `close_review` lo exigía cerrado | `DUPLICATE_CHARGE_RESOLVED` insertado por el webhook de devolución; condición de cierre y pruebas en T048. |
| R15-15 | **Crítico**: §4.3 hacía `COMMIT` de la verificación fallida antes de comprobar `expires_at` | Vencimiento evaluado antes de la verificación, dentro de la misma transacción. |
| R15-16 | `PROVIDER_REGRESSION` no limpiaba `review_resolved_at`/`review_resolution` | Ambos a `NULL` en la fila de §3.3.2. |
| R15-17 | Devoluciones parciales sobrescribían `refunded_amount` | Acumulativo (`refunded_amount + :provider_refunded_amount`). |
| R15-18 | `issue_tickets` no seleccionaba `event_id`/`quantity` aunque usaba `:e`/`:q` | Agregados al `SELECT ... FOR UPDATE` con su origen explícito. |
| R15-19 | El log de firma inválida no tenía formato ni retención | Sink estructurado con campos y remisión a `operations.md` §6. |

---

## 6. Verificación por área (estado tras las correcciones)

| Área | Estado | Evidencia |
|---|---|---|
| D-11 y B-04 aprobadas | **Correcto** | `decisions.md` fichas y §6; `spec.md` §13/§15; `plan.md`, `data-model.md`, `contracts.md`, `tasks.md`, `traceability.md` §14, `operations.md`, `checklists/requirements.md`, informe final. |
| Modelo de capacidad (B-04) | **Correcto** | Disponibilidad `capacity - reserved_quantity - sold_quantity`; aprobar convierte reserva en venta y no libera capacidad. Verificación técnica sigue en B-03. |
| Autenticación administrativa (D-11) | **Correcto** | Credencial única, hash Argon2id/bcrypt ≥12, cookie firmada `HttpOnly`/`Secure`/`SameSite=Strict`, expiración, auditoría con actor y motivo, sin tablas de usuarios ni sesiones (R2-06 corregido). |
| Alcance MVP y scanner post-MVP (D-20) | **Correcto en alcance; pendiente R15-10** | `spec.md`, `plan.md`, `research.md` (R2-03), `tasks.md`, `operations.md`, `decisions.md`; ninguna tarea, fase ni criterio de salida del MVP depende de T060–T063. La relación con la exigencia constitucional de validación de uso único queda a decisión del propietario (§7). |
| Listado de compradores (D-21) | **Correcto** | FR-127/FR-128, `contracts.md` §7.9, `data-model.md` §7, T100/T101 dentro de G-IMPL, T090 y T095. |
| Nombres de acompañantes (D-22) | **Correcto** | `payments.companion_names`, `tickets.companion_name`, contrato, T102 e idempotencia alineada (R2-03). |
| Ausencia de registro manual de ingresos (D-23) | **Correcto** | Sin endpoint ni tarea de check-in; `used` derivada (FR-130). |
| Contratos API y modelo de datos | **Correcto** | `unpublish` alineado con la restricción, tabla canónica de errores completa, regla única de inferencia de evento, precedencia de estado público fijada (R2-04). |
| Trazabilidad y validación final | **Correcto** | Matriz con nota de alcance (R2-05); T090 y T095 cubren fases 1–3, 4 (T064), 6 y 8. |
| Máquina de estados e idempotencia administrativa | **Correcto tras R12** | Cada fila de §3.3.2 asigna estado, marcas de tiempo y revisión; `DUPLICATE_CHARGE` sobre compra con tickets no cambia de estado (R12-01); `annotate` declarado no idempotente (R12-08); devolución y mediación tardías registran importe y no crean pagos aprobados sin tickets (R12-09, R12-10). |
| G-PREP y G-IMPL | **No cumplidas** | G-PREP exige revisión independiente favorable; las quince rondas fueron no favorables. G-IMPL exige G-PREP + B-01. |

---

## 7. Qué falta para que G-PREP pueda cumplirse

1. Ejecutar una nueva ratificación independiente sobre el árbol corregido, con el mismo pliego y revisores frescos.
2. Registrar el resultado en `tasks.md` T009 y en `traceability.md` §15 **solo si** el veredicto es favorable.
3. Aprobación del propietario sobre el conjunto documental y el resultado de la ratificación. Su relación con G-PREP queda sujeta a la aclaración R14-11.

**Aclaración pendiente (R14-11)**: `decisions.md` §5 describe G-PREP como revisión de la "documentación aprobada", lo que puede leerse como si exigiera aprobación del propietario. Este informe la trata como salvaguarda separada; la ambigüedad debe resolverla el propietario, no el agente.

**Decisión pendiente (R15-10)**: D-20 deja la validación de uso único (escaneo) fuera del MVP y después de la venta, mientras `constitution.md` exige que el flujo completo, incluida la validación de uso único, esté resuelto antes de operar en producción. Las dos salidas posibles son una enmienda constitucional del propietario que autorice el orden de D-20, o restituir la validación como condición de G-VENTA. Ninguna se aplicó unilateralmente.

Mientras eso no ocurra, **G-PREP no se considera cumplida** y este informe no habilita nada.

---

## 8. Autorización humana que seguiría siendo necesaria

Aun con G-PREP cumplida, la implementación **no** queda autorizada por esta revisión. El orden y las condiciones son los de `decisions.md` §5, sin recomposición:

| Paso | Autorización | Fuente |
|---|---|---|
| 1 | Aprobación del propietario sobre el conjunto documental corregido y sobre el resultado de la ratificación. Su relación con G-PREP depende de la aclaración R14-11: este informe no la cuenta como condición cumplida ni la omite. | `decisions.md` §5; `checklists/requirements.md` |
| 2 | Cierre de B-05 (una sola cabeza de Alembic y tipo de `payments.status`) y de B-06 (procedimiento de custodia y rotación) antes de las partes afectadas | `decisions.md` §6; T004, T006, T023 |
| 3 | Habilitación explícita de G-IMPL (G-PREP + B-01) | `decisions.md` §5 |
| 4 | G-OPS: G-IMPL, B-02 y B-07 cerrados, D-14 y D-15 decididas | `decisions.md` §5 |
| 5 | G-VENTA: G-OPS; D-01..D-04, D-11 y D-18 decididas (D-11 ya lo está); D-16 y D-19 decididas o aceptadas; B-03, B-04, B-05 y B-06 cerrados (B-04 ya lo está); criterios de salida de `plan.md` verificados con evidencia; go/no-go del propietario (T095) | `decisions.md` §5 |

Ningún agente puede cumplir los pasos 1, 3 y 5: son del propietario.

---

## 9. Declaración final

- Las quince rondas de ratificación ejecutadas fueron **no favorables**; este informe no declara la SDD lista para implementación, migraciones, despliegue ni venta.
- Todos los hallazgos corregidos corresponden a C-01..C-04, O-01..O-19, R2-01..R2-07, R3-01..R3-11, R4-01..R4-09, R5-01..R5-14, R6-01..R6-22, R7-01..R7-18, R8-01..R8-14, R9-01..R9-16, R10-01..R10-17, R11-01..R11-20, R12-01..R12-21, R13-01..R13-16, R14-01..R14-10, R14-12..R14-23 y R15-01..R15-09, R15-11..R15-19. Quedan abiertos R14-11 (aclaración del propietario sobre G-PREP) y R15-10 (enmienda constitucional o restitución de la validación de uso único).
- No se tomaron decisiones comerciales nuevas ni se marcó como aprobada ninguna decisión pendiente.
- La ratificación favorable sigue pendiente y es condición de G-PREP.
