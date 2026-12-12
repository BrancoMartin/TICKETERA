# Implementation Plan: Plataforma de Ticketing Multi-Evento

**Branch**: `002-multi-evento` | **Date**: 2026-10-30 (actualización multi-evento; segunda corrección 2026-10-27; revisión T009 2026-11-08; decisiones D-06, D-16, D-17, D-18 y B-08 incorporadas 2026-11-26) | **Spec**: `specs/002-multi-evento/spec.md`
**Estado**: Plan propuesto para revisión. **No aprobado. No autoriza implementación.**
**Criterios de bloqueo**: `decisions.md` §5 (única fuente).

## Resumen

Se construye una plataforma multi-evento nueva, sobre una base de datos nueva, con un solo evento activo al inicio. El proyecto original no se modifica ni se migra. Los defectos conocidos del proyecto original se usan como lecciones y como evidencia de auditoría, no como base de código:

1. Los datos comerciales están dispersos entre la migración, el backend y el frontend.
2. La contabilidad de capacidad libera cupo al aprobar un pago (sobreventa).
3. El webhook no es atómico ni idempotente frente a entregas concurrentes y no verifica importe ni moneda.
4. El pago no guarda snapshot de precio.
5. No hay tratamiento definido para cobros posteriores al vencimiento de la reserva ni para estados del proveedor posteriores a la aprobación.

La solución propuesta define un esquema **event-centric** desde cero, con configuración persistida, snapshot, `reserved_quantity` + `sold_quantity` con `reservation_status` por compra, estados de pago completos (incluido `late_approved`), procesamiento único de estados del proveedor para webhook y reconciliación, outbox con lease y panel administrativo del propietario. Se mantiene FastAPI + PostgreSQL + Next.js, sin Redis, colas externas ni multi-tenant. Las promociones (2x1, códigos, bonificadas) están **fuera del MVP**.

## Technical Context

**Language/Version**: Python 3.11+ (backend), TypeScript + Next.js 14 Pages Router (frontend).

**Primary Dependencies**: FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL, httpx, qrcode, pydantic-settings; Next.js 14, React 18, Tailwind CSS, jsQR. Sin nuevas dependencias de infraestructura. Un runner de pruebas de frontend se incorpora en una tarea separada.

**Storage**: PostgreSQL. Esquema inicial: `events`, `payments`, `tickets`, `webhook_events`, `email_outbox`, `event_audit_log`, `payment_events`. Sin tabla de promociones.

**Testing**: pytest; PostgreSQL real descartable para concurrencia, locks, constraints y migraciones (FR-106); frontend con runner a definir; E2E con sandbox.

**Target Platform**: Linux VPS con Docker Compose; perfiles `local`, `test`, `staging`, `production` (FR-124).

**Performance Goals**: disponibilidad e inicio de compra < 500 ms p95; validación de QR < 500 ms p95 cuando el scanner exista (post-MVP, D-20).

**Constraints**: principios de la Constitución v1.1.0; sin multi-moneda, multi-organizador ni asientos; sin promociones; sin migraciones sobre producción durante el desarrollo.

**Scale/Scope**: MVP con un evento activo (nombre, fecha, lugar, precio y capacidad pendientes), máximo 5 entradas por compra. Panel administrativo solo del propietario con credencial única y contraseña con hash (D-11, resuelta el 2026-11-06).

## Constitution Check

*GATE: debe pasar antes de implementar. Re-check después del diseño.*

### Resultado: **PASA el alcance; quedan bloqueos técnicos y de seguridad**

La Constitución vigente es **v1.1.0** (ratificada 2026-09-04, enmendada 2026-10-29) y está versionada. La enmienda **B-01 está aplicada en esta copia**: define la plataforma multi-evento con un evento activo inicial, excluye promociones del MVP y reemplaza la organización fija de herramientas por el modelo OpenCode.

| Gate | Estado | Observación |
|---|---|---|
| I. Simplicidad y alcance | PASA | Multi-evento con un evento activo; sin marketplace ni multi-organizador. |
| II. Spec-First | PASA | Artefactos previos a la implementación. |
| III. Mobile-First | PASA | — |
| IV. Backend como fuente de verdad | PASA y se refuerza | — |
| V. Pago confirmado antes de emitir | PASA y se refuerza | Verificación de importe/moneda; pago tardío sin emisión automática. |
| VI. Tickets de uso único | PASA y se refuerza | Contexto de evento. |
| VII. Seguridad por defecto | **NO PASA en el estado actual** | Credenciales en archivos versionados (B-02); la autenticación administrativa ya tiene mecanismo (D-11), pero falta el procedimiento de custodia y rotación (B-06/T006). |
| VIII. Idempotencia | **NO PASA en el estado actual** | El webhook implementado no es atómico. El diseño lo corrige. |
| IX. OpenCode | PASA | Trabajo secuencial, modelos alternables, revisión de cambios críticos. |
| X. Testing | PASA condicional | PostgreSQL real y pruebas concurrentes exigidas. |
| XI. No asumir funcionalidades | PASA | Decisiones del propietario explicitadas como pendientes. |
| XII. Simplicidad operativa | PASA | Un evento activo; sin infraestructura no justificada. |

**Acción obligatoria**: cerrar B-02 (credenciales) y B-06 (procedimiento de custodia y rotación de la credencial administrativa ya definida en D-11) antes de implementar las partes afectadas. B-01, B-04 y D-11 ya no bloquean.

## Arquitectura propuesta

### Principios de diseño

1. Evento como raíz de configuración y negocio.
2. Snapshot inmutable de la compra.
3. Capacidad con dos contadores y `reservation_status` por compra; disponibilidad = `capacity - reserved - sold`.
4. **Un único algoritmo** para aplicar estados verificados del proveedor (webhook, reconciliación y barrido), con lock de la compra y transiciones condicionales (`data-model.md` §4.3).
5. Idempotencia del negocio por lock + condiciones + unicidad; el registro de notificaciones solo audita y reconoce duplicados ya procesados.
6. Recuperación sin depender del proveedor: reconciliación manual y barrido.
7. Configuración sin despliegue, panel administrativo del propietario con credencial única, hash seguro, sesión protegida y auditoría (D-11).
8. Modelo multi-evento con un evento activo; marketplace y multi-organizador fuera del MVP.

### Diagrama lógico

```text
Comprador
  └─ Next.js (evento, checkout, ticket, scanner)
        └─ FastAPI /v1
              ├─ EventCatalogService
              ├─ PricingService
              ├─ CapacityService (reserva/liberación)
              ├─ PaymentService (inicio, preferencia, estado público)
              ├─ WebhookIntake (firma, registro, reproceso)
              ├─ ProviderStateProcessor (algoritmo único §4.3)
              ├─ ReconciliationService (manual + barrido)
              ├─ ReviewService (resolución de revisiones)
              ├─ TicketIssuanceService
              ├─ EmailOutboxService (lease, reintentos)
              ├─ ScannerService (validation_enabled, uso único)
              └─ AdminConfigService (auditoría)
                    └─ PostgreSQL
Mercado Pago ── webhook ──> FastAPI
SMTP/proveedor <── EmailOutbox
```

### Componentes

| Componente | Responsabilidad | Tareas |
|---|---|---|
| `EventCatalogService` | Datos públicos de eventos publicados; disponibilidad. | T019, T026, T080 |
| `PricingService` | Cálculo y snapshot. | T020 |
| `CapacityService` | Reserva y liberación condicionadas. | T021, T022 |
| `PaymentService` | Inicio, preferencia, estado público. | T033, T034, T046 |
| `WebhookIntake` | Firma, `webhook_events`, reproceso. | T035, T040 |
| `ProviderStateProcessor` | Tabla de transiciones, conversión a venta, `late_approved`. | T036, T039 |
| `ReconciliationService` | Reconciliación manual y barrido. | T041, T049 |
| `ReviewService` | Acciones de revisión. | T048 |
| `TicketIssuanceService` | Emisión idempotente. | T037 |
| `EmailOutboxService` | Encolado, lease, reintentos, reenvío. | T038, T042 |
| `ScannerService` (backend implementado el 2026-12-11, D-20 modificada) | Validación por evento. | T060, T061 |
| `AdminConfigService` | Configuración y correcciones auditadas. | T023, T024, T025, T064 |
| `BuyerDirectoryService` | Listado paginado de compradores; email enmascarado y revelado auditado. | T100, T101 |

### Flujo de compra

```text
1. GET /v1/events/{slug}               -> evento publicado (borrador: 404)
2. POST /v1/payments/start             -> transacción: reserva + pago pending/held
                                          fuera: preferencia con vigencia <= expires_at
3. Mercado Pago procesa
4. POST /v1/webhooks/mercado-pago      -> firma -> registro -> consulta al proveedor
                                          -> ProviderStateProcessor (transacción única)
5. EmailOutbox envía (lease)
6. Comprador abre /ticket/{access_token}
7. Scanner valida con evento (validation_enabled)
Recuperación: reconciliación manual y barrido aplican el mismo procesador.
```

### Estados

- **Payment**: tabla completa en `data-model.md` §3.3.2 (`pending`, `in_process`, `approved`, `expired`, `rejected` histórico, `late_approved`, `partially_refunded`, `refunded`, `in_mediation`, `charged_back`). `review_required` es ortogonal y nunca habilita emisión.
- **Ticket**: `active → used`; `active → cancelled` por devolución **confirmada** por Mercado Pago (D-06: invalida el QR y libera el cupo una sola vez); `active|used → cancelled` por corrección administrativa auditada; nunca vuelve a `active`.
- **Event `sales_status`**: `draft → scheduled → on_sale ⇄ paused → closed`; `cancelled` terminal. "Agotado" es derivado (`available = 0`), no un estado: si se libera capacidad, la venta continúa. `validation_enabled` es independiente.

### Evolución del modelo de datos

El esquema inicial se crea desde cero según `data-model.md` §6, sin importar datos del proyecto original (D-10). El evento inicial se carga desde el panel cuando el propietario confirme sus datos (T015).

### Evolución de la API y compatibilidad

- `event_slug` en el inicio de compra; en el MVP hay un solo evento activo.
- Scanner siempre con contexto de evento; sin contexto responde `409 EVENT_CONTEXT_REQUIRED`.
- `GET /v1/tickets/{access_token}` sin email completo ni `qr_token`; QR por `access_token`.
- La plataforma nueva no implementa la funcionalidad legacy (solo un rechazo sin contexto de evento); el proyecto original conserva sus rutas (D-13).

## Fases

Las puertas están en `decisions.md` §5; las dependencias en `tasks.md`.

| Fase | Contenido | Puerta mínima |
|---|---|---|
| 0 | Decisiones y operaciones humanas (T001–T003, T006–T008), revisión documental (T009), preparación (T004, T005). | G-DOC / G-PREP |
| 1 | Fundaciones de datos y dominio (T010–T027). | G-PREP para T010; G-IMPL para el resto |
| 2 | Compra, pago, emisión, recuperación (T030–T049). | G-IMPL |
| 3 | Confiabilidad y pruebas concurrentes (T050–T059). | G-IMPL |
| 4 | Scanner y corrección de entradas (T060–T064). T060–T063 **post-MVP** (D-20); el 2026-12-11 se implementó el backend (T060, T061, T063) y la pantalla T062 queda para la etapa de frontend; T064 en el MVP. | G-IMPL |
| 5 | Retirada: promociones fuera del MVP (no se ejecutan). | — |
| 6 | Aislamiento multi-evento y panel (T080–T086), después de estabilizar US1, US2 y US5 (US3 es post-MVP, D-20). | G-IMPL |
| 7 | Validación final y go/no-go (T090–T095). | G-IMPL; T095 en G-VENTA |
| 8 | Panel: login y shell, configuración y venta, capacidad y métricas, revisiones y reenvío, auditoría y conciliación, compradores y acompañantes (T100–T109). **MVP** (D-21..D-23; T107 alcance MVP integra la apertura de venta; sus acciones condicionadas y T108 no la bloquean). | G-IMPL |

## Criterios de salida antes de vender (no negociables)

1. `reserved_quantity + sold_quantity <= capacity` bajo concurrencia en PostgreSQL (SC-008).
2. Aprobar convierte la reserva en venta; nunca libera capacidad (FR-019).
3. Webhook atómico e idempotente, con reproceso de notificaciones fallidas (SC-006, SC-020).
4. Verificación de referencia, importe y moneda contra el snapshot (SC-014).
5. Preferencia y verificación desde el snapshot, con vigencia alineada a la reserva (FR-024..FR-027, FR-118).
6. Pago tardío detectado sin emisión automática ni cambio de capacidad (SC-019).
7. Matriz de estados del proveedor probada (SC-007, SC-021).
8. Reconciliación manual y barrido funcionando e idempotentes (FR-101, FR-119).
9. Outbox con lease y reintentos (SC-016, SC-022).
10. Rate limiting verificado en compra, ticket y administración (el scanner es post-MVP, D-20).
11. B-02 cerrado según su criterio único; SC-017 verificado.
12. Esquema inicial probado en PostgreSQL aislado; tipo de `payments.status` alineado; una cabeza (SC-018, B-05).
13. `operations.md` completo con procedimientos verificados.
14. Condiciones de G-VENTA (`decisions.md` §5).
15. Alcance MVP de D-21/D-22 verificado end-to-end: listado de compradores con búsqueda `q`, panel de revisión con listado, `annotate`, `close_review`, `mark_refund_requested` y reenvío de email (T107), revelado auditado de datos personales y captura de acompañantes (aceptaciones de T100, T101, T102, T107 alcance MVP y T109).

El scanner (SC-009, SC-010, SC-024) es post-MVP por D-20 y no integra estos criterios de salida.

## Recuperación y administración

- **Reconciliación** (`contracts.md` §3.3): cualquier estado; mismo algoritmo que el webhook; idempotente; auditada.
- **Barrido** (FR-119): comando idempotente para notificaciones en `error` y compras recientes no resueltas.
- **Revisiones** (`contracts.md` §3.5): acciones auditadas; `issue_tickets` **no habilitada** (B-08: nunca hay emisión tardía; responde `409 PAYMENT_STATE_CONFLICT`); `mark_refund_requested` habilitada por D-06 para `late_approved` o para pagos con tickets no usados de un evento suspendido o postergado. Solo se devuelve a quien reclama; nunca hay devolución masiva ni automática.
- **Estado de realización** (`contracts.md` §7.11, FR-131, T110): marca manual de `suspended`/`postponed`, independiente de `sales_status`; no cancela tickets ni libera capacidad.
- **Devolución confirmada** (D-06, T058): solo la confirmación de Mercado Pago cancela la entrada y libera el cupo; contracargos y disputas se gestionan manualmente (registro y alerta).
- **Corrección de entradas** (`contracts.md` §3.7): decisión explícita de liberar capacidad por entrada.
- **Administración**: panel del propietario con credencial única, distinta de la del scanner (D-11, resuelta): contraseña con hash Argon2id (o bcrypt ≥ 12) en el entorno, cookie de sesión `HttpOnly`/`Secure`/`SameSite=Strict`, renovación al autenticar y auditoría de cada cambio. La implementación queda sujeta al cierre de B-06 (T006).
- **Límite por compra**: `max_tickets_per_purchase` validado en backend. No hay bonificadas (D-12 fuera del MVP). El límite por persona no existe (D-17).
- **Token de acceso**: controles de FR-108. D-16 (resuelta): sin vencimiento por tiempo mientras el evento esté vigente; deja de permitir el acceso pasada la fecha definitiva (P-04 resuelto el 2026-12-11: fin del día siguiente a la fecha del evento, en su zona horaria) o con la entrada cancelada. No existe revocación administrativa general.

## Seguridad

- Secretos solo por entorno; perfiles con validación de arranque (FR-124); sandbox fuera de producción (FR-125).
- Comparación en tiempo constante; credenciales separadas para scanner y administración.
- Webhook con firma obligatoria fuera de `local`; consulta del pago real.
- QR con token opaco servido por `access_token`.
- Headers `no-store`, `no-referrer`; sin PII ni tokens en logs.
- Rate limiting en compra, ticket y administración (scanner post-MVP, D-20).

## Estrategia de pruebas

| Nivel | Qué cubre | Condición |
|---|---|---|
| Unitario | Pricing, verificación contra snapshot, transiciones | Sin DB o PostgreSQL |
| Contrato | Payloads, errores, auth | PostgreSQL |
| Integración | Compra → webhook → tickets → outbox | MP mockeado |
| Concurrencia | Capacidad, webhooks, vencimiento vs. aprobación | **PostgreSQL, no SQLite** |
| Esquema inicial | Creación, downgrade/upgrade, constraints | Base descartable |
| E2E | Flujo completo y pago tardío | Sandbox |
| Panel administrativo | Login, configuración, venta, capacidad, revisiones, reenvío, auditoría, listado de compradores, enmascarado y revelado auditado | PostgreSQL |

## Riesgos y mitigaciones

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Sobreventa | Crítico | `reservation_status`, contadores, invariantes, pruebas concurrentes. |
| Tickets duplicados | Crítico | Lock, transiciones condicionales, unicidad de secuencia. |
| Cobro sin entrada por pago tardío | Crítico | `late_approved`, alerta, revisión, barrido; preferencia alineada; D-18 (solo acreditación inmediata); B-08 (nunca emite ni ocupa capacidad; el administrador gestiona la devolución). |
| Notificación perdida o fallida | Alto | Reproceso de `error`, barrido, reconciliación. |
| Estados del proveedor no contemplados | Alto | Mapeo completo, `UNKNOWN_PROVIDER_STATUS`, verificación V-01. |
| Credenciales expuestas | Crítico | B-02, T018. |
| Esquema inicial inconsistente | Alto | Migraciones versionadas, verificación en PostgreSQL, aborto ante ambigüedad. |
| Email trabado | Medio | Lease del outbox. |
| Scanner inutilizable la noche del evento | Alto | `validation_enabled` independiente de la venta. |
| Exposición de borradores | Medio | 404 público. |
| Marketplace se adelanta | Medio | Dependencias de T080; un solo evento activo. |

## Constitution Check post-diseño

El diseño refuerza IV, V, VI, VIII, IX, X y XII y mantiene III. Persisten **dos** bloqueos técnicos:

1. **VII**: credenciales en archivos versionados; requiere B-02 y T018, y el cierre de B-06 (procedimiento de custodia y rotación de la credencial ya definida en D-11).
2. **VIII**: el webhook implementado no es atómico; el diseño lo corrige y las pruebas concurrentes lo verifican.

El alcance (I y XII) ya no está en conflicto: la constitución v1.1.0 lo permite. El plan puede declararse listo para revisión independiente, no para implementar.

## Complexity Tracking

| Decisión | Por qué | Alternativa rechazada |
|---|---|---|
| `event_id` en `payments` ahora | Evita una migración ambigua posterior. | Resolver por el ticket. |
| `sold_quantity` + `reservation_status` | Corrige sobreventa y permite liberar una sola vez. | Solo `reserved_quantity`. |
| Estados de pago completos | Evita forzar mediación, contracargo y pago tardío dentro de `refunded`/`rejected`. | Estados mínimos. |
| Snapshot | No retroactividad. | Recalcular desde el evento. |
| `email_outbox` con lease | Reintentos y recuperación tras caída. | Envío post-commit. |
| `webhook_events` | Auditoría y reconocimiento de duplicados. | Solo estado del pago. |
| Barrido de reconciliación | Recuperación sin depender del proveedor. | Solo reconciliación manual. |

## Artefactos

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
├── operations.md
├── constitution-amendment-proposal.md
└── checklists/
    └── requirements.md
```

`tasks.md` es la única fuente para ejecutar implementación, sujeta a las puertas de `decisions.md` §5.
