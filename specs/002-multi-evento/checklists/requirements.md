# Requirements Quality Checklist: Plataforma de Ticketing Multi-Evento

**Propósito**: verificar la calidad de la especificación, no la implementación.
**Alcance**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/contracts.md`, `quickstart.md`, `tasks.md`, `traceability.md`, `decisions.md`, `operations.md`, `constitution-amendment-proposal.md`.
**Estado**: actualizado el 2026-10-30 (revisión T009: 2026-11-08) para revisión independiente. Las marcas reflejan la autoevaluación del autor y **deben ser verificadas por el revisor**.

## Cómo usar

- `[x]` = el criterio de **calidad documental** se cumple y la evidencia citada existe en los artefactos.
- `[ ]` = falta evidencia, depende de una decisión del propietario, o requiere implementación/prueba.
- Un `[x]` nunca significa que algo esté implementado, probado, aprobado o decidido.

## 1. Completitud

- [x] Propósito, alcance y fases separadas. Evidencia: `spec.md` §1.1–§1.4.
- [x] Relación con el proyecto original explicitada sin modificar sus requisitos. Evidencia: `spec.md` §1.2; `traceability.md` §1–§3.
- [x] Historias con prioridad y prueba independiente. Evidencia: `spec.md` §4 (US1–US6).
- [x] Casos borde enumerados, incluidos pago tardío, devolución parcial, reproceso, lease, scanner con venta cerrada y borradores. Evidencia: `spec.md` §5 (EC-01..EC-30).
- [x] Requisitos funcionales numerados. Evidencia: `spec.md` §6 (FR-001..FR-130; FR-028..FR-036 retirados).
- [x] Requisitos no funcionales. Evidencia: `spec.md` §7 (NFR-001..NFR-012).
- [x] Criterios de éxito con escenario concreto. Evidencia: `spec.md` §9 (SC-001..SC-024).
- [x] Decisiones del propietario registradas con estado y bloqueo. Evidencia: `decisions.md` §3.
- [x] Bloqueantes con responsable y criterio de cierre. Evidencia: `decisions.md` §4 (B-02, B-03 y B-05..B-08 abiertos; B-01 y B-04 cerrados).
- [x] Criterios de bloqueo en una única fuente. Evidencia: `decisions.md` §5.
- [x] Listado de compradores y acompañantes opcionales definidos. Evidencia: FR-127..FR-129; `contracts.md` §7.9; D-21, D-22.
- [x] Alcance del scanner y del registro de ingresos definido. Evidencia: US3 prioridad P3; FR-130; D-20, D-23.
- [x] Estados del proveedor y transiciones locales especificados. Evidencia: `data-model.md` §3.3.1–§3.3.2.
- [x] Verificaciones pendientes del proveedor enumeradas. Evidencia: `research.md` R19 (V-01..V-07).
- [ ] Verificaciones V-01..V-07 resueltas. Pendiente: T005.
- [ ] Decisiones abiertas tomadas (D-01..D-04, D-06..D-09, D-14..D-19). Pendiente: propietario. D-11 y B-04 resueltas el 2026-11-06.
- [ ] Bloqueantes B-02, B-03 y B-05..B-08 cerrados. Pendiente: propietario/operación.

## 2. Claridad

- [x] Publicado vs. en venta vs. validación habilitada. Evidencia: FR-003, FR-121; glosario.
- [x] Reserva retenida, unidades vendidas y capacidad comprometida. Evidencia: FR-014; glosario; `data-model.md` §5 invariante 14.
- [x] Pago tardío definido. Evidencia: FR-115; glosario.
- [x] Promociones declaradas fuera del MVP. Evidencia: FR-028..FR-036 retirados; `research.md` R4; D-05.
- [x] Recomendaciones técnicas distinguidas de decisiones (D-11, D-16, D-18). Evidencia: `decisions.md` §3; FR-104, FR-108.
- [x] Semántica de duplicado vs. reproceso de notificaciones. Evidencia: FR-117; `data-model.md` §3.5, §4.9.
- [x] Comportamiento seguro ante reembolsos, mediación y contracargos mientras D-06 está pendiente. Evidencia: FR-021, FR-111, FR-116.
- [ ] Política comercial de reembolsos y contracargos. Pendiente: D-06.
- [ ] Política de pago tardío. Pendiente: B-08.

## 3. Consistencia

- [x] FR-014 coincide con `data-model.md` §5 (invariante 14) y §7, y con `contracts.md` §1.8.
- [x] FR-019/FR-020/FR-103 coinciden con `data-model.md` §4.3–§4.4 y `research.md` R1.
- [x] FR-021, FR-111, FR-116, EC-14, `data-model.md` §4.5, `contracts.md` §3.7 y T058 expresan una sola política (sin automatización hasta D-06).
- [x] FR-115, EC-25, `data-model.md` §3.3.2/§4.3, `contracts.md` §3.3/§3.5/§9.3, B-08 y T048 son coherentes.
- [x] FR-117 coincide con `data-model.md` §3.5/§4.9 y `contracts.md` §4.1.
- [x] Nombres de campos API ↔ modelo con tabla de correspondencia. Evidencia: `contracts.md` §1.8.
- [x] Orden del esquema inicial único. Evidencia: `data-model.md` §6; `plan.md` remite.
- [x] Variables y perfiles en una sola fuente. Evidencia: `operations.md` §2.2.
- [x] Criterio de cierre de B-02 único. Evidencia: `decisions.md` B-02.
- [x] Inventario de artefactos actualizado. Evidencia: `plan.md`, `traceability.md` §11.
- [x] Cada FR por grupo y cada SC tiene tareas o está retirado por decisión. Evidencia: `tasks.md` matriz (incluye FR-127..FR-130); `traceability.md` §8.
- [x] La Constitución fue enmendada en esta copia (v1.1.0). Evidencia: `.specify/memory/constitution.md`; B-01 cerrado.

## 4. Medibilidad

- [x] SC-001..SC-018 definen escenario y resultado observable. Evidencia: `spec.md` §9.
- [x] SC-019..SC-024 cubren pago tardío, reproceso, matriz de estados, lease, borradores y scanner con venta cerrada. Evidencia: `spec.md` §9.
- [x] SC-005 mide auditoría de capacidad. Evidencia: T024, T027; `quickstart.md` §4.3.
- [ ] Los límites de tasa propuestos fueron validados por el propietario. Pendiente.

## 5. Cobertura de escenarios

- [x] Compra feliz, idempotencia, capacidad, límite, venta cerrada. Evidencia: US1; EC-07..EC-09, EC-19, EC-23.
- [x] Webhook duplicado, fuera de orden, con importe alterado y con fallo de procesamiento. Evidencia: EC-11, EC-12, EC-27.
- [x] Intento rechazado con reserva vigente. Evidencia: EC-13, FR-114.
- [x] Pago tardío con y sin capacidad. Evidencia: EC-25; `data-model.md` §4.8.
- [x] Devolución total, parcial, mediación y contracargo (comportamiento seguro). Evidencia: EC-14, EC-26; `data-model.md` §3.3.2.
- [x] Recuperación sin webhook y barrido. Evidencia: FR-101, FR-119.
- [x] Email con fallo permanente y proceso caído. Evidencia: EC-17, EC-28.
- [x] Scanner: otro evento, doble escaneo, venta cerrada, sin contexto. Evidencia: EC-15, EC-16, EC-21, EC-29.
- [x] Borrador sin acceso público. Evidencia: EC-30.
- [x] Cancelación de evento sin efectos automáticos en tickets. Evidencia: `contracts.md` §7.4.
- [x] Corrección administrativa de entradas, incluidas usadas. Evidencia: FR-021, FR-076; `contracts.md` §3.7.
- [ ] Tratamiento comercial de un contracargo con entradas usadas. Pendiente: D-06.

## 6. Seguridad y privacidad

- [x] Credenciales fuera del repositorio y de los defaults, incluido `docker-compose.yml`. Evidencia: FR-059, SC-017, B-02, T018.
- [x] Perfiles con validación de arranque y sandbox fuera de producción. Evidencia: FR-124, FR-125.
- [x] Firma de webhook obligatoria fuera de `local`. Evidencia: FR-049.
- [x] QR por `access_token`, sin `qr_token` ni `id` en la vista. Evidencia: FR-067, FR-068; `contracts.md` §5.1.
- [x] Scanner sin PII. Evidencia: FR-072; `contracts.md` §6.1.
- [x] Autenticación administrativa con credencial única, contraseña con hash y sesión protegida (D-11, resuelta). Evidencia: FR-104; `contracts.md` §1.5; `data-model.md` §3.9.
- [x] Logs sin PII ni tokens. Evidencia: FR-105, NFR-012.
- [x] Controles existentes del token enumerados sin prometer revocación. Evidencia: FR-108.
- [ ] Riesgo del token sin expiración aceptado o mitigado. Pendiente: D-16.
- [ ] Retención de datos personales definida. Pendiente: D-19.
- [x] Mecanismo de administración definido. Evidencia: D-11 resuelta (credencial única, hash seguro, sesión protegida, auditoría).
- [ ] Credenciales expuestas rotadas y decisión sobre la historia registrada. Pendiente: B-02.

## 7. Integridad y esquema inicial

- [x] Liberación y conversión de reserva una sola vez. Evidencia: `reservation_status`; `data-model.md` §5 invariante 5.
- [x] Emisión idempotente. Evidencia: FR-058; `data-model.md` §3.4.
- [x] Aprobación en una transacción con la marca de la notificación. Evidencia: FR-057.
- [x] Esquema inicial desde cero, sin importar el proyecto original, con FKs `RESTRICT`. Evidencia: FR-095..FR-097; `data-model.md` §6.
- [ ] Tipo real de `payments.status` verificado. Pendiente: T004, B-05.
- [x] Cambio de semántica de capacidad aprobado. Evidencia: B-04 cerrado (2026-11-06); `spec.md` §6.2, `data-model.md` §4.2–§4.3.
- [ ] Estrategia de rollback del esquema probada. Pendiente: T091.

## 8. Operación

- [x] Requisitos de despliegue, backups, rollback, monitoreo e incidentes. Evidencia: `operations.md`.
- [x] Procedimiento de rotación documentado como pendiente de autorización. Evidencia: `operations.md` §2.5.
- [ ] Procedimientos verificados en algún entorno. Pendiente: T091, T093, T094.
- [ ] Frecuencia de comandos programados registrada. Pendiente: `operations.md` §6.
- [ ] Responsables operativos definidos. Pendiente: D-14, D-15, D-19.

## 9. Riesgos residuales

- [ ] Fecha, capacidad o precio no se confirman a tiempo. Responsable: organizador.
- [ ] Las credenciales ya fueron usadas por terceros. Responsable: infraestructura/seguridad.
- [ ] La documentación del proveedor contradice el diseño (V-01..V-07). Responsable: backend.
- [ ] Pagos tardíos frecuentes por medios diferidos (D-18). Responsable: negocio.
- [ ] Revisiones acumuladas sin resolver durante la venta. Responsable: operación.
- [ ] Duplicado de email por caída del proceso (al menos una vez). Responsable: backend.

## 10. Veredicto del checklist (autoevaluación)

- Listo para revisión independiente: **sí, a juicio del autor**.
- Listo para implementación: **no**. G-PREP exige la revisión independiente (T009) y G-IMPL requiere G-PREP + B-01; además, por tarea persisten bloqueantes propios (B-02 en G-OPS, B-05, B-06 y varios D-* comerciales). Fuente única: `decisions.md` §5.
- Listo para vender: **no** (G-VENTA).
