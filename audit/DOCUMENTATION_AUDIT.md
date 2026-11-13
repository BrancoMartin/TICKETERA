# Auditoría documental — Festival Wachín MultiEvento

**Fecha**: 2026-11-06
**Alcance**: documentación del repositorio `Festival Wachin MultiEvento` (copia multi-evento)
**Modo**: solo lectura. No se modificó, movió, renombró ni eliminó ningún archivo existente. El único archivo escrito es este informe.
**Estructura**: 12 secciones (1–12). Si la plantilla solicitada usaba otros títulos, el contenido es reutilizable y solo requiere renombrar encabezados.

---

## 1. Alcance, método y limitaciones

### 1.1 Método

1. Inventario completo del árbol de trabajo (259 archivos, excluyendo `.git` y `node_modules`), con tamaño y líneas.
2. Lectura íntegra de los documentos de gobierno, instrucciones de agentes, constitución, SDD vigente (`specs/002-multi-evento`), SDD histórica (`specs/001-compra-entrada`) y del informe de auditoría previo.
3. Perfilado de la maquinaria Spec Kit (`.specify`, `.github/skills`, `.atl`) para separar lo generado por herramienta de lo escrito por el proyecto.
4. Verificación de referencias cruzadas y de contradicciones mediante búsqueda literal en los documentos (por ejemplo, `ticket_kind`, `docs/`, `.cursor`).
5. Comparación de las afirmaciones documentales contra el código y la configuración presentes en el repositorio.

### 1.2 Limitaciones declaradas

- **Engram reportó estado `degraded` (readiness)**. La memoria persistente no se usó como evidencia; todo hallazgo proviene de archivos del repositorio.
- No se ejecutaron pruebas, migraciones ni comandos de aplicación. Las afirmaciones sobre el comportamiento del código se limitan a lo que el propio código y la documentación declaran.
- No se abrieron archivos binarios ni cachés locales (ver §12.3).
- No se leyeron `.env` ni `backend/.env` por contener credenciales; solo se registró su existencia (ver riesgo R-06).
- No se verificaron hashes SHA256 de las plantillas frente a los manifiestos de Spec Kit (requeriría cálculo sobre los bytes; no se hizo).
- No se consultó red ni disponibilidad de versiones upstream.

---

## 2. Inventario documental

88 archivos de documentación y configuración documental. Tamaños en bytes.

### 2.1 Raíz

| Archivo | Bytes | Rol |
|---|---:|---|
| `AGENTS.md` | 2.865 | Instrucciones de OpenCode; modelo de trabajo vigente |
| `CLAUDE.md` | 985 | Instrucciones para Claude Code (heredado) |
| `informe-auditoria-SDD-music-god.md` | 53.433 | Auditoría independiente previa (2026-10-25), no versionada |
| `opencode.json` | 392 | Configuración de proveedor/modelo |
| `orca` | 0 | Archivo vacío sin propósito detectable en la raíz |

### 2.2 `.ai/` — instrucciones de agentes (14)

| Archivo | Bytes | Estado |
|---|---:|---|
| `context-protocol.md` | 6.952 | Completo; define jerarquía de fuentes de verdad |
| `agent-rules.md` | 2.342 | Completo; subordinado a la constitución |
| `architecture.md` | 451 | Stub intencional (4 líneas) que remite a `specs/002` |
| `workflow.md` | 0 | **Vacío** |
| `agents/backend.md` | 3.310 | 300 líneas, 67,7 % en blanco |
| `agents/frontend.md` | 2.729 | 244 líneas, 68,0 % en blanco |
| `agents/infra.md` | 2.305 | 196 líneas, 66,3 % en blanco |
| `agents/infrastructure.md` | 461 | 25 líneas; solapa con `infra.md` |
| `agents/orchestrator.md` | 2.368 | Formato normal |
| `agents/reviewer.md` | 2.654 | 236 líneas, 64,8 % en blanco |
| `agents/tester.md` | 2.424 | 224 líneas, 66,1 % en blanco |
| `workflows/bugfix.md` | 3.915 | Completo |
| `workflows/feature.md` | 3.906 | Completo |
| `workflows/review.md` | 4.281 | Completo |

### 2.3 `docs/` — 12 archivos, todos de 0 bytes

`00_GLOBAL_SDD.md`, `01_BUSINESS_RULES.md`, `02_SYSTEM_ARCHITECTURE.md`, `03_DATABASE_SDD.md`, `04_API_CONTRACT.md`, `05_PAYMENT_FLOW.md`, `06_TICKET_QR_SDD.md`, `07_FRONTEND_SDD.md`, `08_INFRASTRUCTURE_SDD.md`, `09_SECURITY_SDD.md`, `10_TESTING_SDD.md`, `11_AGENT_RESPONSABILITIES.md` (nota: el nombre tiene un error ortográfico).

`context-protocol.md:188` ya advierte: «`docs/` is currently empty (placeholder files). Do not treat those files as sources of truth».

### 2.4 `specs/002-multi-evento/` — SDD vigente (12)

| Archivo | Bytes | Rol |
|---|---:|---|
| `spec.md` | 62.789 | Requisitos (FR-001..FR-126, NFR, SC-001..SC-024, EC-01..EC-30). Estado: Draft, no aprobado |
| `plan.md` | 16.699 | Plan técnico y Constitution Check |
| `data-model.md` | 42.041 | Modelo de datos e invariantes |
| `research.md` | 33.646 | Decisiones técnicas y verificaciones V-01..V-07 |
| `tasks.md` | 26.255 | Tareas; ninguna completada |
| `traceability.md` | 22.892 | Trazabilidad 001→002 y hallazgos A-xx |
| `contracts/contracts.md` | 29.155 | Contratos de API |
| `quickstart.md` | 11.718 | Guía de validación futura |
| `operations.md` | 10.510 | Operación, perfiles y despliegue |
| `decisions.md` | 23.092 | Decisiones D-01..D-19 y fuente única de bloqueos (§5) |
| `checklists/requirements.md` | 9.133 | Checklist de calidad documental |
| `constitution-amendment-proposal.md` | 8.489 | Enmienda B-01, aprobada y aplicada |

### 2.5 `specs/001-compra-entrada/` — SDD histórica (7)

`spec.md` (18.538), `plan.md` (8.466), `data-model.md` (8.676), `research.md` (18.161), `tasks.md` (15.428), `quickstart.md` (6.749), `contracts/contracts.md` (9.354). Declarada registro histórico no reescribible.

### 2.6 Gobierno y maquinaria (39)

- `.specify/memory/constitution.md` (6.511) — **v1.1.0**, máxima autoridad.
- `.specify/`: 5 plantillas, 6 scripts PowerShell, 6 scripts Python, 2 manifiestos de integración, 2 archivos de workflow, 4 archivos de estado/CLI, 1 `.gitignore`, 1 pin de plantilla constitucional = 27.
- `.github/skills/`: 10 `SKILL.md` de Spec Kit, verbatim de upstream (autor `github-spec-kit`), sin personalización del proyecto.
- `.atl/`: `skill-registry.md` (7.788, generado) y `.skill-registry.cache.json` (64, solo huella).

---

## 3. Jerarquía de autoridad y huecos

Orden declarado y verificado:

1. `.specify/memory/constitution.md` v1.1.0 (ratificada 2026-09-04, enmendada 2026-10-29; B-01 aplicada solo en esta copia).
2. `.ai/agent-rules.md`.
3. `specs/002-multi-evento/spec.md`.
4. `specs/002-multi-evento/plan.md` y `data-model.md` (arquitectura y modelo).
5. `specs/002-multi-evento/tasks.md`.
6. Código.

Huecos de la jerarquía:

- **No hay copia de la constitución v1.0.0 en este repositorio.** El proyecto original conserva esa versión (declarado en `constitution-amendment-proposal.md` §8), pero aquí no existe el texto de referencia que la enmienda dice haber modificado. Sin él, la comparación v1.0.0→v1.1.0 solo puede hacerse contra la tabla resumen de la propuesta.
- **`.ai/architecture.md` está vacío a propósito** y remite a `specs/002`. Es correcto como puntero, pero deja tres posibles hogares para la arquitectura (§7).
- **`decisions.md` §5 es la única fuente de bloqueos** y los demás documentos delegan correctamente en ella. Consistencia verificada por referencias cruzadas.

---

## 4. Estado por área

| Área | Veredicto | Evidencia |
|---|---|---|
| Gobierno (constitución, `decisions.md`) | Coherente y actualizado | v1.1.0 coherente con la enmienda y con `traceability.md` |
| Instrucciones de agentes (`.ai`) | Coherente, con defectos de formato y una duplicación | 5 de 7 archivos de rol con ~66 % de líneas en blanco; `infra.md` vs `infrastructure.md` |
| Raíz (`AGENTS.md`, `CLAUDE.md`) | **Dos hogares de instrucciones** | `CLAUDE.md` escapa el Markdown (`\#`, `\-`) y fija rol backend |
| SDD vigente (`specs/002`) | Completa, no aprobada | Checklist: apta para revisión independiente; no apta para implementación ni venta |
| SDD histórica (`specs/001`) | Congelada, con notas obsoletas | `spec.md:8` afirma que 002 no reemplaza hasta cerrar B-01 (ya cerrado) |
| `docs/` | **Vacía por completo** | 12 archivos de 0 bytes |
| Maquinaria Spec Kit | Autoconsistente, no personalizada | `speckit_version 1.0.4`, integración `copilot`, scripts `py` |
| Registro de skills (`.atl`) | Generado, no portable | Rutas absolutas de usuario en `skill-registry.md:10-15` |
| Auditoría previa | Histórica y parcialmente superada | `informe-auditoria-SDD-music-god.md` (veredicto RECHAZADO, 2026-10-25) |

---

## 5. Contradicciones detectadas

### C-01 — Tipos de entrada bonificados: `research.md` vs modelo y alcance

- **Evidencia**: `specs/002-multi-evento/research.md:253` lista `tickets.ticket_kind (paid/bonus)` y `unit_price_snapshot`.
- **Contraevidencia**: `ticket_kind`, `unit_price_snapshot` y `bonus` **no aparecen** en `spec.md`, `data-model.md` ni `decisions.md` (búsqueda literal: 0 coincidencias). `spec.md` retiró FR-028..FR-036 y `D-05` declara promociones y entradas bonificadas fuera del MVP; `quickstart.md:242` exige «Sin promociones: no hay tabla, endpoint ni configuración».
- **Decisión que la resuelve**: ninguna nueva. `D-05` ya zanjó el punto; `research.md` R7 quedó desactualizado. Acción: actualizar R7, no reabrir alcance.

### C-02 — Dos hogares de instrucciones para agentes

- **Evidencia**: `CLAUDE.md:1,29,37-51` usa Markdown escapado y asigna «Backend, API, Database, Business logic, Authentication, Backend tests» como responsabilidad primaria. `AGENTS.md` y `CLAUDE.md` remiten ambos a `.ai/context-protocol.md` y `.ai/agent-rules.md`, pero solo `AGENTS.md` refleja el modelo de trabajo real (OpenCode principal, trabajo secuencial, especialistas opcionales).
- **Contraevidencia**: constitución v1.1.0, Principio IX (`constitution-amendment-proposal.md` §3.4): «No existe una distribución obligatoria de backend, frontend e infraestructura entre herramientas».
- **Decisión que la resuelve**: el propietario debe declarar si `CLAUDE.md` sigue en uso. Si no, reducirlo a un puntero a `AGENTS.md`; si sí, quitarle la asignación de rol y el escapado.

### C-03 — Nota histórica desactualizada en `specs/001`

- **Evidencia**: `specs/001-compra-entrada/spec.md:8` afirma que `002-multi-evento` «no está aprobada y no reemplaza este documento hasta que se cierre la enmienda constitucional (B-01)».
- **Contraevidencia**: `constitution-amendment-proposal.md:3-7,86-94` y `decisions.md` registran B-01 cerrado el 2026-10-29 con la v1.1.0 aplicada en esta copia.
- **Decisión que la resuelve**: determinar si la SDD histórica acepta una nota de procedencia de una línea o si permanece literalmente congelada. No afecta requisitos.

### C-04 — Modelo de tres herramientas en paralelo frente al modelo vigente

- **Evidencia**: `specs/001-compra-entrada/tasks.md:5-13` describe ejecución paralela con OpenCode + Claude + Cursor («En paralelo: Claude desarrolla backend... y Cursor avanza en UI»).
- **Contraevidencia**: `AGENTS.md` (trabajo secuencial, OpenCode como entorno principal) y Principio IX de la v1.1.0. Además `.cursor/rules/project.mdc` figura eliminado en Git.
- **Decisión que la resuelve**: ninguna si `001` se trata como historia. Riesgo real: usar `tasks.md` de 001 como plan de trabajo vigente. Mitigación documental, no de alcance.

### C-05 — Versión de PostgreSQL

- **Evidencia**: `specs/001-compra-entrada/quickstart.md:9` exige «PostgreSQL 14+». `specs/002-multi-evento/quickstart.md:23` exige PostgreSQL 16 (`postgres:16-alpine`).
- **Decisión que la resuelve**: `002` gobierna. No requiere decisión del propietario; requiere no citar `001` para entornos.

### C-06 — `docs/` como conjunto SDD paralelo nunca adoptado

- **Evidencia**: `docs/` propone 12 documentos temáticos (business rules, arquitectura, base de datos, API, pagos, QR, frontend, infraestructura, seguridad, testing, responsabilidades de agentes). Ninguno tiene contenido.
- **Contraevidencia**: `research.md:29` (H-025) declara que se creó `operations.md` en lugar de rellenar los 12 archivos; `tasks.md:349` (T094) dice «`docs/` solo si el propietario lo autoriza».
- **Decisión que la resuelve**: decisión del propietario entre eliminar `docs/` o habilitar T094 como relleno selectivo. Hoy el conjunto es ni fuente de verdad ni entregable autorizado.

### C-07 — Tres hogares para la arquitectura del sistema

- **Evidencia**: `.ai/architecture.md` (4 líneas, puntero), `docs/02_SYSTEM_ARCHITECTURE.md` (0 bytes) y `specs/002-multi-evento/plan.md` + `data-model.md` (contenido real).
- **Decisión que la resuelve**: declarar `plan.md` + `data-model.md` como canónicos (ya lo son en la práctica) y resolver el destino de los otros dos hogares junto con C-06.

### C-08 — Puntero de feature activo no versionado

- **Evidencia**: `.specify/feature.json` contiene `{"feature_directory":"specs/002-multi-evento"}`, pero `.specify/.gitignore:6` lo excluye.
- **Consecuencia**: en otro clon o en otro agente el proyecto activo se pierde y las herramientas Spec Kit pueden resolver la feature equivocada. Es por diseño de la herramienta, pero debe quedar explícito en la documentación de operación del repositorio.

### C-09 — Modelo de capacidad obsoleto en las instrucciones de agentes

- **Evidencia**: `.ai/agents/backend.md:179` afirma «`reserved_quantity` is the source of truth» y `:121` menciona «available capacity» sin fórmula.
- **Contraevidencia**: `specs/002-multi-evento/spec.md:284` define disponibilidad como `capacity - reserved - sold`; `data-model.md:53-54,76` separa `reserved_quantity` y `sold_quantity`; `data-model.md:395` aplica `reserved -= q, sold += q` en la aprobación.
- **Gravedad**: **alta**. No es un documento histórico: es la instrucción viva que un agente backend lee antes de escribir código. Un agente que siga `backend.md:179` reimplementará el defecto de conteo de capacidad que la SDD vigente corrige.
- **Decisión que la resuelve**: ninguna; el alcance ya está decidido en `002`. Acción: actualizar `backend.md` para citar el modelo de `data-model.md` en lugar de reproducirlo.

### C-10 — Ciclo de vida del `access_token`: decisión histórica frente a decisión pendiente

- **Evidencia**: `specs/001-compra-entrada/spec.md:201` decide que el token «nunca expira» y no se consume.
- **Contraevidencia**: `specs/002-multi-evento/spec.md:394` deja expiración y revocación pendientes de `D-16` y declara el riesgo **no aceptado**.
- **Decisión que la resuelve**: `D-16` (propietario). Hasta entonces, ningún documento debe presentar el token perpetuo como política vigente.

### C-11 — Contradicciones internas de la SDD histórica

Se registran como historia; **no deben corregirse** porque `001` está declarada read-only.

| # | Contradicción | Evidencia |
|---|---|---|
| 1 | `qr_token` «no se expone» pero la respuesta y el endpoint público lo usan | `contracts/contracts.md:189` frente a `:180,198-212`; mismo conflicto en `tasks.md:108` vs `:110-113` |
| 2 | Expiración «automática» frente a evaluación perezosa | `spec.md:281` frente a `:286-288`; `research.md:316` admite que sin webhook la reserva persiste |
| 3 | Métrica de email eliminada en la spec pero vigente en el plan | `spec.md:220-221` frente a `plan.md:30` |
| 4 | Límite «por persona» frente a límite «por transacción» | `spec.md:21` frente a `plan.md:44` y `data-model.md:71`; el sistema no almacena identidad del comprador |
| 5 | Origen de `event_id` indefinido | `data-model.md:77` lo excluye de Payment, pero `:179-180,193,204,215` lo usan |
| 6 | Estado de tareas: todas `[ ]` pero se declaran completadas | `tasks.md:264-278` frente a las casillas sin marcar; además falta T017 (salta de T016 a T018) |
| 7 | Modelo de capacidad internamente inconsistente | `spec.md:178` + `:287`: la disponibilidad contaría como libres entradas ya vendidas (`data-model.md:168-171`) |

---

## 6. Duplicaciones y solapamientos

| Par | Tipo | Lectura |
|---|---|---|
| `.ai/agents/infra.md` (196 líneas) / `.ai/agents/infrastructure.md` (25 líneas) | Duplicación real | Mismo rol, dos nombres. `infrastructure.md` es un resumen mínimo. Consolidar en uno |
| `docs/11_AGENT_RESPONSABILITIES.md` / `.ai/agents/*` | Solapamiento por diseño, sin contenido | `docs/` vacío; `.ai/agents` es la fuente real |
| `docs/*` (12) / `specs/002/*` | Solapamiento temático | Cada tema de `docs/` ya vive en un artefacto de `002` |
| `specs/001/*` / `specs/002/*` | Sucesión, **no** duplicación | Prohibido fusionar; `001` es registro histórico |
| `.specify/scripts/python/*` (6) / `.specify/scripts/powershell/*` (6) | Duplicación upstream intencional | Ambas variantes están fijadas por hash en el manifiesto; no tocar |
| `.atl/skill-registry.md` / `.github/skills/*` | Índice vs fuente | El registro indexa las skills; no es duplicado de contenido |
| `.atl/.skill-registry.cache.json` / `.atl/skill-registry.md` | No es duplicación | El JSON solo guarda una huella de 64 bytes |
| `backend/build/lib/*` / `backend/src/*` | Duplicación de código obsoleto | 12 archivos compilados antiguos en el árbol local (ignorados por `.gitignore`) |

---

## 7. Documentos vacíos, stubs y referencias rotas

| Hallazgo | Evidencia | Severidad |
|---|---|---|
| 12 archivos de `docs/` en 0 bytes | listado del árbol | Alta (ruido y falsa expectativa de cobertura) |
| `.ai/workflow.md` en 0 bytes | listado; el flujo real está en `.ai/workflows/*` | Media |
| `.ai/architecture.md` con 4 líneas | stub intencional correcto | Baja |
| `orca` (0 bytes) en la raíz | listado del árbol | Baja (archivo residual) |
| `.specify/extensions.yml` referenciado y ausente | citado en las 10 skills; cada una documenta «skip silently» | Baja (no-op intencional) |
| `.specify/.gitignore:9` regula `extensions/*/local-config.yml` sin existir `extensions/` | `.specify/.gitignore` vs listado | Baja |
| Skills invocan `python3` en Windows con `script: py` | skills (p. ej. `speckit-analyze/SKILL.md:69`) vs `.specify/init-options.json` | Media (fallo latente de ejecución) |
| `.cursor/rules/project.mdc` eliminado; Cursor aún citado | `git status` (`D`) y `specs/001/tasks.md:6-10` | Media |
| `informe-auditoria-SDD-music-god.md` no versionado | `git status`: `??` | Media (evidencia de auditoría fuera de control de versiones) |
| Entrada `scope` del workflow nunca se consume | `.specify/workflows/speckit/workflow.yml:38-41` vs `:43-78` | Baja |
| `feature.json` ignorado por Git | `.specify/.gitignore:6` | Media (§C-08) |

---

## 8. Trazabilidad SDD

- `specs/002-multi-evento` está **completa como documentación**: requisitos funcionales numerados (FR-001..FR-126 — hoy FR-130), no funcionales (NFR-001..NFR-012), criterios de éxito (SC-001..SC-024), casos borde (EC-01..EC-30), contratos, modelo, plan, operación, checklist y decisiones.
- El checklist declara, con evidencia por ítem, que la documentación es **apta para revisión independiente** y **no apta para implementación** (`checklists/requirements.md:124-126`).
- `tasks.md` no registra ninguna tarea completada. Las verificaciones del proveedor (V-01..V-07) siguen pendientes (T005) y el checklist marca pendientes T004, T009, T018, T024, T027, T091, T093, T094.
- Bloqueos y decisiones **al cierre de esta auditoría (2026-11-06, antes de la segunda tanda de aprobaciones)**: B-02..B-08 abiertos; D-01..D-04, D-06..D-09, D-11, D-14..D-19 pendientes; B-01 y D-05 cerrados. Posteriormente el propietario aprobó D-11 y B-04 (misma fecha): el estado vigente está en `decisions.md`.
- La trazabilidad 001→002 está documentada en `traceability.md`, incluido el estado de `docs/` vacío (A-23) y el informe de auditoría previo.
- **No existe** un documento que mapee requisitos → pruebas automatizadas reales; los criterios de salida de `quickstart.md` §6 son la única lista verificable y ninguno está marcado.

---

## 9. Coherencia con el código y la configuración

| Afirmación documental | Estado en el repositorio |
|---|---|
| `RESERVATION_TTL_MINUTES` aún no implementado | Confirmado por la propia documentación: `quickstart.md:56` señala el valor fijo en `backend/src/api/payments.py:115` |
| Una sola cabeza de Alembic | Existe una única migración: `alembic/versions/20260101_0001_initial.py` |
| Promociones fuera del MVP | Coherente en `spec.md`, `data-model.md`, `decisions.md`, `quickstart.md`; **solo** `research.md:253` lo contradice (C-01) |
| SDD histórica refleja el sistema original de un solo evento | Coherente: `001` describe Festival Wachín, 150 entradas, ARS 7.000, 7/11/2026 |
| Proyecto original intacto y separado | No hay rutas, imports ni datos del proyecto original en el árbol; coherente |
| Sin secretos versionados | `.env` y `backend/.env` existen en disco pero están cubiertos por `.gitignore`; no figuran en `git status` |
| Artefactos locales fuera de Git | `frontend/.npm-cache/` (81 archivos, >40 MB), `frontend/tsconfig.tsbuildinfo` (83 KB), `backend/.pytest_festival.db` (64 KB), `backend/build/lib/` (12 archivos) están presentes localmente |

Observación: la documentación del estado de implementación es honesta; el riesgo no es que mienta, sino que **`docs/` vacío y `CLAUDE.md` desactualizado** contradicen esa honestidad.

---

## 10. Riesgos documentales

| ID | Riesgo | Impacto | Mitigación posible |
|---|---|---|---|
| R-01 | `docs/` vacío sugiere una cobertura inexistente | Un agente o persona puede asumir que existe documentación de negocio, API o seguridad | Eliminar o poblar de forma autorizada (C-06) |
| R-02 | Dos hogares de instrucciones (`AGENTS.md` vs `CLAUDE.md`) | Comportamiento distinto según la herramienta; roles contradictorios | Consolidar en un solo punto de entrada (C-02) |
| R-03 | `specs/001/tasks.md` describe un plan de tres herramientas en paralelo | Alguien puede ejecutarlo como plan vigente | Nota de obsolescencia o archivo explícito (C-04) |
| R-04 | `research.md:253` contradice el alcance aprobado | Riesgo de implementar entradas bonificadas (`ticket_kind`) | Corregir R7 (C-01) |
| R-05 | `.atl/skill-registry.md` con rutas absolutas de usuario | No es portable entre máquinas ni agentes | Regenerar en cada entorno; no editarlo a mano |
| R-06 | `.env` y `backend/.env` presentes en disco | Exposición accidental si se comparte la carpeta | Verificar que siguen ignorados; nunca commitear |
| R-07 | Caché npm y artefactos de build en el árbol local | Ruido, tamaño y riesgo de leer código obsoleto (`backend/build/lib`) | Limpieza local manual (no forma parte de esta auditoría) |
| R-08 | Documentación completa pero sin aprobación | Puede citarse como si estuviera aprobada | Mantener visible el estado «no aprobado para implementación ni producción» |
| R-09 | Auditoría previa no versionada | Se pierde la evidencia del rechazo original | Incorporarla al control de versiones o archivarla formalmente |
| R-10 | `feature.json` no versionado | Herramientas Spec Kit pueden apuntar a la feature equivocada | Documentar el paso de inicialización por entorno |

---

## 11. Clasificación propuesta

Criterio: **CONSERVAR** = correcto y vigente; **ACTUALIZAR** = contenido válido con defectos concretos; **CONSOLIDAR** = fusionar en otro documento; **ARCHIVAR** = historia válida que no debe guiar trabajo nuevo; **POSIBLE ELIMINACIÓN** = sin contenido propio y sin función.

| Clasificación | Archivos |
|---|---|
| **CONSERVAR (57)** | `AGENTS.md`, `opencode.json`; `.ai/context-protocol.md`, `.ai/agent-rules.md`, `.ai/agents/orchestrator.md`, `.ai/workflows/{bugfix,feature,review}.md`; los 27 archivos de `.specify/`; los 10 `.github/skills/speckit-*/SKILL.md`; `.atl/.skill-registry.cache.json`; `specs/002-multi-evento/{spec,plan,data-model,tasks,traceability,decisions,operations,quickstart,constitution-amendment-proposal}.md`, `specs/002-multi-evento/contracts/contracts.md`, `specs/002-multi-evento/checklists/requirements.md` |
| **ACTUALIZAR (6)** | `.ai/agents/backend.md` (**contenido: modelo de capacidad obsoleto, C-09**, además de formato); `.ai/agents/frontend.md`, `.ai/agents/reviewer.md`, `.ai/agents/tester.md` (formato: ~66 % de líneas en blanco); `.atl/skill-registry.md` (rutas absolutas, regenerar); `specs/002-multi-evento/research.md` (R7, C-01) |
| **CONSOLIDAR (4)** | `CLAUDE.md` → puntero a `AGENTS.md`; `.ai/architecture.md` → mantener como puntero mínimo, sin duplicar `plan.md`; `.ai/agents/infra.md` + `.ai/agents/infrastructure.md` → un solo documento |
| **ARCHIVAR (8)** | `informe-auditoria-SDD-music-god.md`; los 7 archivos de `specs/001-compra-entrada/` |
| **POSIBLE ELIMINACIÓN (13)** | Los 12 archivos de `docs/` (0 bytes) y `.ai/workflow.md` (0 bytes) |

Notas de clasificación:

- **`specs/001-compra-entrada/` se clasifica completo como ARCHIVAR** por su estado declarado read-only, aunque su valor interno es heterogéneo: `spec.md`, `plan.md` y `data-model.md` son el **único registro en el repositorio de los datos originales del evento** (Festival Wachín, 07/11/2026 16:00, Villa Amelia, ARS 7.000, capacidad 150, máximo 5 por compra) y de la decisión histórica del token perpetuo; `tasks.md`, `quickstart.md` y `contracts/contracts.md` están superados y no deben usarse como referencia operativa. **Ningún archivo de `001` es candidato a eliminación**: hacerlo violaría `AGENTS.md:20,37` y `specs/002-multi-evento/spec.md:28`.
- **`docs/` y `.ai/workflow.md`** son los únicos candidatos a eliminación, y solo con autorización del propietario (C-06).
- Las 13 eliminaciones propuestas no se ejecutaron; esta auditoría es read-only.

---

## 12. Conteos y próximos pasos

### 12.1 Archivos analizados

| Área | Archivos | Bytes |
|---|---:|---:|
| Raíz | 4 | 57.675 |
| `.ai/` | 14 | 33.429 |
| `.specify/` | 27 | 100.519 |
| `.github/skills/` | 10 | 131.780 |
| `.atl/` | 2 | 7.852 |
| `docs/` | 12 | 0 |
| `specs/001-compra-entrada/` | 7 | 87.472 |
| `specs/002-multi-evento/` | 12 | 303.874 |
| **Total** | **88** | **722.601** |

### 12.2 Clasificación

| Clasificación | Cantidad |
|---|---:|
| CONSERVAR | 57 |
| ACTUALIZAR | 6 |
| CONSOLIDAR | 4 |
| ARCHIVAR | 8 |
| POSIBLE ELIMINACIÓN | 13 |
| **Total** | **88** |

### 12.3 Archivos no leídos

Se auditaron 88 documentos. Fuera del alcance documental quedaron 171 archivos del árbol (259 totales menos 88), de los cuales:

- **81** de `frontend/.npm-cache/` (caché de npm).
- **15** de `backend/build/` y `backend/src/festival_wachin_backend.egg-info/` (artefactos de build).
- **~50** de código y configuración de aplicación (`backend/src`, `backend/tests`, `frontend/src`, `alembic/`, Docker, `Caddyfile`, `package.json`, etc.), no documentales.
- **9** no leídos por ser binarios o datos: `frontend/public/favicon.ico`, 2 fuentes `.woff`, `backend/.pytest_festival.db`, `frontend/tsconfig.tsbuildinfo`, 2 logs de npm, `frontend/package-lock.json`.
- **2** no leídos por privacidad: `.env`, `backend/.env`.
- **1** archivo vacío sin función: `orca`.

Ningún archivo documental quedó sin leer. Las 12 secciones se basan en lectura directa salvo la maquinaria Spec Kit, donde el perfilado se complementó con verificación por subagente.

### 12.4 Próximos pasos sugeridos (no ejecutados)

Ordenados por gravedad:

1. **C-09 (alta)**: actualizar `.ai/agents/backend.md:179` para que no enseñe el modelo de capacidad de `001`; debe remitir a `specs/002-multi-evento/data-model.md`.
2. **C-01**: corregir `specs/002-multi-evento/research.md:253` para que no mencione `ticket_kind` ni entradas bonificadas.
3. **C-02**: decidir el destino de `CLAUDE.md` (puntero a `AGENTS.md` o instrucciones alineadas con el Principio IX).
4. **C-06/C-07**: decidir entre eliminar `docs/` o habilitar T094, y declarar `plan.md` + `data-model.md` como hogar canónico de la arquitectura.
5. Consolidar `infra.md` e `infrastructure.md` y corregir el doble espaciado de los cuatro archivos de rol restantes.
6. Incorporar `informe-auditoria-SDD-music-god.md` al control de versiones o a un archivo formal.
7. Cerrar `D-16` antes de que cualquier documento presente el token perpetuo como política (C-10).
8. Mantener la advertencia de estado: la SDD está completa como documentación, pero **no aprobada para implementación ni producción**.

---

*Fin del informe. No se modificó ningún archivo existente durante esta auditoría.*
