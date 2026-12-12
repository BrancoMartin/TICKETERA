# Traceability: plataforma multi-evento, hallazgos de auditoría y estado real del código

**Fecha**: 2026-10-30 (actualización multi-evento; segunda corrección documental 2026-10-27; revisión T009 2026-11-08; decisiones 2026-11-26 en §16).
**Estado**: informe de corrección documental para revisión independiente. **No se modificó código, no se ejecutaron migraciones ni pruebas. Nada de lo aquí descrito está implementado.**

## 1. Jerarquía de fuentes

1. `.specify/memory/constitution.md` — existe, versionada en Git, **v1.1.0** (ratificada 2026-09-04, enmendada 2026-10-29). Autoridad máxima en esta copia; el proyecto original conserva v1.0.0.
2. `.ai/agent-rules.md` y `.ai/context-protocol.md` — reglas operativas subordinadas.
3. `specs/001-compra-entrada/` — registro histórico del proyecto original. **Sus requisitos no se modifican**; solo se le agregó una nota histórica al inicio de `spec.md` (ver §2).
4. `specs/002-multi-evento/spec.md` — especificación vigente, no aprobada para implementación.
5. `specs/002-multi-evento/decisions.md` — decisiones, bloqueantes y **criterios de bloqueo** (única fuente).
6. Resto de artefactos de `002`.
7. Código y configuración actuales (evidencia de implementación, no autoridad de requisitos).

## 2. Estado del repositorio

Al cerrar esta actualización:

- Estado verificado el 2026-11-08 (`git status --porcelain`, 22 entradas): archivos `.ai/` modificados, `.cursor/rules/project.mdc` eliminado, y `specs/002-multi-evento/`, `audit/` y `.atl/` sin seguimiento. `specs/002-multi-evento/` no está versionado; las ediciones se verifican por lectura y mtime.
- Sin cambios en `backend/`, `frontend/`, `alembic/`, `.env`, `.env.example`, `docker-compose.yml` ni pruebas.
- No se ejecutaron `pytest`, `alembic`, `npm`, Docker ni llamadas a Mercado Pago. No hubo commits, ramas, stashes ni push.
- `docs/*.md` siguen en 0 bytes (12 archivos).
- El informe de la segunda auditoría fue entregado en la conversación y no existe como archivo del repositorio; sus identificadores (E-01..E-30, N-01..N-03) se usan aquí como referencia.
## 3. Relación 001 → 002

### 3.1 Se conserva

| Elemento de 001 | Estado en 002 | Evidencia |
|---|---|---|
| Flujo compra → MP → webhook → ticket → email → scanner. | Se conserva; el scanner es post-MVP (D-20). | `spec.md` §1.2, §4; FR-060. |
| Backend confirma el pago antes de emitir. | Se refuerza. | FR-049..FR-051, FR-054, FR-115. |
| QR server-side de uso único. | Se refuerza con contexto de evento. | FR-065, FR-069, FR-071, FR-121. |
| Acceso sin cuenta por token. | Se conserva. | FR-066. |
| Mobile-first. | Se conserva. | FR-081, NFR-005. |
| Estados `pending/approved/rejected/refunded` y `active/used/cancelled`. | Se conservan y se amplían los de pago. | `data-model.md` §3.3.2. |
| Idempotencia de inicio de compra. | Se corrige su implementación. | FR-042. |

### 3.2 Se amplía

| Tema | 001 | 002 |
|---|---|---|
| Configuración | Datos fijos. | Evento persistido y configurable (FR-001..FR-012). |
| Capacidad | `reserved_quantity`. | `reserved` + `sold` + `reservation_status` (FR-013..FR-023). |
| Precio | Precio vigente. | Snapshot (FR-024..FR-027). |
| Webhook | Firma + consulta. | Registro, reproceso, algoritmo único, verificación (FR-049..FR-058, FR-117). |
| Estados del proveedor | Solo desde `pending`. | Mapeo completo y pago tardío (FR-113..FR-116). |
| Email | Por ticket, síncrono. | Outbox por compra con lease (FR-073..FR-075, FR-120). |
| Scanner | Sin contexto. | Evento y `validation_enabled` (FR-070..FR-072, FR-121). |
| Administración | No existía. | Panel del propietario con credencial única, hash seguro y auditoría (D-11, resuelta). |
| Recuperación | No existía. | Reconciliación, barrido, revisiones (FR-101, FR-102, FR-119). |

### 3.3 Se reemplaza

| Premisa de 001 | Reemplazo en 002 |
|---|---|
| Evento único sin `event_id` en pagos. | `payments.event_id`; `events.slug`. |
| Datos fijos del proyecto original. | Configuración persistida; evento inicial nuevo con datos pendientes. |
| Disponibilidad `capacity - reserved` con decremento al aprobar. | `capacity - reserved - sold`; aprobar convierte la reserva. |
| Expiración "lazy" a `rejected` terminal. | `expired` con liberación única y detección de pago tardío. |
| Escáner sin contexto. | Ruta por evento y `validation_enabled`. |
| `qr_token` en la URL del QR. | QR por `access_token`. |
| Email hardcodeado por ticket. | Plantilla por evento, un email por compra. |
| `float` para importes. | `Decimal`/`NUMERIC(12,2)`. |
| Límite 5 hardcodeado. | `max_tickets_per_purchase`. |

### 3.4 Mapa 001 → 002

| 001 | 002 |
|---|---|
| FR-001 Mostrar datos | FR-002, FR-007, FR-077 |
| FR-002 Formulario y máximo 5 | FR-038..FR-041 |
| FR-003 Redirección a MP | FR-044, FR-118 |
| FR-004 Confirmación backend | FR-049..FR-051, FR-054 |
| FR-005 Ticket con QR | FR-062..FR-065 |
| FR-006 Contenido de la entrada | FR-077; contratos §5 |
| FR-007 Acceso sin cuenta | FR-066 |
| FR-008 Email | FR-073..FR-075 |
| FR-009 Scanner | FR-069..FR-072, FR-121 |
| SC-001..SC-005 | SC-001, SC-012; SC-006, SC-007, SC-014; SC-009, SC-010; SC-016; FR-081 |

## 4. Hallazgos

### 4.1–4.4 Hallazgos de código (A-01..A-28)

Severidad: Crítica = impide vender con seguridad; Alta = riesgo de dinero, datos o seguridad; Media = incumplimiento relevante; Baja = mejora. **Todos siguen presentes en el código.**

| ID | Sev. | Hallazgo | Evidencia | Tareas |
|---|---|---|---|---|
| A-01 | Crítica | Credenciales en archivos versionados y defaults. | `backend/src/config.py:18-23`; `.env.example`; `docker-compose.yml` (defaults de interpolación). Sin valores. | T002, T018 |
| A-02 | Crítica | Capacidad liberada al aprobar. | `backend/src/api/webhooks.py:116`. | T013, T014, T021, T039, T050 |
| A-03 | Crítica | Webhook no atómico. | `backend/src/api/webhooks.py:88-123`. | T035, T039, T040, T051 |
| A-04 | Crítica | Sin verificación de importe/moneda. | `backend/src/api/webhooks.py:94-123`. | T036, T039 |
| A-05 | Alta | Preferencia con precio vigente. | `backend/src/api/payments.py:41`. | T020, T033, T034 |
| A-06 | Alta | `Payment` sin `event_id`. | `backend/src/models/payment.py`; `webhooks.py:94`. | T013, T014, T082 |
| A-07 | Alta | Idempotencia incompleta; recrea preferencia. | `backend/src/api/payments.py:24-30`, `:83-90`. | T033, T034 |
| A-08 | Alta | Clave nueva por llamada en el frontend. | `frontend/src/services/api.ts:55`. | T032 |
| A-09 | Alta | `qr_token` y email completo expuestos. | `backend/src/api/tickets.py:57-59`, `:66`. | T045, T055 |
| A-10 | Alta | Scanner sin contexto de evento. | `backend/src/api/scanner.py`. | T060, T061, T063 |
| A-11 | Alta | `payments.status`: Enum vs VARCHAR. | `payment.py:40-50` vs `20260101_0001_initial.py:46`. No verificado en PostgreSQL. | T004, T014 |
| A-12 | Alta | PII en logs y consola. | `payments.py:70`; `api.ts:57`; `checkout.tsx:43`; `email.py`. | T055, T057 |
| A-13 | Alta | Sin autenticación administrativa. | No existe API admin. | T023, T024, T056 |
| A-14 | Alta | Cambios post-aprobación ignorados; expiración a `rejected` terminal ignora cobros tardíos. | `webhooks.py:100-120`. | T039, T053, T058, T064 |
| A-15 | Media | Email síncrono sin reintento. | `webhooks.py:125-127`. | T038, T059 |
| A-16 | Media | Email hardcodeado. | `email.py:24`. | T038 |
| A-17 | Media | Validación de nombres. | `schemas.py:16-23`. | T033 |
| A-18 | Media | `float` en importes. | `schemas.py`, modelos. | T016 |
| A-19 | Media | Límite 5 hardcodeado. | `schemas.py:14`; `payment.py`; migración. | T016, T020, T033 |
| A-20 | Media | Sin expiración activa. | `webhooks.py:101-108`. | T022 |
| A-21 | Media | Sin rate limiting. | `main.py`. | T054 |
| A-22 | Media | Tests con SQLite y `create_all`. | `backend/tests/conftest.py:3`, `:23`. | T010, T090 |
| A-23 | Media | `docs/` vacío. | 12 archivos de 0 bytes. | T094 |
| A-24 | Media | FKs `CASCADE`. | `20260101_0001_initial.py:78-79`. | T013, T014 |
| A-25 | Media | Sin `preference_id`. | `payment.py`. | T013, T034 |
| A-26 | Baja | `TicketStatus` no es enum. | `ticket.py:18-21`. | Opcional |
| A-27 | Baja | Handler loguea excepción. | `errors.py:36-42`. | T055 |
| A-28 | Baja | CORS con credenciales. | `main.py`, `config.py`. | Revisión en T092 |

### 4.5 Matriz H-001..H-028 (primera auditoría), estado tras la segunda corrección

"Estado SDD" es la evaluación del autor de la corrección y **debe ser verificada por la revisión independiente**. Ningún hallazgo de código está corregido.

| ID | Estado SDD | Referencia | Implementación/pruebas | Humano |
|---|---|---|---|---|
| H-001 | Resuelto: enmienda B-01 aprobada y aplicada (constitución v1.1.0). | `plan.md` Constitution Check; `constitution-amendment-proposal.md` | — | B-01 cerrado |
| H-002 | Alcance completo (incluye `docker-compose.yml`); criterio único de cierre. | B-02; `operations.md` §2.5; T002, T018 | Pendiente | B-02 |
| H-003 | Especificado. | FR-013..FR-023; `data-model.md` §4.2–4.4 | Pendiente (T050) | B-04 aprobado (2026-11-06) |
| H-004 | Especificado, con reproceso de notificaciones fallidas y orden definido. | FR-052, FR-057, FR-117; `data-model.md` §3.5, §4.9 | Pendiente (T051) | — |
| H-005 | Especificado con normalización del importe. | FR-051; T036 | Cubierto (2026-12-11) | V-07 verificada en la documentación oficial; falta la prueba en sandbox |
| H-006 | Especificado. | FR-024..FR-027 | Pendiente | — |
| H-007 | Especificado, no verificado en PostgreSQL. | FR-109; B-05; T004 | Pendiente | — |
| H-008 | Especificado. | `contracts.md` §1.4.1; T032 | Pendiente | — |
| H-009 | Especificado; ejemplo corregido; sin rutas legacy. | FR-067, FR-068, FR-121, FR-123; `contracts.md` §5 | Pendiente | D-13 resuelto |
| H-010 | Especificado con `validation_enabled`. | FR-121; `contracts.md` §6 | Pendiente (T063) | — |
| H-011 | Especificado con lease. | FR-075, FR-120; `data-model.md` §3.6 | Pendiente (T059) | D-15 |
| H-012 | Especificado. | FR-083, FR-105, NFR-012 | Pendiente | — |
| H-013 | D-11 resuelta (credencial única); custodia/rotación pendiente de T006. | FR-104; `contracts.md` §1.5, §7; `data-model.md` §3.9 | Pendiente (B-06) | B-06 |
| H-014 | D-06 resuelta (2026-11-26): solo la devolución confirmada por Mercado Pago cancela entradas y libera capacidad; contracargos manuales. P-01 resuelto y P-06 con comportamiento por defecto (2026-12-11); P-02 y P-03 abiertos. | FR-021, FR-111, FR-116, FR-131; `data-model.md` §3.3.2, §4.5 | Cubierto (T053, T058, T064, T110; 2026-12-11) | P-02, P-03 |
| H-015 | Especificado. | FR-106, NFR-011; T010 | Pendiente | — |
| H-016 | Especificado para todas las FKs. | FR-095; `data-model.md` §1 | Pendiente | — |
| H-017 | Especificado. | FR-011, FR-012 | Pendiente | — |
| H-018 | Especificado. | FR-017, FR-107 | Pendiente | — |
| H-019 | Especificado con `reservation_status` y `expired`. | FR-020, FR-103; `data-model.md` §4.4 | Pendiente (T052) | — |
| H-020 | Especificado (valores propuestos). | FR-060; `contracts.md` §1.6 | Pendiente | Validar valores |
| H-021 | Especificado. | FR-126; T038 | Pendiente | — |
| H-022 | Especificado. | FR-039; T033 | Pendiente | — |
| H-023 | No aplica (opcional). | A-26 | — | — |
| H-024 | Reconciliación en cualquier estado + barrido. | FR-101, FR-119; `contracts.md` §3.3 | Pendiente (T041, T049) | — |
| H-025 | Requisitos operativos definidos; no verificados. | `operations.md`; T094 | Pendiente | D-19 |
| H-026 | Especificado. | FR-105; T055 | Pendiente | — |
| H-027 | Especificado. | `data-model.md` §3.3; T034 | Pendiente | — |
| H-028 | D-16 resuelta (2026-11-26): sin vencimiento por tiempo mientras el evento esté vigente; vence pasada la fecha definitiva o con la entrada cancelada; sin revocación general. P-04 resuelto (2026-12-11): fin del día siguiente al evento. | FR-108; D-16; T044 | Cubierto (2026-12-11) | — |

### 4.6 Matriz G-1..G-17

| G | Estado SDD | Evidencia |
|---|---|---|
| G-1 | Resuelto. | B-01; constitución v1.1.0. |
| G-2 | Documentado; pendiente humano. | B-02; `operations.md` §2.5. |
| G-3 | Documentado. | `spec.md` §1.4; `plan.md` criterios de salida. |
| G-4 | Documentado. | FR-052, FR-057, FR-117, FR-113. |
| G-5 | Documentado. | FR-024..FR-027, FR-118. |
| G-6 | Documentado; pendiente de verificación. | FR-109; `data-model.md` §6 paso 6. |
| G-7 | Documentado. | `contracts.md` §1.4.1. |
| G-8 | Documentado. | `contracts.md` §5; FR-123. |
| G-9 | Documentado. | FR-121; `contracts.md` §6. |
| G-10 | Documentado. | FR-075, FR-120. |
| G-11 | D-11 resuelta: credencial única con hash y sesión protegida. | FR-104; D-11; `data-model.md` §3.9. |
| G-12 | Documentado. | FR-106; `plan.md`. |
| G-13 | Documentado. | FR-101, FR-115, FR-119. |
| G-14 | Documentado. | FR-060; `contracts.md` §1.6. |
| G-15 | Documentado. | FR-007; T030, T031. |
| G-16 | Documentado. | FR-095. |
| G-17 | Documentado. | `decisions.md` §3–§6. |

### 4.7 Hallazgos de la segunda auditoría

#### Defectos críticos nuevos

| ID | Hallazgo | Corrección documental |
|---|---|---|
| N-01 | Estados del proveedor sin tratamiento. | `data-model.md` §3.3.1–3.3.2; FR-113, FR-116; SC-021; T053; verificación V-01. |
| N-02 | Preferencia sin vigencia; medios diferidos. | FR-118; D-18; T034; V-02, V-03. |
| N-03 | Expiración terminal + cobro tardío ignorado. | `expired`, `late_approved`, FR-114, FR-115; `data-model.md` §4.3–§4.4; SC-019; T039, T052. |

#### Matriz E-01..E-30

| ID | Problema | Estado | Evidencia de la corrección |
|---|---|---|---|
| E-01 | Política de reembolso contradictoria. | Corregido | FR-021, FR-111, FR-116, EC-14, `data-model.md` §4.5, T058 (bloqueada por D-06), checklist §3. |
| E-02 | Invariante 15 vs §4.5. | Corregido | `data-model.md` §5 invariantes 12–13 (revisión ortogonal al estado). |
| E-03 | Pago tardío sin camino. | Corregido | FR-114, FR-115, FR-101; `data-model.md` §3.3.2, §4.3, §4.4, §4.7; `contracts.md` §3.3, §9.3. |
| E-04 | Reglas de bloqueo incompatibles. | Corregido | `decisions.md` §5 como única fuente; `plan.md`, `tasks.md`, `quickstart.md` §0, checklist remiten. |
| E-05 | Ciclo T001 ↔ T009. | Corregido | T009 sin dependencias; T001 depende de T009 e incluye la verificación post-enmienda; verificación de ciclos en §9. |
| E-06 | "Tres" vs "ambos". | Corregido | `plan.md` Constitution Check post-diseño declara **dos** bloqueos técnicos (VII y VIII) y que el resto se refuerza; sin discrepancia con este registro. |
| E-07 | Conclusión incompleta. | Corregido | §12 remite a §4.5 sin omisiones. |
| E-08 | Ejemplo con estado imposible. | Corregido | `contracts.md` §2.1 con evento sintético publicado completo; borradores solo en §7.1. |
| E-09 | `qr_code_url` con `id`. | Corregido | `contracts.md` §5.1 (mismo `access_token`, sin `id`). |
| E-10 | Criterio de purga contradictorio. | Corregido | Criterio único en `decisions.md` B-02; `spec.md` §1.4, `plan.md`, `quickstart.md`, `operations.md` remiten. |
| E-11 | D-12 presentada como decidida. | Corregido | FR-018, EC-08, `plan.md` y `research.md` R4 la ubican **fuera del MVP (no aprobada)**. |
| E-12 | D-10 presupuesta; tareas inconsistentes. | Corregido | D-10 resuelta: base nueva sin importación (`data-model.md` §3.1, §6; FR-096); T015 bloqueada por los datos pendientes del evento. |
| E-13 | D-11 presupuesta. | Corregido | `plan.md`, `research.md` R2, `contracts.md` §1.5, T023. |
| E-14 | Política de pago tardío fijada. | Corregido | Comportamiento seguro (FR-115) separado de la política (B-08); enmienda §3.4. |
| E-15 | H-028 aceptado; revocación inexistente. | Corregido | `research.md`, FR-108, D-16. |
| E-16 | D-07 "abierta al publicar". | Corregido | FR-003; D-07; `contracts.md` §7.3. |
| E-17 | Checklist con `[x]` falsos. | Corregido | `checklists/requirements.md` reescrito. |
| E-18 | Inventario desactualizado. | Corregido | `plan.md` Artefactos; checklist alcance; §11. |
| E-19 | Orden de migración divergente. | Corregido | `data-model.md` §6 único; `plan.md` remite. |
| E-20 | 2x1 como condición de salida obligatoria. | Corregido | Promociones fuera del MVP (FR-028..FR-036 retirados; Fase 5 retirada). |
| E-21 | `sold_out` irreversible. | Corregido | FR-022; `sales_status` sin `sold_out` (`data-model.md` §3.1); `plan.md` Estados. |
| E-22 | Variables de entorno inconsistentes; "local" sin definir. | Corregido | `operations.md` §2.1 (fuente única); FR-124; `quickstart.md` §2.1. |
| E-23 | `approval_reference` opcional vs obligatoria. | No aplica | Promociones fuera del MVP; §7.6 responde `404`. |
| E-24 | Tareas duplicadas o invertidas. | Corregido | `tasks.md`: separación T033/T035/T036/T037/T039/T040; T026 detalle vs T080 listado; T032 depende de T033. |
| E-25 | Carácter corrupto. | Corregido | `data-model.md` reescrito; búsqueda de caracteres fuera de rango en §9. |
| E-26 | Bloque abierto e instrucciones sueltas. | Corregido | `.ai/context-protocol.md` (bloques cerrados; residuos eliminados); `AGENTS.md` (encabezados válidos). |
| E-27 | Producción verificada en sandbox. | Corregido | `operations.md` §3.2 paso 5; FR-125. |
| E-28 | Enmienda §3.3 ambigua. | Corregido | `constitution-amendment-proposal.md` §3.3 (solo se elimina "múltiples eventos"). |
| E-29 | Borradores públicos con precio. | Corregido | FR-122; `contracts.md` §2.2; SC-023. |
| E-30 | "001 no se modifica" vs nota agregada. | Corregido | §1 punto 3 y §2. |

#### Otros puntos de la segunda auditoría

| Punto | Corrección |
|---|---|
| Lease del outbox (`sending` trabado). | FR-120; `contracts.md` §3.4. |
| Plantilla por evento y nulos. | FR-126; T038. |
| Endpoint legacy sin plazo. | FR-121, FR-123; T086. |
| Normalización de importe. | FR-051; V-07. |
| Endpoints faltantes: resolución de revisión, corrección de entradas, efectos de cancelar evento. | `contracts.md` §3.5–§3.7, §7.4. |
| Retención de datos, RPO/RTO. | D-19. |
| `promotion_id` con `SET NULL`. | No aplica: sin promociones en el MVP. |

## 5. Contradicciones documentales con 001 (históricas)

| ID | 001 dice | Realidad / 002 |
|---|---|---|
| C-01 | `001/spec.md` y `001/plan.md`: capacidad consumida en aprobación con `reserved_quantity`. | El código decrementa al aprobar; 002 separa `sold_quantity`. |
| C-02 | `001/data-model.md`: `reserved_quantity -= quantity` al aprobar. | Libera cupo vendido; reemplazado. |
| C-03 | `001/research.md`: decremento en aprobación. | Corregido en 002. |
| C-04 | `001/tasks.md`: `qr_token` no se expone. | El código lo expone; 002 lo prohíbe. |
| C-05 | `001/spec.md`: evento único. | 002 requiere enmienda. |
| C-06 | `001/spec.md`: expiración lazy. | 002: limpieza idempotente y detección de pago tardío. |
| C-07 | `001/spec.md`: misma clave devuelve el resultado existente. | El código recrea la preferencia; 002 la reutiliza. |
| C-08 | `001/tasks.md`: "todos los tests pasan". | No verificado; usan SQLite. |
| C-09 | `001/data-model.md`: disponibilidad `capacity - reserved`. | Reemplazada. |

Estas contradicciones se registran aquí; 001 no se corrige.

## 6. Bloqueantes

Ver `decisions.md` §4. B-01 y B-04 están **cerrados** en esta copia y B-08 está **resuelta** (2026-11-26); B-02, B-03 y B-05..B-07 siguen abiertos. Puertas en §5.

## 7. Decisiones pendientes

Ver `decisions.md` §3. D-05 y D-12 fuera del MVP; D-10, D-11, D-13 y D-20..D-23 resueltas; el resto pendiente.

## 8. Trazabilidad de requisitos

| Requisitos | Spec | Contrato | Modelo | Tareas |
|---|---|---|---|---|
| FR-001..FR-012 | §6.1 | §2, §7 | §3.1 | `tasks.md` matriz |
| FR-013..FR-023 | §6.2 | §3.1, §7.8 | §3.1, §3.3, §4.2–4.5 | ídem |
| FR-024..FR-027 | §6.3 | §3.1 | §3.1, §3.3, §4.1 | ídem |
| FR-037..FR-048 | §6.4 | §1.4, §3.1–3.2 | §3.3, §4.2 | ídem |
| FR-049..FR-061 | §6.5 | §1.5–1.6, §4 | §3.3, §3.5, §4.3, §4.9 | ídem |
| FR-062..FR-076 | §6.6 | §3.4, §3.7, §5, §6 | §3.4, §3.6, §4.6 | ídem |
| FR-077..FR-085 | §6.7 | §2, §3.2, §5 | — | ídem |
| FR-086..FR-093 | §6.8 | §2, §6, §8 | §3.1, §3.3 | ídem |
| FR-094..FR-100 | §6.9 | — | §6 | ídem |
| FR-101..FR-112 | §6.10 | §1.3, §3.3–3.7 | §3.3, §4.7–4.8 | ídem |
| FR-113..FR-126 | §6.11 | §1.5, §2.2, §3.2–3.5, §4, §5.3, §6 | §3.1, §3.3, §3.5–3.6, §4.3–4.4, §4.9 | `tasks.md` matriz |
| FR-127..FR-130 | §6.12 | §7.9, §3.1, §5.1 | §3.3, §3.4, §7 | `tasks.md` matriz (T100–T103) |

FR-028..FR-036 están retirados por D-05/D-12 y no tienen tareas vigentes.

Criterios SC-001..SC-024: ver matriz de `tasks.md`.

## 9. Estado de verificación

| Afirmación | Estado |
|---|---|
| "Los hallazgos de código están corregidos." | **Falso.** Solo se corrigió documentación. |
| "Las pruebas pasan." | **No verificado.** No se ejecutaron. |
| "El esquema inicial está listo." | **No verificado.** |
| "El evento inicial está configurado." | **No.** Faltan nombre, fecha, hora, lugar, precio y capacidad. |
| "La Constitución no existe." | **Falso.** Existe. |
| "La enmienda está aprobada." | **Cierto en esta copia.** B-01 aplicada (v1.1.0); el original conserva v1.0.0. |
| "La SDD está aprobada." | **Falso.** Pendiente de auditoría independiente y decisiones. |
| "Los comportamientos del proveedor están confirmados." | **No.** V-01..V-07 pendientes (`research.md` R19). |
| Identificadores FR, NFR, SC, EC y T sin duplicados; sin referencias T inexistentes; dependencias de `tasks.md` sin ciclos. | Verificado por script en la corrección (lectura de archivos, sin ejecutar código del proyecto). Debe reverificarse en la revisión independiente. |
| Bloques de código Markdown balanceados y sin caracteres corruptos en los archivos de `002`. | Verificado por script en la corrección. |

## 10. Checklist para el revisor independiente

- [ ] ¿La tabla de transiciones (`data-model.md` §3.3.2) es completa y coherente con FR-113..FR-117?
- [ ] ¿El pago tardío se detecta por todos los caminos y nunca emite automáticamente?
- [ ] ¿El reproceso de notificaciones fallidas es seguro y no depende del proveedor?
- [ ] ¿Las puertas de `decisions.md` §5 son coherentes con las dependencias de `tasks.md`?
- [ ] ¿Alguna decisión del propietario aparece presentada como tomada?
- [ ] ¿La constitución v1.1.0 conserva todas las exclusiones vigentes y el original sigue en v1.0.0?
- [ ] ¿El scanner funciona la noche del evento con la venta cerrada? (Post-MVP, D-20: no bloquea el MVP.)
- [ ] ¿Los borradores son inaccesibles públicamente?
- [ ] ¿El checklist solo marca ítems con evidencia?

## 11. Archivos de esta especificación

```text
specs/002-multi-evento/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── contracts/
│   └── contracts.md
├── quickstart.md
├── tasks.md
├── traceability.md
├── decisions.md
├── constitution-amendment-proposal.md
├── operations.md
└── checklists/
    └── requirements.md
```

## 12. Conclusión

Esta actualización aborda los hallazgos de la matriz §4.5 (H-001..H-028), §4.6 (G-1..G-17) y §4.7 (N-01..N-03, E-01..E-30), y refleja las decisiones confirmadas (plataforma y base nuevas, sin promociones, B-01 aplicada). La evaluación corresponde a la revisión independiente; este documento no la reemplaza.

**Dictamen del autor**: documentación lista para **revisión independiente**. **No aprobada. No lista para implementación**: B-02, B-03 y B-05..B-08 abiertos, decisiones D-01..D-04, D-06..D-09 y D-14..D-19 pendientes, V-01..V-07 sin verificar, y ningún hallazgo de código implementado ni probado.

## 13. Tercera corrección documental (2026-11-06)

**Contradicciones corregidas** (referencias: `audit/DOCUMENTATION_AUDIT.md`):

- C-01: `research.md` R7 ya no propone `ticket_kind`; la mención residual a "pago/bonificado" describe el defecto del código viejo y no un requisito.
- C-09: `.ai/agents/backend.md` ya no declara `reserved_quantity` como fuente única de capacidad; remite a `data-model.md` §4.2–§4.3.
- C-02: `CLAUDE.md` pasó a ser un puntero a `AGENTS.md`; se eliminó la asignación fija de rol backend y el Markdown escapado.
- Duplicación: `.ai/agents/infrastructure.md` pasó a ser un puntero a `.ai/agents/infra.md`.
- Arquitectura: `.ai/architecture.md` contiene un resumen derivado, marcado como no-fuente-de-verdad.

**Decisiones del propietario registradas** en `decisions.md`: D-20 (scanner post-MVP, no bloqueante), D-21 (listado de compradores obligatorio en el MVP), D-22 (nombres de acompañantes opcionales), D-23 (sin registro manual de ingresos).

**Requisitos y contratos**: FR-127 a FR-130; `contracts.md` §3.1 (`companion_names`), §5.1 (`companion_name`) y §7.9 (compradores); `data-model.md` §3.4 (`tickets.companion_name`) y §7 (consulta de compradores).

**Tareas**: T100–T103; Fase 4 (scanner) marcada post-MVP.

**No cambia**: B-02, B-03 y B-05..B-08 siguen abiertos; B-04 y D-11 quedaron cerrados (2026-11-06, §14); D-01..D-04, D-06..D-09 y D-14..D-19 conservan su estado; V-01..V-07 siguen sin verificar; ningún hallazgo de código se considera implementado.

**Estado de verificación**: ver `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md`.

## 14. Aprobaciones del propietario (2026-11-06, segunda tanda)

| ID | Aprobación | Efecto |
|---|---|---|
| D-11 | Autenticación administrativa con **credencial única**: contraseña con hash seguro, sesión protegida y registro de operaciones. | `decisions.md` D-11; `spec.md` FR-104 y SC-015; `contracts.md` §1.5 y §7; `data-model.md` §3.9; `operations.md` §2.4; T023 desbloqueada de la decisión y sujeta solo a B-06. |
| B-04 | **Modelo de capacidad aprobado**: `capacity` como límite; disponibilidad `capacity - reserved_quantity - sold_quantity`; aprobar convierte la reserva en venta. | `spec.md` §6.2; `data-model.md` §4.2–§4.3; T014 y T021 desbloqueadas de B-04. |

- B-06 permanece **abierto**: falta que el propietario confirme el procedimiento de custodia y rotación (§2.4 de `operations.md`).
- B-03 (verificación concurrente en PostgreSQL) sigue abierto y es independiente de B-04.
- La SDD **no** se marca como aprobada: la revisión independiente (T009) y sus resultados son la condición para G-PREP.

## 15. Revisión independiente T009 (2026-11-08)

**Ejecución**: revisión dual ciega, dos rondas (revisión + re-verificación con libro mayor congelado de 20 hallazgos). Informe: `audit/T009-INDEPENDENT-REVIEW-REPORT.md`.

**Resultado**: los 20 hallazgos quedaron corregidos; la segunda ronda emitió veredicto **ESCALATED** y sus defectos nuevos también fueron corregidos.

### Ratificación independiente posterior

- `audit/T009-FINAL-RATIFICATION.md` registra **quince rondas** de ratificación con revisores frescos y lentes de gobernanza y ejecutabilidad.
- Todas emitieron veredicto **NO FAVORABLE**: ronda 1 con C-01..C-04 y O-01..O-19; ronda 2 con R2-01..R2-07; ronda 3 con R3-01..R3-11; ronda 4 con R4-01..R4-09; ronda 5 con R5-01..R5-14; ronda 6 con R6-01..R6-22; ronda 7 con R7-01..R7-18; ronda 8 con R8-01..R8-14; ronda 9 con R9-01..R9-16; ronda 10 con R10-01..R10-17; ronda 11 con R11-01..R11-20; ronda 12 con R12-01..R12-21; ronda 13 con R13-01..R13-16; ronda 14 con R14-01..R14-23.
- Todos esos hallazgos fueron corregidos en los documentos citados, salvo R14-11 (pendiente de aclaración del propietario). **No existe todavía una ratificación favorable del árbol corregido.**

**Efecto sobre puertas**: **G-PREP no se considera cumplida**. Falta una ratificación independiente favorable. Este registro no aprueba la SDD ni autoriza implementación, migraciones, despliegue ni venta.

**Archivos corregidos por T009**: los 12 de `specs/002-multi-evento/`, incluido este registro, y `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md`.

**Panel administrativo (US4, T100–T109)**: login y shell (T104), configuración y venta (T105), capacidad y métricas (T106), revisiones y reenvío (T107), auditoría y conciliación (T108), compradores (T100–T101) y suite frontend (T109). T107 (alcance MVP: listado, `annotate`, `close_review` y reenvío) integra la apertura de venta; sus acciones condicionadas y T108 (automatización) no la bloquean.

## 16. Decisiones del propietario (2026-11-26, cuarta ronda)

| ID | Decisión | Efecto |
|---|---|---|
| D-06 | Devoluciones solo por evento suspendido o postergado, a pedido y de entradas no usadas; completadas solo con confirmación de Mercado Pago; contracargos manuales. | FR-021, FR-111, FR-116, FR-131, EC-31, EC-32; `data-model.md` §3.1, §4.5, §4.8; `contracts.md` §3.5, §7.11; T048, T058, T110, T111. |
| D-16 | Enlace sin vencimiento por tiempo; vence pasada la fecha definitiva o con devolución confirmada. | FR-108, EC-34; `contracts.md` §5.1; T044. |
| D-17 | Máximo 5 por compra; sin límite acumulado ni verificación de identidad. | FR-017, FR-018, FR-107; T043. |
| D-18 | Solo medios de acreditación inmediata; lista concreta a verificar (V-02, V-03). | FR-118; T034. |
| B-08 | Reserva de 15 minutos; una compra vencida nunca se aprueba normalmente ni emite; cobro tardío confirmado → revisión y devolución. | FR-115, EC-25, EC-33; `data-model.md` §4.4, §4.8; `contracts.md` §3.5; T008, T041, T048, T049. |

**Pendientes derivados**: P-01..P-07 en `decisions.md` §7; el 2026-12-11 se resolvieron P-01, P-04, P-05 y P-07, y P-06 conservó el comportamiento por defecto. P-02 y P-03 se resolvieron el 2026-12-12 (D-29, D-30).
