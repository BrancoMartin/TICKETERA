# Enmienda constitucional — alcance multi-evento (B-01)

**Estado**: **APROBADA Y APLICADA en la copia multi-evento.**
**Constitución resultante**: `.specify/memory/constitution.md`, **v1.1.0**, ratificada 2026-09-04, enmendada 2026-10-29.
**Fecha de propuesta**: 2026-10-25 (revisada 2026-10-27; aplicada 2026-10-29).
**Autorización**: propietario del proyecto, instrucción directa del 2026-10-29.
**Bloqueante asociado**: B-01 de `decisions.md` (cerrado para esta copia; ver §6).

> Esta enmienda existe porque la Constitución v1.0.0 limitaba el sistema al Festival Wachín y excluía explícitamente múltiples eventos. La v1.1.0 generaliza el alcance con salvaguardas. **No** aprueba decisiones comerciales ni técnicas pendientes: B-02, B-03 y B-05..B-08 y D-01..D-04, D-06..D-09 y D-14..D-19 siguen abiertas; B-04 y D-11 fueron aprobadas después (2026-11-06). El proyecto original conserva su constitución v1.0.0 y no fue modificado.

## 1. Motivo

Las auditorías independientes rechazaron la SDD de `002-multi-evento`, entre otras razones, por incompatibilidad con la Constitución. La corrección H-001 confirmó que la Constitución existía; el problema era su alcance. La enmienda no elimina los principios de simplicidad y control: los generaliza con salvaguardas explícitas.

## 2. Principios afectados

| Principio / sección | v1.0.0 | v1.1.0 |
|---|---|---|
| I — Simplicidad y alcance controlado | Exclusivo de un evento. | Alcance multi-evento controlado, con aislamiento por evento y sin marketplace genérico. |
| IX — Desarrollo asistido por IA | Ausente (los agentes no estaban regulados en la constitución). | OpenCode como entorno principal; modelos gratuitos/pagos según tarea; trabajo secuencial; agentes opcionales; aprobación humana para cambios destructivos. |
| X — Testing de flujos críticos | Sin mención de PostgreSQL. | Pruebas de integración con PostgreSQL y revisión adicional de cambios críticos cuando sea posible. |
| XII — Simplicidad operativa | "Para un único evento". | Simplicidad operativa con multi-evento justificado por necesidad concreta. |
| "Fuera de alcance explícito" | Excluía "múltiples eventos". | Se elimina esa exclusión y se amplía la lista del MVP. |
| V, VII, VIII | Pago confirmado, seguridad, idempotencia. | Se mantienen y se refuerzan; no se debilitan. |

## 3. Cambio aplicado (texto vigente en la v1.1.0)

### 3.1 Principio I — alcance multi-evento controlado

El sistema gestiona uno o más eventos con aislamiento de datos por evento y preservación del historial. La operación inicial es un único evento activo; la arquitectura permite crear otros eventos en el futuro sin convertirse en un marketplace genérico.

Salvaguardas vigentes:

- Toda compra, pago, entrada, validación de acceso y registro de auditoría pertenece a un evento identificable.
- Ninguna operación puede mezclar entradas, pagos o capacidad de eventos distintos.
- La creación de un evento no duplica ni migra datos de otro evento sin un procedimiento auditado.
- El MVP no incorpora sectores, tipos de entrada, cupones dinámicos, cuentas de comprador, pagos parciales ni reventa.

### 3.2 Principio XII — simplicidad operativa

Se prefiere la simplicidad operativa, pero se admite multi-evento cuando el aislamiento por evento, la trazabilidad y la reversibilidad estén demostrados. La complejidad se justifica por una necesidad operativa concreta, no por anticipación.

### 3.3 "Fuera de alcance explícito"

Se eliminó el ítem "múltiples eventos". Se conservan los demás ítems de la v1.0.0 y se agregan: sectores o tipos de entrada; cupones dinámicos, códigos de descuento, promociones 2x1 y entradas bonificadas; tandas de precios; pagos parciales; transferencia y reventa; campañas de marketing y recordatorios opcionales.

El multi-evento se limita a eventos gestionados por el mismo operador.

### 3.4 Principio IX — modelo real de desarrollo con OpenCode

OpenCode es el entorno principal de desarrollo y gestión. El propietario selecciona y alterna modelos gratuitos y de pago; los gratuitos se priorizan para tareas simples y los de pago se reservan para tareas difíciles o críticas cuando aportan valor. El trabajo es principalmente secuencial; los agentes, subagentes o la ejecución paralela son opcionales. No existe una distribución obligatoria de backend, frontend e infraestructura entre herramientas. El agente debe pedir aprobación antes de cambios destructivos, decisiones importantes o despliegues, y nunca aprueba decisiones en nombre del propietario.

### 3.5 Principio X — pruebas

El flujo completo de compra, pago confirmado, emisión, QR y validación debe estar cubierto por pruebas antes de producción. Las pruebas de integración usan PostgreSQL. Los cambios críticos requieren pruebas automatizadas pertinentes y revisión adicional de otro modelo cuando sea posible y útil.

### 3.6 Salvaguardas de pagos y emisión (sin cambios de política pendiente)

Se mantiene y explicita:

- No se emite una entrada sin pago aprobado y verificado contra el proveedor.
- El webhook no confía en el retorno del navegador ni en el body sin verificación.
- Las transiciones son condicionales e idempotentes bajo concurrencia.
- Ninguna entrada se emite automáticamente fuera del flujo normal de aprobación con reserva vigente; cualquier excepción requiere una política aprobada y una decisión auditada.
- Los reembolsos se gestionan manualmente por el propietario con registro de cada operación y su resultado; las mediaciones y contracargos no cancelan entradas ni liberan capacidad automáticamente.

Esta sección enuncia principios; **no fija** la política de pago tardío (B-08) ni la de contracargos (D-06), que siguen pendientes.

## 4. Lo que esta enmienda NO hace

- No aprueba las decisiones D-01 a D-19 ni cierra los bloqueantes B-02 a B-08; B-04 y D-11 fueron aprobadas después, por instrucción directa del propietario del 2026-11-06, y se registran en `decisions.md`.
- No autoriza la implementación por sí sola ni la apertura de la venta.
- No define el nombre comercial, la fecha, la ubicación, el precio ni la capacidad del evento inicial.
- No cambia la política de pagos, idempotencia, auditoría ni seguridad; las refuerza.
- No modifica el proyecto original ni importa sus datos.

## 5. Procedimiento cumplido

1. El propietario revisó y autorizó la evolución a multi-evento (2026-10-29).
2. Se redactó la v1.1.0 con número de versión, fecha de enmienda, motivo, texto de los principios modificados y registro de autorización.
3. Se actualizaron `plan.md` (Constitution Check), `traceability.md`, `decisions.md` y las instrucciones de OpenCode.
4. Queda pendiente la verificación por un revisor independiente (próximo paso recomendado).
5. B-01 se cierra **solo para esta copia multi-evento**, con la evidencia de §6.

## 6. Evidencia de cierre de B-01

- `.specify/memory/constitution.md` v1.1.0 con fecha de enmienda 2026-10-29 y registro de cambios.
- Autorización del propietario registrada en este documento y en `decisions.md` (B-01).
- Principio I generalizado y exclusión "múltiples eventos" eliminada.
- Principio IX incorporado con el modelo real de OpenCode.
- `plan.md` sin afirmaciones de que la Constitución falta o bloquea el alcance multi-evento.
- `traceability.md` con la versión vigente y la referencia a esta enmienda.
- Confirmación de que los principios de pago, idempotencia, auditoría y seguridad siguen vigentes.
- El proyecto original (`Festival Wachín`) no fue alterado.

## 7. Cuestiones resueltas y pendientes

| Cuestión | Estado |
|---|---|
| ¿Se aprueba el alcance multi-evento con salvaguardas? | **Aprobado** (2026-10-29). |
| ¿El evento inicial es nuevo o un rebranding? | **Resuelto**: plataforma nueva con base de datos nueva; el proyecto original queda intacto y separado. El nombre comercial sigue pendiente. |
| ¿Se conserva el proyecto original accesible? | **Resuelto**: permanece intacto y separado; el reemplazo solo ocurre tras validación y aprobación expresa. |
| ¿La primera versión excluye sectores, cupones, cuentas y reventa? | **Aprobado**. |
| ¿Quién firma la aprobación? | El propietario, mediante instrucción directa del 2026-10-29. |
| ¿Se requiere revisión legal de la política de reembolsos? | **Pendiente** (D-06). |

## 8. Declaración de estado

La Constitución v1.1.0 es la autoridad vigente **en la copia multi-evento**. La documentación de `002-multi-evento` queda actualizada, pero **no aprobada para implementación ni producción**: los defectos de código de las auditorías siguen presentes, B-02, B-03 y B-05..B-08 siguen abiertos y D-01..D-04, D-06..D-09 y D-14..D-19 siguen pendientes. B-04 y D-11 fueron aprobadas el 2026-11-06. El proyecto original conserva la v1.0.0.
