# Informe final de preparación documental

**Proyecto**: Festival Wachín MultiEvento
**Rama**: `feature/multi-evento`
**Fecha**: 2026-11-06 (actualizado 2026-11-13 tras las rondas de ratificación)
**Alcance**: consolidación y cierre de la documentación SDD de `specs/002-multi-evento/`, contraste con el código existente y veredicto de preparación.
**Naturaleza de este informe**: evaluación derivada. No es fuente de verdad y no reemplaza a la constitución ni a la SDD. No aprueba decisiones del propietario.

---

## 1. Resumen ejecutivo

La documentación de `specs/002-multi-evento/` quedó **consolidada y contrastada con el código**. Esta ronda cerró las contradicciones que la auditoría previa marcó como riesgo de implementación, registró las decisiones D-20..D-23 y las aprobaciones D-11 y B-04, y alineó requisitos, modelo, contratos, plan, tareas y trazabilidad. La revisión independiente T009 está registrada en `audit/T009-INDEPENDENT-REVIEW-REPORT.md` y las quince rondas de ratificación posteriores en `audit/T009-FINAL-RATIFICATION.md`, todas no favorables, con sus hallazgos corregidos salvo R14-11 (pendiente de aclaración del propietario).

Lo que **no** está resuelto, y no puede resolverlo un agente:

- Las decisiones comerciales y operativas que bloquean la **venta real** (fechas, capacidad, precio, horario, cuenta de Mercado Pago, proveedor de email, retención, medios de pago y su TTL, expiración del token de acceso: D-16 y D-18).
- Los bloqueantes que afectan **partes de la implementación**: rotación de credenciales filtradas (B-02), verificación concurrente en PostgreSQL (B-03), cabeza de Alembic y tipo de `payments.status` (B-05), y la confirmación del propietario del procedimiento de custodia y rotación de la credencial administrativa (B-06).
- La eliminación de los 13 archivos vacíos (`docs/` y `.ai/workflow.md`), que requiere autorización del propietario.
- El código actual **no implementa** la SDD 002: implementa el flujo de evento único de 001 y contiene defectos de sobreventa, duplicación de tickets, exposición de PII y secretos embebidos.

**Veredicto**: ver §10.

---

## 2. Método y límites

| Aspecto | Detalle |
|---|---|
| Jerarquía aplicada | `constitution.md` v1.1.0 > `.ai/agent-rules.md` > `spec.md` > plan/data-model > tareas > código. |
| Fuente única de bloqueos | `specs/002-multi-evento/decisions.md` §5. |
| Modo de trabajo | Solo lectura sobre código, migraciones, base de datos y proyecto original. Sin despliegues, sin instalaciones, sin comandos destructivos. |
| Respaldo | `C:\Users\diego\AppData\Local\Temp\opencode\festival-docs-backup-20261106` (42 archivos: `.ai/`, `docs/`, `specs/002-multi-evento/`, `audit/`, `AGENTS.md`, `CLAUDE.md`, `constitution.md`). |
| Límite de verificación | No se ejecutaron pruebas, migraciones, builds ni consultas a base de datos. El contraste con el código es estático (lectura de fuentes). |

---

## 3. Inventario y acciones documentales

### 3.1 Conjunto auditado

88 documentos (722.601 bytes) según `audit/DOCUMENTATION_AUDIT.md`. Clasificación original: CONSERVAR 57, ACTUALIZAR 6, CONSOLIDAR 4, ARCHIVAR 8, POSIBLE ELIMINACIÓN 13.

Estado actual de `specs/002-multi-evento/`: 12 archivos (recuento verificado el 2026-11-08; el tamaño en bytes no se declara porque cambia con cada corrección).

### 3.2 Acciones ejecutadas en esta ronda

| Archivo | Acción | Motivo |
|---|---|---|
| `audit/DOCUMENTATION_AUDIT.md` | Creado | Inventario, contradicciones C-01..C-11, duplicaciones, riesgos R-01..R-10, clasificación. |
| `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md` | Creado | Este informe. |
| `.ai/architecture.md` | Reescrito como resumen derivado | Cierra C-07; declara `plan.md` + `data-model.md` como canónicos y este archivo como no autoritativo. |
| `.ai/agents/backend.md` | Corregido | C-09: elimina `reserved_quantity` como fuente única de capacidad; remite a `data-model.md` §4.2–§4.3. Aclara que el backend aplica reglas pero la SDD es la fuente de requisitos. |
| `.ai/agents/infrastructure.md` | Reducido a puntero | Elimina duplicación con `.ai/agents/infra.md`. |
| `CLAUDE.md` | Reducido a puntero | Cierra C-02: un solo punto de entrada (`AGENTS.md`) y sin asignación fija de rol. |
| `specs/002-multi-evento/research.md` | Corregido R7 | Cierra C-01: sin `ticket_kind` ni entradas bonificadas; el esquema vigente usa `payments.unit_price` y `payments.companion_names`. |
| `specs/002-multi-evento/decisions.md` | Ampliado | D-20..D-23, tercera ronda fechada, §5 condicionado por D-20, matriz §6 actualizada. |
| `specs/002-multi-evento/spec.md` | Ampliado | US3 pasa a P3 post-MVP; FR-127..FR-130 en §6.12; tabla de decisiones §13; estado §15. |
| `specs/002-multi-evento/data-model.md` | Ampliado | `tickets.companion_name`; consulta de compradores en §7. |
| `specs/002-multi-evento/contracts/contracts.md` | Ampliado | `companion_names` en §3.1; `companion_name` en §5.1; nuevo §7.9 compradores. |
| `specs/002-multi-evento/tasks.md` | Ampliado | Fase 4 (scanner) marcada post-MVP; T100..T103. |
| `specs/002-multi-evento/plan.md` | Ampliado | Componente `BuyerDirectoryService`; Fase 8; criterio de salida 10 condicionado; prueba de panel. |
| `specs/002-multi-evento/traceability.md` | Ampliado | §13 con la corrección del 2026-11-06. |
| `specs/002-multi-evento/checklists/requirements.md` | Ampliado | Ítems de compradores y alcance del scanner. |
| `specs/002-multi-evento/operations.md` | Ampliado | Cierra C-08: `.specify/feature.json` es local y no versionado. |

### 3.3 Estado de las contradicciones C-01..C-11

| ID | Tema | Estado |
|---|---|---|
| C-01 | `ticket_kind` en `research.md` | **Cerrada**. `research.md` R7 ya no propone `ticket_kind`; el esquema vigente usa `payments.unit_price`. |
| C-02 | Doble hogar de instrucciones para agentes | **Cerrada**. |
| C-03 | Nota histórica desactualizada en `specs/001` | **No se corrige por diseño**: `001` es read-only. Riesgo mitigado porque `AGENTS.md` declara a `002` como SDD vigente. |
| C-04 | Modelo de tres herramientas en `specs/001/tasks.md` | **No se corrige por diseño**. Mitigado por `AGENTS.md` (trabajo secuencial, especialistas opcionales). |
| C-05 | PostgreSQL 14+ (001) vs 16 (002) | **Cerrada por precedencia**: gobierna 002 (`postgres:16-alpine`). |
| C-06 | `docs/` vacío | **Pendiente de autorización del propietario** (§5 C1; no existe todavía un ID de decisión para esta autorización). |
| C-07 | Tres hogares de arquitectura | **Cerrada**: `plan.md` + `data-model.md` canónicos; `.ai/architecture.md` marcado como derivado. |
| C-08 | `.specify/feature.json` no versionado | **Cerrada** en `operations.md` §2. |
| C-09 | Modelo de capacidad obsoleto en agentes | **Cerrada**. |
| C-10 | Token perpetuo vs decisión pendiente | **Pendiente de D-16** (propietario). Ningún documento lo presenta como política vigente. |
| C-11 | Contradicciones internas de `001` | **No se corrige por diseño** (historia read-only). |

Duplicaciones: 4 consolidadas o reducidas a puntero (`CLAUDE.md`, `.ai/agents/infrastructure.md`, `.ai/architecture.md`, notas de agentes).

---

## 4. Decisiones cerradas en esta ronda

Registradas en `decisions.md` con fecha 2026-11-06:

| ID | Decisión | Efecto documental |
|---|---|---|
| D-20 | El escáner QR se posterga y **no bloquea el MVP**. | US3 pasa a P3; T060–T063 post-MVP; criterio de salida 10 condicionado; G-VENTA no lo exige. |
| D-21 | El **listado de compradores** es obligatorio en el MVP. | FR-127, contrato §7.9, consulta §7 del modelo, T100–T101. |
| D-22 | Los **nombres de acompañantes son opcionales**. | FR-129, `companion_names`/`companion_name`, `tickets.companion_name`, T102. |
| D-23 | **No hay registro manual de ingresos** en el MVP. | FR-130, T103; el panel muestra `used` derivado. |

Sin cambios: B-01, D-10 y D-13 siguen cerradas; D-05 queda **fuera del MVP (no aprobada)**; D-20..D-23 quedaron resueltas.

**Aprobaciones del propietario (2026-11-06, segunda tanda)**, ya registradas y aplicadas:

| ID | Decisión | Efecto documental |
|---|---|---|
| D-11 | Autenticación administrativa con **credencial única**: contraseña con hash seguro, sesión protegida y operaciones auditadas. | FR-104, SC-015; `contracts.md` §1.5 y §7.10; `data-model.md` §3.9; `operations.md` §2.4; T023 desbloqueada de la decisión y sujeta solo a B-06. |
| B-04 | **Modelo de capacidad aprobado**: `capacity` como límite; disponibilidad `capacity - reserved_quantity - sold_quantity`; aprobar convierte la reserva en venta. | `spec.md` §6.2; `data-model.md` §4.2–§4.3; T014 y T021 desbloqueadas de B-04; su verificación técnica sigue en B-03. |

---

## 5. Decisiones pendientes del propietario

Agrupadas por importancia para minimizar interrupciones. Ninguna se marca como tomada.

### Grupo A — Resueltas el 2026-11-06 (ya no bloquean por decisión)

**A1. D-11: autenticación administrativa — RESUELTA (opción 1).**
Credencial única con contraseña almacenada como hash seguro, sesión protegida por cookie firmada y auditoría por operación. T023 queda sujeta solo a B-06 (custodia y rotación).

**A2. B-04: modelo de capacidad — APROBADO.**
`capacity` es el límite de unidades; disponibilidad = `capacity - reserved_quantity - sold_quantity`; aprobar convierte la reserva en venta y **nunca** libera capacidad. Ver `spec.md` §6.2 y `data-model.md` §4.2–§4.3. Su verificación en PostgreSQL sigue siendo B-03.

### Grupo B — Bloquean la venta real (G-VENTA), no la construcción

| Pregunta | Datos que faltan | Recomendación |
|---|---|---|
| D-01/D-02/D-03/D-04 | Fecha, capacidad, precio y horario del evento | Sin recomendación: son datos comerciales del propietario. Cargarlos en el panel, no en el código. |
| D-14 | Cuenta y credenciales de Mercado Pago | Usar cuenta de prueba hasta G-VENTA; credenciales solo por entorno. |
| D-15 | Proveedor de email y remitente | Definir antes de la primera compra real; el outbox ya está diseñado para cualquier SMTP. |
| D-18 | Medios de pago y TTL de reserva | Recomendación: solo crédito inmediato en el MVP y TTL explícito; el valor por defecto queda a definir. |
| D-16 | Expiración/revocación del `access_token` | Recomendación: sin expiración en el MVP, con los controles de FR-108 y el riesgo residual documentado. |
| D-19 | Retención de datos y RPO/RTO | Recomendación: conservar hasta 90 días después del evento y backups diarios de 30 días, sujeto a confirmación. |
| B-02 | Rotación de credenciales filtradas (MP y scanner en `backend/src/config.py:18-23`) | **Rotar todas antes de producción.** La purga del historial de Git es una decisión aparte y destructiva: solo si el repositorio estuvo expuesto. |
| B-07 | Depende de D-14/D-15 | — |

### Grupo B2 — No bloquean la venta inicial (`decisions.md` §5)

| Pregunta | Datos que faltan | Recomendación |
|---|---|---|
| B-08/D-06 | Emisión y devoluciones sobre pagos tardíos | Recomendación: revisión manual en el MVP; sin automatismo. `decisions.md` §5 lo declara compatible con la venta inicial: bloquea la automatización, no la apertura. |

### Grupo C — Autorización documental

**C1. Eliminación de 13 archivos vacíos**: `docs/00_GLOBAL_SDD.md` … `docs/11_AGENT_RESPONSABILITIES.md` (12) y `.ai/workflow.md` (1). Todos pesan 0 bytes y no son fuente de verdad; `research.md` H-025 y `tasks.md` T094 dejan constancia de que quedaron sin poblar, pero **no existe decisión del propietario** sobre su eliminación.

**Recomendación**: eliminarlos y cerrar C-06. Alternativa: habilitar T094 y poblarlos selectivamente, lo que agrega trabajo sin cubrir ningún requisito pendiente.

### Grupo D — Verificación técnica, no decisión

| ID | Qué falta | Cuándo |
|---|---|---|
| B-03 | Pruebas de concurrencia en PostgreSQL | Fase 3 (T050–T059) |
| B-05 | Confirmar una sola cabeza de Alembic y tipo de `payments.status` | T004, durante la preparación |

---

## 6. Bloqueos: estado

| ID | Estado | Nota |
|---|---|---|
| B-01 | Cerrado (2026-10-29) | Constitución v1.1.0 aplicada solo en esta copia. |
| B-02 | **Abierto** | Secretos reales embebidos en código; requiere rotación. |
| B-03 | Abierto | Verificación en PostgreSQL, no documental. |
| B-04 | **Cerrado** (2026-11-06) | Modelo de capacidad aprobado; verificación técnica en B-03. |
| B-05 | Abierto | Verificación técnica en T004. |
| B-06 | Abierto | Solo por el procedimiento de custodia y rotación (T006); D-11 ya está resuelta. |
| B-07 | Abierto | Depende de D-14/D-15. |
| B-08 | Abierto | Política de emisión en pagos tardíos. |

---

## 7. Estado real del código (contraste estático)

Clasificación: REUTILIZAR / MEJORAR / REFACTORIZAR / RECONSTRUIR.

| Módulo | Clase | Brecha principal |
|---|---|---|
| `backend/src/config.py`, `database.py` | RECONSTRUIR | Sin `APP_ENV` ni validación de arranque; credenciales reales por defecto (`config.py:18-23`). |
| `backend/src/models/*` | RECONSTRUIR | Faltan `slug`, `sold_quantity`, snapshots, `ticket_sequence`; FKs en `CASCADE`; `status` como enum vs `VARCHAR`. |
| `alembic/versions/*` | RECONSTRUIR | Una sola migración con esquema de 001 y seed comercial inventado. |
| `backend/src/api/payments.py` | REFACTORIZAR | Sin `event_slug` ni snapshot; `reserved + q <= capacity` ignora vendidas; montos en `float`; idempotencia no atómica. |
| `backend/src/api/webhooks.py` | REFACTORIZAR | Aprobar **libera** reserva en vez de convertirla en venta; sin dedupe, sin lock, sin verificación de importe/moneda. |
| `backend/src/api/tickets.py` | REFACTORIZAR | Expone email completo y `qr_token`; endpoint legado `/qr/{qr_token}.png` activo. |
| `backend/src/api/scanner.py` | MEJORAR | `UPDATE ... RETURNING` es reutilizable; falta contexto de evento y rate limit. |
| `backend/src/services/email.py` | RECONSTRUIR | Un email por ticket, síncrono, sin outbox ni reintentos. |
| `backend/src/services/qr.py` | REUTILIZAR | Render PNG correcto. |
| `frontend/src/pages/index.tsx`, `checkout.tsx` | RECONSTRUIR | Datos comerciales hardcodeados; sin catálogo ni disponibilidad. |
| `frontend/src/components/TicketView.tsx` | REFACTORIZAR | Email sin enmascarar; formato de fecha sin zona del evento. |
| `frontend/src/services/api.ts` | REFACTORIZAR | `crypto.randomUUID()` por llamada; sin reintentos; PII en consola. |
| `frontend/src/pages/admin/scanner.tsx` | MEJORAR | UX de cámara reutilizable; secreto en `sessionStorage`; ruta sin autenticación. |
| Panel administrativo | RECONSTRUIR | **No existe**. |
| Despliegue (compose/Caddy/Dockerfiles) | MEJORAR | Sin `APP_ENV`; sin job de migración; credenciales dev triviales. |
| Pruebas | REFACTORIZAR | Solo SQLite con `create_all` y MP mockeado; nada de 002. |

**Áreas de 002 con cero código**: identidad y configuración de evento, publicación y ventana de venta, autenticación administrativa y auditoría, catálogo público, máquina de estados de pago, snapshot de precio, contabilidad de vendidas, log de webhooks, outbox de email, rate limiting, reconciliación, panel y métricas, enmascarado de ticket.

---

## 8. Verificaciones ejecutadas

| Verificación | Resultado observado |
|---|---|
| Estado de Git (solo lectura) | Rama `feature/multi-evento`; árbol con instrucciones de agente modificadas y `specs/002-multi-evento/` completa todavía sin versionar. `specs/001-compra-entrada/spec.md` figura modificado por 2 líneas, cambio **preexistente** que no se revirtió ni se atribuye a esta ronda. |
| Respaldo previo | 42 archivos copiados a `%TEMP%\opencode\festival-docs-backup-20261106`. |
| Numeración de requisitos | 121 FR vigentes, todos únicos, rango 1..130, sin duplicados. Los 9 ausentes (FR-028..FR-036) están retirados por diseño (D-05, D-12) y documentados en `spec.md` §6. |
| Fichas de decisión | 23 fichas D-01..D-23, sin identificadores repetidos. |
| Residuo de `ticket_kind` | Aparece en `audit/DOCUMENTATION_AUDIT.md` (hallazgo histórico), en la nota de corrección de `traceability.md` y en este informe; ninguna especificación vigente lo define. |
| `docs/` | 12 archivos, todos de 0 bytes. |
| Referencias a `docs/NN_*` | Solo en `audit/DOCUMENTATION_AUDIT.md` (como hallazgo) y en la descripción de C1 de este informe; ninguna instrucción de agente los requiere. |
| Coherencia de alcance | Scanner post-MVP coherente en `spec.md` (FR-060, FR-090), `decisions.md`, `plan.md`, `quickstart.md` §6 y `tasks.md`; ninguna tarea, fase ni criterio de salida del MVP depende del módulo scanner. |

**No ejecutado**: pruebas, migraciones, levantar servicios, builds, consultas a base de datos, despliegues. No se modificó código, migraciones,`specs/001-compra-entrada/` ni el proyecto original.

---

## 9. Riesgos abiertos

| Riesgo | Severidad | Mitigación |
|---|---|---|
| Secretos reales de Mercado Pago y scanner en el código | **Crítico** | Rotar antes de cualquier uso real (B-02). |
| Sobreventa por el modelo de capacidad actual | **Crítico** | B-04 aprobado; esquema nuevo + verificación concurrente en PostgreSQL (B-03). |
| Tickets duplicados por webhooks concurrentes | **Crítico** | Lock/transiciones condicionales y unicidad de secuencia (Fase 3). |
| PII y `qr_token` expuestos en API y logs | Alto | FR-067/068/105/128 y reescritura de tickets/email. |
| Panel administrativo inexistente | Alto | Fase 6 + Fase 8 con UI en T104–T108 (login, configuración, venta, capacidad, revisiones, auditoría) y suite T109; D-11 resuelta, sujeto a B-06. |
| Documentación sin veredicto independiente favorable (G-PREP) | Alto | T009 ejecutada; ver `audit/T009-INDEPENDENT-REVIEW-REPORT.md`. |
| Token de acceso perpetuo | Medio | D-16 pendiente; riesgo declarado no aceptado. |
| `docs/` vacío sugiere cobertura inexistente | Bajo | Eliminación **pendiente de autorización del propietario** (§5 C1). |
| `.specify/feature.json` no versionado | Bajo | Documentado en `operations.md` §2. |

---

## 10. Veredicto

**OWNER REVIEW PENDING — NOT APPROVED FOR IMPLEMENTATION OR SALE**

**Qué significa**: la documentación quedó consolidada, con las correcciones derivadas de quince rondas de ratificación independiente aplicadas. Todas las rondas emitieron veredicto **no favorable** y sus hallazgos fueron corregidos salvo R14-11, pendiente de aclaración del propietario; **falta una ratificación favorable** (`audit/T009-FINAL-RATIFICATION.md`). **No** está aprobada por el propietario ni habilitada para implementación, migraciones, despliegue o venta.

**Estado de las puertas** (`decisions.md` §5, fuente única):

| Puerta | Estado | Falta |
|---|---|---|
| G-DOC | Abierta | — (trabajo documental). |
| G-PREP | **No cumplida** | Veredicto independiente favorable de T009. La revisión se ejecutó; el resultado de las quince rondas y sus hallazgos están en `audit/T009-FINAL-RATIFICATION.md`, y la revisión dual inicial en `audit/T009-INDEPENDENT-REVIEW-REPORT.md`. La aprobación de este informe por el propietario no reemplaza esa revisión. |
| G-IMPL | **No cumplida** | G-PREP + B-01 (ya cerrado). |
| G-OPS | **No cumplida** | G-IMPL, B-02 y B-07 cerrados; D-14 y D-15 decididas. |
| G-VENTA | **No cumplida** | G-OPS; D-01..D-04, D-11 y D-18 decididas (D-11 ya lo está); D-16 y D-19 decididas o aceptadas explícitamente como pendientes; B-03, B-04, B-05 y B-06 cerrados (B-04 ya lo está); criterios de salida de `plan.md` verificados con evidencia; go/no-go del propietario (T095). |

**Condiciones para vender (G-VENTA)**: las de `decisions.md` §5, sin recomposición. G-VENTA exige G-OPS; G-OPS exige G-IMPL, B-02 y B-07 cerrados y D-14 y D-15 decididas. Sobre G-VENTA: D-01..D-04, D-11 y D-18 decididas; D-16 y D-19 decididas o aceptadas explícitamente; B-03, B-04, B-05 y B-06 cerrados; criterios de salida de `plan.md` verificados con evidencia; y go/no-go del propietario (T095).

**Orden de implementación recomendado** (una vez cumplida G-IMPL): Fase 1 (fundaciones y esquema en PostgreSQL) → Fase 2 (compra, pago, emisión, recuperación) → Fase 3 (confiabilidad y concurrencia) → Fase 4 (T064, corrección de entradas) → Fase 6 → Fase 8 (panel, compradores, acompañantes) → post-MVP: scanner (T060–T063).

**Sin aprobación del propietario y sin G-PREP cumplida, este informe no habilita**: implementar código, ejecutar migraciones, desplegar, ni vender.
