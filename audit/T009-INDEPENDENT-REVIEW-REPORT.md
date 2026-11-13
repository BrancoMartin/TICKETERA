# T009 — Informe de revisión independiente de la SDD

**Proyecto**: Festival Wachín MultiEvento
**Rama**: `feature/multi-evento`
**Fecha de ejecución**: 2026-11-08
**Objeto revisado**: `specs/002-multi-evento/` (12 archivos) + `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md`
**Naturaleza**: registro de una revisión adversarial independiente. **No** aprueba la SDD, **no** cierra G-PREP por sí solo y **no** autoriza implementación ni venta.

---

## 1. Alcance y límites

| Aspecto | Detalle |
|---|---|
| Documentos leídos | `spec.md`, `plan.md`, `data-model.md`, `contracts/contracts.md`, `tasks.md`, `traceability.md`, `research.md`, `quickstart.md`, `operations.md`, `decisions.md`, `checklists/requirements.md`, `constitution-amendment-proposal.md`, `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md`. |
| Autoridad aplicada | `constitution.md` v1.1.0 > `.ai/agent-rules.md` > `spec.md` > plan/data-model > tareas > código; bloqueos solo desde `decisions.md` §5. |
| Fuera de alcance | Código, migraciones, base de datos, despliegue, `specs/001-compra-entrada/` (historia read-only). |
| Modo | Solo lectura. Los revisores no modificaron archivos; las correcciones las aplicó el orquestador. |
| Límite de verificación | Contraste documental estático. No se ejecutaron pruebas, migraciones, builds ni consultas. |

**Contexto de estado usado por los revisores**: D-11 y B-04 aprobadas por el propietario el 2026-11-06; D-20..D-23 resueltas; abiertos B-02, B-03, B-05..B-08 y D-01..D-04, D-06..D-09, D-14..D-19.

---

## 2. Método

Revisión dual ciega con dos jueces adversariales independientes (`jd-judge-a`, `jd-judge-b`), mismo objeto y mismo pliego, sin acceso al razonamiento del otro y sin capacidad de edición. Formato de salida: JSON estricto con hallazgos, severidad y veredicto.

- **Ronda 1**: revisión abierta del conjunto documental. Cada juez reportó hallazgos con archivo:línea.
- **Corrección 1**: se corrigieron solo los hallazgos severos coincidentes y los deterministas verificables.
- **Ronda 2**: re-verificación acotada contra un libro mayor congelado de 20 hallazgos (F1..F20) + búsqueda de defectos nuevos introducidos por las correcciones.
- **Corrección 2**: se corrigieron los hallazgos confirmados de la ronda 2.

**Límite del método**: dos rondas de corrección y re-juicio. No se ejecutó una tercera ronda, por lo que las correcciones de la segunda tanda **no fueron re-juzgadas** por un tercero. Esa ratificación queda pendiente y es la razón del veredicto de §8.

> **Actualización posterior (2026-11-13)**: la ratificación pendiente se ejecutó en `audit/T009-FINAL-RATIFICATION.md`, con quince rondas de revisores frescos; todas emitieron veredicto no favorable y sus hallazgos fueron corregidos salvo R14-11, pendiente de aclaración del propietario. G-PREP sigue no cumplida.

---

## 3. Hallazgos de la ronda 1 y resolución

Consenso de ambos jueces (severos):

| # | Hallazgo | Corrección aplicada |
|---|---|---|
| 1 | `spec.md` §1.4 condición 7 permitía el MVP sin scanner pero citaba requisitos de escaneo. | Condición 7 reescrita sobre FR-064..FR-068 (vista del ticket); se declaró explícitamente que lo único postergado son FR-069..FR-072, FR-121, FR-123, SC-009, SC-010 y SC-024. |
| 2 | `tasks.md` T090 dependía de T063 (scanner); T092 de T060; T093 exigía escaneo. | T090 depende de T064; T092 sin T060; T093 es E2E sin paso de escaneo y su aceptación cita SC-012 sin escaneo (D-20). |
| 3 | `traceability.md` §6/§7/§12/§13 conservaban estados viejos. | B-04 y D-11 cerrados; abiertos reducidos a B-02, B-03 y B-05..B-08; dictamen de §12 y §13 alineados. |
| 4 | `checklists/requirements.md` con rango FR viejo, B-04 abierto, "mecanismo pendiente" y D-11 pendiente. | Rango FR-001..FR-130; bloqueantes actualizados; D-11 marcada resuelta; veredicto de G-IMPL reescrito. |
| 5 | FR-127..FR-130 ausentes de las matrices. | Fila añadida en `traceability.md` §8 y en la matriz de `tasks.md` (T100–T103), con nota de FR retirados. |
| 6 | `research.md` R1 describía backfill histórico y definía mal `sold_quantity`. | R1 reescrito: esquema desde cero, contadores en 0; `sold_quantity` incluye canceladas que no liberaron capacidad. |
| 7 | `research.md` usaba `ticket_id` donde el contrato devuelve `ticket_ref`. | Corregido a `ticket_ref`. |
| 8 | `quickstart.md` exponía `ADMIN_CREDENTIAL` en claro. | Reemplazado por `ADMIN_CREDENTIAL_HASH=<hash-de-prueba-generado-localmente>`. |
| 9 | `operations.md` atribuía la elección de proveedor a D-19. | D-19 limitada a retención/RPO/RTO/backups; la elección de proveedor queda como decisión de infraestructura sin ID. |
| 10 | `constitution-amendment-proposal.md` declaraba todo abierto y omitía B-04/D-11. | §1 y §8 actualizados con el estado real. |

Hallazgos severos de un solo juez, verificados de forma determinista y corregidos:

| # | Hallazgo | Corrección aplicada |
|---|---|---|
| 11 | `data-model.md` `events.name` NOT NULL contra el borrador con `name: null` de `contracts.md` §7.1. | `name` nullable, obligatorio para publicar. |
| 12 | Sin endpoints de login/logout/sesión pese a D-11. | Nuevo `contracts.md` §7.10. |
| 13 | `reveal_email` no exigía motivo. | Exige `reason` no vacío y auditoría de `buyer_email_revealed`. |
| 14 | Los nombres de acompañantes no se persistían antes de aprobar. | `payments.companion_names` JSONB como snapshot (D-22). |
| 15 | T011 creaba migración sin resolver la existente `20260101_0001_initial.py`. | T011 ordena retirar o reemplazar esa migración y evitar una segunda cabeza. |
| 16 | D-06 marcada "Decidido" sin fecha ni evidencia. | Ficha de D-06 reescrita: **abierta**, sin confirmación registrada, con comportamiento seguro vigente. |
| 17 | D-20 postergaba un rango FR que incluye requisitos MVP. | Rango reducido a FR-069..FR-072, FR-121 y FR-123. |
| 18 | B-06 "Depende de D-11" con D-11 resuelta. | "Resta el procedimiento de custodia y rotación (T006)". |
| 19 | Referencias de capacidad a `spec.md` §6.1 (identidad) en vez de §6.2. | Corregidas en `decisions.md`, `traceability.md`, `checklists/requirements.md` y el informe final. |
| 20 | `spec.md` §15 y el informe final afirmaban D-11/B-04 abiertos. | §15 actualizado; informe final reescrito (§3–§6, §9 y §10 de este documento). |

---

## 4. Ronda 2 — verificación del libro mayor

Resultado consolidado de los dos jueces sobre F1..F20:

| Estado | Hallazgos |
|---|---|
| FIXED | F1, F2, F3, F5, F6, F7, F8, F9, F10, F11, F12, F13, F14, F15, F17, F18 |
| PARTIAL (corregidos después de la ronda 2) | F4, F16, F19, F20 |

Detalle de los parciales y su cierre:

- **F4** — `checklists/requirements.md` seguía componiendo G-IMPL con B-02 como bloqueante de implementación. **Corregido**: el veredicto remite a `decisions.md` §5 como fuente única y distingue bloqueantes por puerta.
- **F16** — D-06 afirmaba confirmación del propietario sin fecha ni evidencia. **Corregido**: la ficha declara la decisión abierta.
- **F19** — el informe final citaba §6.1 para capacidad. **Corregido**: referencia a §6.2 en todos los documentos.
- **F20** — el informe final mantenía D-11/B-04 abiertos. **Corregido**: §1, §4 y §6 del informe reflejan las aprobaciones del 2026-11-06.

---

## 5. Defectos nuevos detectados en la ronda 2 y corregidos

| Severidad | Ubicación | Defecto | Corrección |
|---|---|---|---|
| Severo | `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md` §10 | Veredicto "READY" y frase "el desarrollo puede comenzar", en contradicción con el resto de la SDD y con G-PREP. | Veredicto reemplazado por "READY FOR OWNER REVIEW — NOT APPROVED FOR IMPLEMENTATION OR SALE" con tabla de puertas. |
| Severo | mismo informe, §1/§5/§6 | D-11 y B-04 descritos como abiertos; B-06 dependiente de D-11. | Actualizados a resueltos/cerrados. |
| Severo | mismo informe, §10 | Condiciones de G-VENTA recompuestas, omitiendo B-03, B-05, B-06, D-16, D-19 y T095. | Condiciones restituidas desde `decisions.md` §5. |
| Severo | `spec.md` §15 | Citaba `audit/T009-INDEPENDENT-REVIEW-REPORT.md` cuando el archivo no existía. | Este informe lo crea; la referencia ahora resuelve. |
| Advertencia | `spec.md` FR-128 | Fundaba el acceso al email completo en D-19 (retención) en vez de D-21. | Reescrito: regla de acceso en D-21, conservación del registro en D-19. |
| Advertencia | `tasks.md` T080/T083/T084 | Dependencias en T061/T063, tareas del scanner post-MVP. | Dependencias eliminadas o reemplazadas por tareas MVP. |
| Advertencia | `constitution-amendment-proposal.md` §4 | "No cierra B-02 a B-08" sin notar B-04. | Nota de B-04/D-11 aprobadas el 2026-11-06. |
| Advertencia | `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md` C-06 | Citaba "D-24 propuesta", decisión inexistente. | Reemplazado por autorización del propietario sin ID asignado. |

---

## 6. Archivos modificados por esta revisión

`specs/002-multi-evento/`: `spec.md`, `plan.md`, `data-model.md`, `contracts/contracts.md`, `tasks.md`, `traceability.md`, `research.md`, `quickstart.md`, `operations.md`, `decisions.md`, `checklists/requirements.md`, `constitution-amendment-proposal.md`.
`audit/`: `FINAL_DOCUMENTATION_READINESS_REPORT.md` (actualizado) y este informe (nuevo).

Sin cambios: código, migraciones, base de datos, `specs/001-compra-entrada/`.

---

## 7. Residuos conocidos (no corregidos, con motivo)

| Residuo | Motivo |
|---|---|
| `operations.md` §1 menciona una "decisión de infraestructura pendiente (sin ID asignado)". | No se le asigna ID para no inventar una decisión del propietario; `decisions.md` sigue siendo la fuente única y no la registra. |
| `specs/001-compra-entrada/spec.md` aparece modificado (2 líneas) en el árbol de trabajo. | Cambio **preexistente**, no atribuido a esta ronda. `001` es historia read-only: revertirlo o aceptarlo es decisión del propietario. |
| `.cursor/rules/project.mdc` aparece eliminado en el árbol de trabajo. | Cambio de consolidación de instrucciones de agente, ajeno al objeto de T009; se reporta para que el propietario lo confirme al commitear. |
| Los 13 archivos vacíos (`docs/*.md`, `.ai/workflow.md`) siguen presentes. | Requieren autorización explícita de eliminación. |
| Comportamiento por defecto de pagos tardíos (B-08) y política de reembolsos (D-06). | Decisiones del propietario, no documentales. |
| Verificación concurrente en PostgreSQL (B-03). | Requiere ejecución técnica en Fase 3 (T050–T059). |

---

## 8. Veredicto de T009

**REVISIÓN EJECUTADA — NO FAVORABLE AÚN**

**Fundamento**:

1. Los 20 hallazgos del libro mayor quedaron corregidos y verificados (16 FIXED en la ronda 2; los 4 PARTIAL se cerraron en la corrección posterior).
2. La ronda 2 emitió veredicto **ESCALATED** por ambos jueces, principalmente por el informe final (veredicto READY, estados de D-11/B-04, condiciones de venta incompletas) y por la referencia a un informe T009 inexistente. Todos esos defectos están corregidos en el mismo árbol revisado.
3. Las correcciones de la segunda tanda **no fueron re-juzgadas** por un tercero: el método fija dos rondas. Por lo tanto, la documentación no tiene un veredicto independiente favorable vigente. Las ratificaciones posteriores confirman ese estado (`audit/T009-FINAL-RATIFICATION.md`).

**Consecuencia sobre las puertas**: **G-PREP no se considera cumplida**. Se cumplirá solo cuando una revisión independiente posterior del árbol corregido emita veredicto favorable. La aprobación del propietario es una puerta separada y **no sustituye** esa revisión. G-IMPL sigue requiriendo además B-01, que ya está cerrado.

**Lo que este informe sí establece**: la SDD está consolidada y con trazabilidad completa en el momento de esta revisión; sus hallazgos se corrigieron después y las ratificaciones posteriores registraron nuevos hallazgos, ya corregidos (ver `audit/T009-FINAL-RATIFICATION.md`).

**Lo que este informe no establece**: aprobación de la SDD, autorización de implementación, autorización de migraciones o despliegues, ni habilitación de venta.

---

## 9. Próximo paso recomendado

1. Ratificación independiente del árbol corregido (una pasada, mismo pliego, sobre los archivos finales).
2. Si el veredicto es favorable: registrar T009 en `tasks.md` y abrir G-IMPL.
3. En paralelo, el propietario puede resolver las decisiones comerciales pendientes y autorizar la eliminación de los 13 archivos vacíos.
