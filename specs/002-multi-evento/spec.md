# Feature Specification: Plataforma de Ticketing Multi-Evento

**Feature Branch**: `002-multi-evento`
**Short Name**: multi-evento
**Directory**: `specs/002-multi-evento`
**Created**: 2026-10-25 | **Segunda corrección**: 2026-10-27 | **Revisión T009**: 2026-11-08
**Status**: Draft actualizado. **No aprobada. No autoriza implementación.**
**Input**: Definir una plataforma de ticketing multi-evento sobre una base de datos nueva, con un solo evento activo al inicio y sin implementar código en esta etapa. El nombre comercial, la fecha, la ubicación, el precio y la capacidad del evento inicial siguen pendientes de confirmación del propietario.
**Spec relacionada**: `specs/001-compra-entrada/spec.md` (ver §1.2 y `traceability.md`).

---

## 1. Propósito y alcance

### 1.1 Propósito

Definir los requisitos verificables para:

1. Implementar una plataforma de ticketing **multi-evento**, con un solo evento activo al inicio.
2. Sacar los datos comerciales variables del código y convertirlos en configuración persistida.
3. Corregir las condiciones de integridad transaccional necesarias para que la venta sea confiable (capacidad, precios, idempotencia, emisión y uso de entradas).
4. Dejar preparado el modelo de datos y los contratos para operar varios eventos con aislamiento, sin implementar el marketplace ni la administración multi-organizador.

Las **promociones (2x1, códigos, descuentos, entradas bonificadas)** no forman parte del MVP: no se implementan, no se habilitan y no se asumen aprobadas.

### 1.2 Relación con `001-compra-entrada`

`001-compra-entrada` se conserva como registro histórico del diseño original para el evento Festival Wachín. **No se reescribe ni se elimina.**

Esta especificación:

- **Conserva** el flujo general de compra, pago por Mercado Pago, emisión de ticket con QR, acceso por token y scanner web.
- **Amplía** la especificación original con configuración comercial, modelo multi-evento y endurecimiento transaccional.
- **Reemplaza** las siguientes premisas de `001` para la plataforma multi-evento:
  - Los datos comerciales fijos del proyecto original (nombre, fecha, hora, lugar, precio y capacidad).
  - La premisa de un único evento sin identificador de evento en la compra.
  - La estrategia de capacidad basada exclusivamente en `reserved_quantity` decrementada al aprobar el pago.
  - La premisa de que el escáner no necesita contexto de evento.
- **Mantiene vigentes** los principios de `001` que no se contradigan con este documento: pago confirmado por backend antes de emitir, QR validado server-side, uso único, acceso sin cuenta, mobile-first, idempotencia y no confiar en el retorno del navegador.

La tabla completa de conservación, ampliación y reemplazo está en `traceability.md`.

### 1.3 Niveles de objetivo

| Nivel | Objetivo | Estado en esta especificación |
|---|---|---|
| **Ahora** | Implementar la plataforma multi-evento con un solo evento activo. | Especificado y priorizado (P1). |
| **Después** | Marketplace, varios organizadores y operación simultánea de varios eventos. | Fuera del MVP; priorizado P3 como evolución. |

**Recomendación de arquitectura:** el MVP ya incluye `event_id` en pagos y tickets, configuración por evento, snapshot de precio y las columnas de validación (`qr_token`, `validation_enabled`) que el módulo de escaneo usará cuando exista. **El scanner es post-MVP (D-20)**: el MVP no incluye validación en puerta. Se posponen el listado público de varios eventos, la administración multi-organizador, los roles por organizador y la multi-moneda. Justificación en `research.md` (R11).

### 1.4 Condiciones de salida de la fase inmediata

No se habilita la venta del evento inicial hasta que se cumplan, como mínimo:

1. La capacidad se contabiliza como `capacity - reserved_quantity - sold_quantity` y aprobar un pago convierte reserva en venta, sin liberar cupo (FR-013..FR-023).
2. El webhook es atómico, idempotente y verifica referencia, importe y moneda contra el snapshot (FR-049..FR-058).
3. La preferencia de Mercado Pago se construye desde el snapshot inmutable (FR-024..FR-027).
4. No se emiten tickets sin pago aprobado y conciliado; los pagos varados en cualquier estado tienen un camino de reconciliación autenticado, auditable e idempotente (FR-101, FR-119).
5. El esquema se crea desde cero con migraciones en PostgreSQL aislado, con una sola cabeza de Alembic y sin importar datos del proyecto original (FR-094..FR-100, FR-109).
6. B-02 está cerrado según su criterio único de cierre (`decisions.md` B-02): credenciales rotadas, árbol sin credenciales reales y decisión registrada sobre la historia de Git (SC-017).
7. La vista del ticket no expone `qr_token` ni email completo (FR-064..FR-068). La validación en puerta (scanner) quedó **post-MVP** por D-20; desde el 2026-12-11 su backend está implementado (D-20 modificada) y la pantalla de escaneo queda para la etapa de frontend.
8. Un cobro aprobado después de liberada la reserva se detecta siempre, no emite automáticamente y queda en revisión auditada (FR-115). Por B-08 (resuelta 2026-11-26) nunca se emiten entradas ni se ocupa capacidad para una compra vencida; el administrador gestiona la devolución.
9. Los estados del proveedor tienen un tratamiento definido y ninguno emite tickets fuera de §3.3.2 de `data-model.md` (FR-113, FR-116).
10. La vigencia de la preferencia está alineada con la reserva y los medios de pago productivos están configurados según D-18 (FR-118).

Estas condiciones son anteriores a la venta y no se posponen, con la única excepción de las que dependen del scanner (FR-069..FR-072, FR-121, FR-123, SC-009, SC-010, SC-024), postergadas por D-20. El MVP opera un solo evento activo; el marketplace, los varios organizadores y la operación simultánea de varios eventos pueden planificarse, pero no ejecutarse antes de estabilizar la compra.

---

## 2. Contexto comercial y grado de certeza

### 2.1 Datos confirmados

| Dato | Valor | Observación |
|---|---|---|
| Nombre comercial del evento inicial | **Pendiente** | No se fija un nombre definitivo. Debe poder actualizarse sin desplegar código. |
| Lugar | **Pendiente** | No confirmado. Dirección, ciudad y horario tampoco fueron proporcionados. |
| Máximo de entradas por compra | **5** | Regla de negocio confirmada, configurable por evento. |

### 2.2 Valores provisionales para diseño y pruebas

| Dato | Valor provisional | Condición |
|---|---|---|
| Precio de referencia | **ARS 10.000** | Valor inicial de referencia. No es precio permanente ni definitivo. |
| Fecha prevista | **12 o 13 de diciembre de 2026** | **Provisional y no confirmada.** El sistema debe permitir que la fecha quede pendiente y que el evento no se publique hasta confirmarla. |
| Moneda | **ARS** | Única moneda para el objetivo inmediato. Multi-moneda queda fuera de alcance. |
| Zona horaria | **America/Argentina/Buenos_Aires** | Valor inicial propuesto, configurable por evento. |

### 2.3 Datos pendientes de confirmación

| Dato | Estado | Efecto en el sistema |
|---|---|---|
| Fecha definitiva (12 o 13/12/2026) | Pendiente | No se puede publicar ni vender hasta confirmarla. |
| Capacidad total | Pendiente | No se puede publicar ni vender sin un límite de venta válido y una política explícita. |
| Precio final | Pendiente | Se usa ARS 10.000 como valor inicial configurable; el precio puede cambiar antes de abrir la venta. |
| Horario | No informado | No se inventa. Puede quedar pendiente y bloquear la publicación. |
| Promociones (2x1, códigos, descuentos, bonificadas) | **Fuera del MVP; no aprobadas** | No se implementan ni se habilitan. No hay campos, endpoints ni configuración de promociones en el MVP (D-05, D-12). |
| Política de devoluciones/reembolsos | **Resuelta (D-06, 2026-11-26)** | Evento realizado: sin devolución por inasistencia; la transferencia o reventa ocurre solo **fuera de la plataforma**. Evento suspendido o postergado: devolución solo a pedido y solo de entradas no usadas; nunca masiva ni automática. La devolución se completa solo cuando el proveedor la confirma; antes no se invalida la entrada ni se libera capacidad (FR-021, FR-116). Pendientes derivados en `decisions.md` §7. |
| Medios de pago permitidos | **Resuelta (D-18, 2026-11-26)** | Solo medios de acreditación inmediata; no se habilitan medios diferidos. La lista concreta se verifica contra la documentación oficial de Mercado Pago (V-02, V-03). |
| Canal de solicitud de devolución | **Resuelto (P-03, D-30, 2026-12-12)** | Botón público en la página del evento suspendido o postergado: el comprador escribe su email, recibe un enlace de un solo uso por compra y, al confirmarlo, la devolución se pide a Mercado Pago automáticamente (`contracts.md` §3.8-§3.10). |
| Dirección, artistas, descripción, textos comerciales | No informados | No se inventan. Son campos configurables opcionales. |
| Cuenta receptora de Mercado Pago | No confirmada para el nuevo evento | Se asume la misma cuenta existente solo como hipótesis a validar (D-14). |

### 2.4 Reglas que deben poder configurarse sin modificar código

- Nombre comercial y slug.
- Descripción y textos comerciales.
- Fecha, hora y zona horaria.
- Lugar y dirección.
- Precio base.
- Capacidad total.
- Máximo de entradas por compra.
- Estado de publicación y estado de venta.
- Configuración visual permitida (imagen, tema, textos).
- Ventana de venta (inicio y fin).

**El backend es la autoridad** para todo valor comercial que afecte el pago, la capacidad o la emisión de entradas. El frontend solo presenta valores recibidos del backend y nunca los impone.

---

## 3. Actores

| Actor | Necesidad |
|---|---|
| **Comprador** | Ver información confiable del evento, comprar hasta 5 entradas, pagar, recibir y usar su entrada sin crear cuenta. |
| **Personal de puerta (scanner)** | Validar entradas de forma rápida, mobile-first, evitando doble uso y entradas de otro evento. |
| **Administrador del evento (propietario)** | Cambiar datos comerciales, abrir/pausar/cerrar la venta y consultar métricas desde un panel privado con usuario y contraseña, sin tocar código. |
| **Organizador / dueño del negocio** | Aprobar precio, fecha, capacidad y política de devoluciones. |
| **Sistema de pagos (Mercado Pago)** | Procesar pagos y notificar eventos; el backend consulta el estado real antes de emitir. |
| **Sistema de email** | Entregar las entradas al comprador. |
| **Futuro organizador multi-evento** | Gestionar varios eventos sin mezclar datos ni condiciones comerciales. |

---

## 4. Historias de usuario y escenarios

### US1 — Comprar una entrada para el evento publicado (Prioridad: P1)

**Por qué P1:** es el objetivo inmediato del negocio. Sin compra confiable no hay evento.

**Prueba independiente:** con el evento configurado y la venta abierta en un entorno aislado, un comprador completa el formulario, paga en Mercado Pago sandbox, recibe el email y visualiza su entrada con QR.

**Escenarios de aceptación:**

1. **Dado** un evento publicado y en venta con fecha, capacidad y precio válidos, **cuando** el comprador elige cantidad 2 y completa sus datos, **entonces** el backend calcula el total y devuelve una URL de pago; el comprador no puede enviar precio ni total.
2. **Dado** un pago aprobado confirmado por el backend contra Mercado Pago, **cuando** se procesa el webhook, **entonces** se emiten exactamente 2 entradas activas, se conserva la capacidad comprometida y se encola un email.
3. **Dado** un pago pendiente, rechazado o no confirmado, **cuando** llega una notificación, **entonces** no se emite ninguna entrada.
4. **Dado** un evento con fecha o capacidad pendientes, **cuando** el comprador intenta comprar, **entonces** el backend rechaza la operación con un error de venta no disponible y no reserva capacidad.
5. **Dado** un comprador que intenta comprar 6 entradas, **cuando** envía la solicitud, **entonces** el backend rechaza la operación aunque el frontend haya sido manipulado.
6. **Dado** un comprador que abre dos pestañas o reintenta el envío, **cuando** se usa la misma clave de idempotencia, **entonces** se reutiliza la misma compra y no se duplican reservas ni pagos.

### US2 — Configurar los datos comerciales sin tocar código (Prioridad: P1)

**Por qué P1:** el nombre, la fecha, la capacidad y el precio todavía pueden cambiar. El negocio no puede depender de un despliegue para cada cambio.

**Prueba independiente:** un administrador autorizado cambia el precio, la fecha y la capacidad; la API pública y la página del evento reflejan los nuevos valores; no se modifica ningún archivo de código ni se redespliega la aplicación.

**Escenarios de aceptación:**

1. **Dado** un administrador autenticado, **cuando** actualiza el precio de 10.000 a otro valor, **entonces** las compras nuevas usan el nuevo precio y las compras ya iniciadas conservan el precio acordado.
2. **Dado** un evento en borrador sin capacidad, **cuando** se intenta publicar o abrir la venta, **entonces** el sistema lo impide y explica qué dato falta.
3. **Dado** un cambio comercial, **cuando** se guarda, **entonces** queda un registro de auditoría con actor, fecha, valores anteriores, valores nuevos y motivo.
4. **Dado** un administrador sin credencial válida, **cuando** intenta modificar el evento, **entonces** recibe 401/403 y no se modifica nada.
5. **Dado** un evento en borrador, **cuando** un visitante consulta la API pública por su slug, **entonces** recibe 404 y no se expone ningún dato provisional.

### US3 — Validar entradas en la puerta (Prioridad: P3, post-MVP)

**Estado (D-20 modificada, 2026-12-11):** el backend de validación está implementado (T060, T061, T063); la pantalla de escaneo (T062) queda para la etapa de frontend. **Estado original (D-20, 2026-11-06):** postergada y **no bloqueante para el MVP**. La entrega inicial no incluye scanner operativo. Se conserva especificada para no cerrar la arquitectura: el esquema mantiene `qr_token`, `validation_enabled` y el estado `used`, y el escaneo, cuando exista, marcará las entradas como utilizadas de forma automática.

**Por qué P3:** una entrada duplicada o de otro evento es un fallo operativo y de seguridad, pero el MVP puede entregarse sin validación en puerta.

**Prueba independiente:** con dos eventos y una entrada de cada uno, el escáner configurado para el Evento A acepta solo la entrada del Evento A; una segunda lectura de la misma entrada es rechazada.

**Escenarios de aceptación:**

1. **Dado** un ticket `active` del evento seleccionado, **cuando** se escanea por primera vez, **entonces** el backend lo marca `used` atómicamente y responde acceso permitido.
2. **Dado** el mismo ticket ya `used`, **cuando** se vuelve a escanear, **entonces** responde acceso rechazado por “ya utilizada”.
3. **Dado** un ticket de otro evento, **cuando** se escanea con contexto del evento equivocado, **entonces** responde acceso rechazado por “evento incorrecto” y **no** consume el ticket.
4. **Dado** dos escaneos simultáneos del mismo QR, **cuando** ambos llegan al backend, **entonces** exactamente uno resulta válido.
5. **Dado** un ticket `cancelled`, **cuando** se escanea, **entonces** responde acceso rechazado.

### US4 — Administrar el evento desde un panel privado (Prioridad: P1)

**Por qué P1:** el propietario necesita operar el evento sin acceso técnico al código ni a la base de datos.

**Prueba independiente:** el propietario inicia sesión con usuario y contraseña en el panel, cambia la capacidad y consulta las métricas; un visitante sin sesión no puede acceder a ninguna ruta administrativa.

**Escenarios de aceptación:**

1. **Dado** un propietario con credenciales válidas, **cuando** inicia sesión en el panel, **entonces** accede a las rutas administrativas y su sesión queda registrada.
2. **Dado** un visitante sin sesión o con credenciales inválidas, **cuando** intenta acceder a una ruta administrativa, **entonces** recibe `401`/`403` y no se modifica nada.
3. **Dado** un cambio de capacidad, **cuando** se guarda, **entonces** queda un registro de auditoría con actor, fecha, valor anterior, valor nuevo y motivo.
4. **Dado** un intento de reducir la capacidad por debajo de las unidades comprometidas, **cuando** se envía, **entonces** el backend lo rechaza y explica el conflicto.
5. **Dado** el panel, **cuando** el propietario lo abre, **entonces** ve entradas vendidas, disponibilidad, reservas vigentes, pagos y entradas usadas del evento.

El mecanismo de autenticación administrativa está resuelto (D-11, 2026-11-06): credencial única con contraseña almacenada como hash seguro, sesión protegida por cookie firmada y registro auditado de operaciones.

### US5 — Operar con integridad transaccional y seguridad (Prioridad: P1, transversal)

**Por qué P1:** protege dinero, capacidad y entradas. No es una funcionalidad visible, pero es condición para vender.

**Prueba independiente:** pruebas de concurrencia e idempotencia demuestran que no se supera la capacidad, no se emiten tickets duplicados y no se emiten tickets por pagos no aprobados.

**Escenarios de aceptación:**

1. **Dado** un webhook duplicado, **cuando** llega varias veces, **entonces** se procesa una sola vez y se emite un solo conjunto de tickets.
2. **Dado** un webhook con monto o moneda distintos al snapshot de la compra, **cuando** se procesa, **entonces** no se emiten tickets y la compra queda para revisión.
3. **Dado** N solicitudes concurrentes por la última capacidad disponible, **cuando** se ejecutan, **entonces** la suma de reservas y ventas nunca supera la capacidad.
4. **Dado** un pago aprobado, **cuando** se emiten las entradas, **entonces** la capacidad vendida no se libera por el solo hecho de aprobar el pago.
5. **Dado** un pago pendiente expirado, **cuando** se evalúa, **entonces** se libera la reserva una sola vez y no se emiten entradas.
6. **Dado** un pago cuya reserva ya se liberó, **cuando** el proveedor informa que fue aprobado, **entonces** el pago pasa a `late_approved`, no se emiten entradas, no cambia la capacidad y se abre una revisión con alerta.
7. **Dado** que el primer procesamiento de una notificación falló por un error transitorio, **cuando** llega otra entrega de la misma notificación, **entonces** se reprocesa y el resultado es el mismo que si no hubiera fallado.

### US6 — Aislar datos entre eventos (Prioridad: P3, evolución; aislamiento mínimo en el MVP)

**Por qué P3:** el MVP opera un solo evento activo. Dentro del MVP se incluyen el aislamiento de datos y el listado público con un evento activo (T080–T086, requeridos por T090/T095 y por G-IMPL); el marketplace y la operación simultánea de varios eventos quedan post-MVP.

**Prueba independiente:** con dos eventos configurados, la página principal pública muestra solo el evento activo sin mezclar precios, fechas ni capacidades; cada compra queda asociada al evento correcto.

**Escenarios de aceptación:**

1. **Dado** dos eventos configurados con uno activo, **cuando** el visitante abre la página principal, **entonces** ve solo el evento activo y ningún dato del otro.
2. **Dado** un evento seleccionado, **cuando** el comprador inicia la compra, **entonces** el pago y los tickets quedan asociados inequívocamente a ese evento.
3. **Dado** que la base nueva no importa datos del proyecto original, **cuando** se consulta una entrada del proyecto original, **entonces** sigue disponible en su propio proyecto y no existe en la base nueva (D-10, D-13).
4. **Dado** un escáner configurado para un evento, **cuando** escanea una entrada de otro evento, **entonces** la rechaza.

---

## 5. Casos borde

| ID | Caso | Comportamiento requerido |
|---|---|---|
| EC-01 | Capacidad pendiente | El evento puede existir en borrador, pero no publicarse ni venderse. |
| EC-02 | Fecha pendiente | Un borrador puede tener fecha u hora nulas: solo las vistas administrativas muestran “fecha a confirmar” o “hora a confirmar”. El evento no se publica, ninguna API pública lo expone (`404`) y la venta permanece cerrada (FR-004, FR-077, FR-122). |
| EC-03 | Precio cambia con compras pendientes | Las compras ya iniciadas conservan el snapshot; las nuevas usan el precio nuevo. |
| EC-04 | Cambio de capacidad con unidades comprometidas | Se registra auditoría (actor, fecha, valor anterior, valor nuevo, motivo). La capacidad no puede quedar por debajo de reservas retenidas + unidades vendidas. |
| EC-05 | Intento de reducir capacidad por debajo de lo comprometido | Rechazado con error explícito; no se modifica el cupo ni se cancelan entradas. |
| EC-06 | Cliente solicita una promoción | El MVP no expone promociones, códigos ni descuentos: la solicitud no tiene endpoint ni campo y se rechaza. Queda registrado como fuera de alcance (D-05, D-12). |
| EC-07 | Compra de 6 | Rechazada por backend con error de validación. |
| EC-08 | Cantidad inválida (0, negativa o decimal) | Rechazada por el backend con error de validación; no se reserva capacidad. |
| EC-09 | Última entrada y dos compradores | Solo uno reserva; el otro recibe capacidad insuficiente. |
| EC-10 | Pago pendiente abandonado | La reserva se libera al vencer (`expired`); no queda capacidad bloqueada indefinidamente. |
| EC-11 | Webhook duplicado o fuera de orden | El backend consulta siempre el estado actual del proveedor; las notificaciones ya procesadas se reconocen como duplicadas; un estado que implicaría retroceder se registra y no se aplica (FR-117). |
| EC-12 | Webhook con monto alterado | No se emiten tickets; se registra para revisión. |
| EC-13 | Intento de pago rechazado | No se emiten tickets. La compra sigue `pending` mientras la reserva esté vigente (puede haber un nuevo intento); al vencer, se libera la reserva (FR-114). |
| EC-14 | Reembolso, mediación o contracargo después de emitir | Se registra el estado real del proveedor y se abre una revisión. Una devolución **no confirmada**, una mediación o un contracargo no cancelan entradas ni liberan capacidad. Una devolución **confirmada** por el proveedor cancela las entradas `active` y libera su capacidad una sola vez (excepción explícita a B-04, FR-021, FR-116). |
| EC-15 | Ticket ya usado | Segundo escaneo rechazado; no se puede reutilizar. |
| EC-16 | Ticket de otro evento | Rechazado cuando el escáner tiene contexto de evento. |
| EC-17 | Email falla | La emisión no se revierte; el email queda en cola para reintento. |
| EC-18 | Frontend manipula precio/cantidad | El backend ignora o rechaza cualquier precio enviado y revalida cantidad y capacidad. |
| EC-19 | Venta pausada o cerrada | No se aceptan compras nuevas; las compras ya iniciadas siguen su curso. |
| EC-20 | Evento no publicado | No aparece en ninguna API pública y no acepta compras. |
| EC-21 | Escáner sin evento seleccionado | Se rechaza con `EVENT_CONTEXT_REQUIRED`; no se valida "a ciegas". |
| EC-22 | Token de acceso compartido | El ticket se muestra, pero no se exponen datos innecesarios (email completo) ni se permite validar el QR desde esa vista. |
| EC-23 | Doble clic en “Comprar” | La misma clave de idempotencia evita duplicar la compra. |
| EC-24 | Servicio de Mercado Pago no disponible al crear preferencia | La compra queda `pending` con la reserva retenida; se responde `502`; un reintento con la misma clave intenta crear la preferencia de nuevo; si no hay reintento, la reserva se libera al vencer. Si la compra ya venció, la misma clave devuelve `409 PAYMENT_EXPIRED` y el cliente inicia un intento nuevo. |
| EC-25 | Cobro aprobado después de liberada la reserva | `late_approved`: sin tickets, sin cambio de capacidad, revisión y alerta. **Nunca** se emiten entradas, ni aunque haya capacidad disponible; el administrador gestiona la devolución (B-08, FR-115). |
| EC-26 | Devolución parcial | `partially_refunded`; revisión; sin cambios automáticos en tickets ni capacidad (FR-116). |
| EC-27 | Notificación cuyo primer procesamiento falló | Se reprocesa en una entrega posterior o en el barrido de reconciliación; no queda descartada (FR-117, FR-119). |
| EC-28 | Proceso de email caído durante un envío | El lease vence y el envío se reintenta (FR-120). |
| EC-29 | Escaneo con la venta cerrada | Se valida si el evento tiene `validation_enabled = true`, independientemente del estado de venta (FR-121). |
| EC-30 | Consulta pública de un evento en borrador | 404; no se exponen datos provisionales (FR-122). |
| EC-31 | Evento suspendido | El administrador lo marca manualmente. Los compradores **pueden solicitar** devolución; solo se devuelve a quienes reclaman y solo entradas no usadas. No hay devolución masiva ni automática (D-06, FR-131). |
| EC-32 | Evento postergado | El administrador lo marca manualmente. Las entradas conservan su validez para la nueva fecha; el comprador puede solicitar devolución. Si la devolución se confirma, pierde el derecho a usar esa entrada (D-06, FR-131). |
| EC-33 | Compra vencida que recibe un cobro | `late_approved`: sin tickets, sin reocupar capacidad, sin segunda compra automática; el administrador gestiona la devolución (B-08, FR-115). |
| EC-34 | Acceso a la entrada después de la fecha del evento | El enlace deja de permitir el acceso pasada la fecha definitiva; no vence por tiempo mientras el evento esté vigente (D-16, FR-108). |

---

## 6. Requisitos funcionales

### 6.1 Identidad y configuración del evento

- **FR-001**: El sistema DEBE persistir cada evento con un identificador único y un `slug` único y estable.
- **FR-002**: El sistema DEBE permitir configurar sin modificar código: nombre, slug, descripción, textos comerciales, fecha, hora, zona horaria, lugar, dirección, precio base, capacidad, máximo de entradas por compra, estado de publicación, estado de venta, ventana de venta, imagen y tema visual permitido.
- **FR-003**: El sistema DEBE distinguir entre evento **publicado** y evento **en venta**. Un evento puede estar publicado sin venta abierta y no puede estar en venta sin estar publicado. Publicar no abre la venta: la venta se abre solo con una acción administrativa explícita (y, si se configura, dentro de la ventana de venta).
- **FR-004**: El sistema DEBE impedir publicar o abrir la venta si falta fecha, hora, capacidad válida, precio válido, lugar o cualquier dato obligatorio definido en el modelo de datos.
- **FR-005**: El sistema DEBE permitir que la capacidad y la fecha queden pendientes en un evento en borrador, sin inventar valores.
- **FR-006**: El backend DEBE ser la única autoridad para los valores comerciales que afectan el pago, la capacidad o la emisión.
- **FR-007**: El frontend DEBE obtener los datos comerciales del backend y no DEBE contener valores comerciales fijos del evento.
- **FR-008**: El sistema DEBE requerir autenticación de administrador para modificar datos comerciales y DEBE registrar cada cambio en una auditoría inmutable.
- **FR-009**: El sistema DEBE impedir cambios concurrentes inconsistentes mediante control de versión optimista.
- **FR-010**: El sistema DEBE almacenar fechas de evento como fecha local + hora local + zona horaria IANA, y timestamps técnicos en UTC.
- **FR-011**: El sistema DEBE operar con una única moneda configurada (ARS para el objetivo inmediato) y DEBE usar aritmética decimal exacta, nunca punto flotante, para importes.
- **FR-012**: El sistema DEBE exponer los importes de forma exacta y consistente (por ejemplo, cadena decimal con dos decimales) y DEBE rechazar importes calculados por el cliente.

### 6.2 Capacidad y límites

- **FR-013**: El sistema DEBE registrar la capacidad total del evento cuando esté confirmada y DEBE impedir la venta mientras no exista un límite válido.
- **FR-014**: La disponibilidad DEBE calcularse como `capacidad - reservas retenidas - unidades vendidas`, donde las unidades vendidas son las entradas `active` y `used` más las `cancelled` cuya cancelación no liberó capacidad (`data-model.md` §5, invariante 14).
- **FR-015**: El sistema DEBE reservar capacidad de forma atómica al iniciar una compra.
- **FR-016**: El sistema NO DEBE permitir que la suma de reservas pendientes y entradas emitidas no canceladas supere la capacidad, bajo solicitudes concurrentes.
- **FR-017**: El sistema DEBE validar en el backend el máximo de entradas por compra, configurable por evento, con valor inicial 5. **No** existe límite acumulado por comprador (D-17).
- **FR-018**: La validación técnica del máximo por compra DEBE contar la cantidad total de entradas de la compra contra `max_tickets_per_purchase`. En el MVP no existen entradas bonificadas ni promociones. **No** se limita la cantidad de compras con un mismo correo ni se exige verificación de identidad (D-17).
- **FR-019**: Al aprobarse un pago con la reserva retenida, la reserva DEBE convertirse en capacidad vendida; **no DEBE liberarse** por el solo hecho de aprobar.
- **FR-020**: Al vencer una compra cuya reserva sigue retenida, la reserva DEBE liberarse una sola vez. Un intento de pago rechazado no libera la reserva por sí solo (FR-114).
- **FR-021**: Política aprobada (D-06, 2026-11-26): (a) evento realizado: no se devuelve por inasistencia; el comprador puede transferir o vender **fuera de la plataforma**, que no implementa transferencia ni reventa; (b) evento suspendido o postergado: el administrador lo marca manualmente, las entradas postergadas conservan validez y el comprador **puede solicitar** devolución; solo se devuelve a quien reclama y solo entradas no usadas; nunca masiva ni automática; (c) la devolución se completa **solo** cuando el proveedor la confirma; (d) antes de la confirmación no se invalida la entrada ni se libera capacidad; (e) confirmada la devolución, la entrada se cancela, su QR deja de ser válido y la capacidad se libera una sola vez (excepción explícita a B-04); (f) contracargos y disputas se gestionan manualmente, con registro y alerta, sin cancelación ni liberación automática. El sistema DEBE además ofrecer la corrección administrativa auditada de `data-model.md` §4.5. Pendientes derivados en `decisions.md` §7.
- **FR-022**: El sistema DEBE presentar el evento como agotado cuando la disponibilidad llegue a cero y DEBE impedir nuevas compras. "Agotado" se deriva de la disponibilidad y no se persiste como estado: si se libera capacidad (por vencimiento de reservas o por una corrección autorizada), la venta continúa sin acción administrativa.
- **FR-023**: El sistema DEBE permitir pausar y reabrir la venta sin afectar compras ya iniciadas.

### 6.3 Precio y snapshot

- **FR-024**: El backend DEBE calcular el precio unitario, la cantidad de entradas, el subtotal y el total.
- **FR-025**: Al iniciar una compra, el sistema DEBE guardar un snapshot inmutable de precio unitario, cantidad, subtotal y total.
- **FR-026**: Un cambio posterior de precio NO DEBE modificar retroactivamente una compra ya iniciada o confirmada.
- **FR-027**: La preferencia de Mercado Pago DEBE crearse a partir del snapshot de la compra, no del precio vigente en ese momento.
- **FR-028 a FR-036 (retirados del MVP)**: los requisitos de promociones, códigos, 2x1, descuentos y entradas bonificadas **no forman parte de los requisitos vigentes**. Se conservan los identificadores para no reutilizarlos y para trazabilidad histórica; las decisiones D-05 y D-12 quedan fuera del MVP. No DEBEN existir en el MVP tablas, columnas, endpoints, campos de API ni configuración de promociones.

### 6.4 Compra

- **FR-037**: El comprador DEBE poder seleccionar el evento antes de iniciar la compra, o acceder a una página de evento que fije ese contexto.
- **FR-038**: El sistema DEBE solicitar nombre, apellido, email y cantidad; DEBE validar formato, longitud y contenido en el backend.
- **FR-039**: El nombre y apellido DEBEN recortarse y no pueden quedar vacíos después del recorte.
- **FR-040**: El email DEBE validarse con formato de email y longitud máxima; DEBE usarse como destinatario de la entrada.
- **FR-041**: La cantidad DEBE ser un entero entre 1 y el máximo configurado del evento.
- **FR-042**: El inicio de compra DEBE ser idempotente mediante una clave enviada por el cliente; la misma clave con el mismo payload DEBE reutilizar la compra, y con payload distinto DEBE devolver conflicto. Si la compra asociada a la clave ya no tiene la reserva retenida (venció o fue liberada), DEBE responder `409 PAYMENT_EXPIRED` sin crear una preferencia nueva.
- **FR-043**: El sistema DEBE crear la compra en estado pendiente antes de redirigir a Mercado Pago.
- **FR-044**: El sistema DEBE redirigir a Mercado Pago usando una preferencia creada por el backend con el importe exacto del snapshot.
- **FR-045**: El sistema NO DEBE considerar el retorno del navegador como confirmación de pago.
- **FR-046**: El sistema DEBE informar al comprador los estados “procesando”, “pendiente”, “aprobado”, “rechazado” y “error”, sin prometer un resultado antes de la confirmación del backend.
- **FR-047**: El sistema DEBE rechazar compras cuando el evento no está publicado, la venta está cerrada, la venta no comenzó, la venta terminó o no hay capacidad.
- **FR-048**: El sistema DEBE proteger el flujo de compra contra doble envío, doble clic y reintentos de red.

### 6.5 Pagos, webhooks y seguridad transaccional

- **FR-049**: El backend DEBE verificar la firma del webhook según el mecanismo documentado por Mercado Pago y DEBE rechazar firmas inválidas o ausentes salvo en el perfil `APP_ENV=local` con el secreto de webhook vacío (`operations.md` §2.2). En los perfiles `staging` y `production`, la ausencia del secreto impide el arranque (FR-124).
- **FR-050**: El backend DEBE consultar el pago real en la API de Mercado Pago antes de cambiar el estado de la compra.
- **FR-051**: El backend DEBE verificar que el `external_reference` corresponda a la compra, que el importe y la moneda coincidan con el snapshot y que el estado sea aprobado antes de emitir. La comparación de importe DEBE normalizar el valor informado por el proveedor a `Decimal` con dos decimales y exigir igualdad exacta con `payments.amount`; los cargos adicionales del proveedor (por ejemplo, intereses de cuotas) se excluyen según el campo que la documentación oficial indique (verificación V-07 de `research.md` R19).
- **FR-052**: El procesamiento de un webhook DEBE ser atómico e idempotente, DEBE tolerar duplicados, reintentos, concurrencia y eventos fuera de orden, y NO DEBE depender de que el proveedor entregue la notificación una sola vez. La idempotencia del negocio DEBE estar respaldada por el lock de la fila del pago, actualizaciones condicionales verificadas por `rowcount` y la unicidad de tickets; el registro de notificaciones (`webhook_events`) sirve para auditoría y para reconocer duplicados ya procesados, no como única garantía (`data-model.md` §3.5, §4.9).
- **FR-053**: El backend DEBE registrar cada notificación con firma válida, con identificador del proveedor, resultado (`received`, `processing`, `processed`, `ignored`, `error`), cantidad de intentos y huella del payload, sin almacenar secretos.
- **FR-054**: El sistema DEBE garantizar que no se emitan entradas para pagos en cualquier estado distinto de los que §3.3.2 de `data-model.md` habilita para emisión, ni con monto, moneda o referencia inconsistentes.
- **FR-055**: Las transiciones de estado de pago DEBEN ser explícitas y seguir la tabla de `data-model.md` §3.3.2. Un estado del proveedor que implicaría retroceder (por ejemplo, `in_process` después de `approved`) NO DEBE aplicarse; DEBE registrarse y marcar revisión.
- **FR-056**: El sistema DEBE manejar todos los estados del proveedor según el mapeo de `data-model.md` §3.3.1–3.3.2, sin inventar condiciones comerciales (FR-113, FR-116).
- **FR-057**: La transición de estado del pago DEBE ser condicional y verificable (sobre `reservation_status = 'held'` para aprobar y sobre el estado de origen para el resto). La emisión de tickets, el cambio de estado del pago, la actualización de capacidad, el encolado del email y la marca `processed` de la notificación DEBEN ocurrir en una sola transacción. Si la transición condicional no se aplica, el sistema NO DEBE emitir tickets ni encolar un email duplicado.
- **FR-058**: El sistema DEBE prevenir la emisión duplicada de entradas mediante restricciones de unicidad y actualizaciones condicionales.
- **FR-059**: El sistema DEBE proteger los secretos de Mercado Pago, del scanner y del administrador; NO DEBE incluirlos en el repositorio, en logs ni en respuestas.
- **FR-060**: El sistema DEBE aplicar límites de tasa razonables a inicio de compra, vista de ticket y administración, y DEBE responder `429` con `Retry-After` al excederlos. Límites aprobados por el propietario el 2026-12-11 (D-27) y configurables: inicio de compra 60/min por IP y 5/min por email, vista de ticket y estado de pago 300/min por IP, administración 60/min, scanner 120/min (`contracts.md` §1.6). Los límites más finos por identidad o por evento pueden evolucionar después, sin introducir infraestructura no justificada.
- **FR-061**: El sistema DEBE registrar eventos de seguridad relevantes (firma inválida, intento de admin no autorizado, escaneo de evento incorrecto) sin datos personales innecesarios.

### 6.6 Entradas, QR y acceso

- **FR-062**: El sistema DEBE emitir una entrada por cada unidad comprada, con identificador único.
- **FR-063**: Cada entrada DEBE tener un token de acceso para visualización y un token de QR para validación, distintos entre sí.
- **FR-064**: El QR DEBE contener únicamente un token opaco; NO DEBE contener nombre, email, precio, documento ni datos personales.
- **FR-065**: La validez del QR DEBE determinarse exclusivamente en el backend contra el estado real de la entrada.
- **FR-066**: El comprador DEBE poder acceder a su entrada mediante un enlace seguro con token, sin crear cuenta.
- **FR-067**: La vista de entrada NO DEBE exponer el token de QR ni el email completo del comprador en el cuerpo de la respuesta.
- **FR-068**: La imagen del QR DEBE obtenerse mediante un endpoint asociado al token de acceso, sin exigir que el frontend conozca el token de QR.
- **FR-069**: La validación de una entrada DEBE ser atómica y DEBE permitir un solo uso exitoso, incluso con escaneos concurrentes.
- **FR-070**: El scanner DEBE requerir autenticación y DEBE operar mobile-first desde el navegador, sin aplicación nativa.
- **FR-071**: El scanner DEBE recibir contexto de evento y DEBE rechazar entradas de otro evento sin consumirlas (ver FR-121 para el evento operativo).
- **FR-072**: La respuesta del scanner NO DEBE incluir datos personales del comprador; solo resultado, motivo, estado y referencia opaca de la entrada.
- **FR-073**: El sistema DEBE enviar por email la información de las entradas generadas, con un enlace de acceso por entrada. El QR se muestra al abrir el enlace (servido por el endpoint basado en `access_token`); el email no contiene el `qr_token`.
- **FR-074**: El email DEBE encolarse una vez por compra, incluyendo todas las entradas de esa compra, y DEBE registrarse su estado de entrega. La entrega es "al menos una vez": un duplicado es posible solo si el proceso cae entre la aceptación del proveedor de email y la marca `sent` (`data-model.md` §3.6).
- **FR-075**: Una falla de email NO DEBE revertir la emisión de entradas; el envío DEBE reintentarse con backoff. Los errores permanentes DEBEN quedar en un estado terminal visible (`failed_permanent`), con posibilidad de reenvío controlado y auditado. La emisión no DEBE depender de que el SMTP esté disponible durante el webhook.
- **FR-076**: Una entrada NO DEBE volver a estado `active`. La cancelación de una entrada `active` ocurre por devolución **confirmada** por el proveedor (FR-021) o por corrección administrativa auditada; una entrada `used` solo puede cancelarse por corrección administrativa auditada, con decisión explícita sobre la capacidad. Los efectos de una devolución confirmada se aplican una sola vez (`data-model.md` §4.5).

### 6.7 Frontend y experiencia

- **FR-077**: La página de un evento publicado DEBE mostrar nombre, fecha, hora, lugar, precio, disponibilidad, máximo por compra y condiciones comerciales configuradas. Los textos "fecha a confirmar" y "hora a confirmar" solo aplican a vistas administrativas de borradores, porque un evento publicado siempre tiene fecha y hora (FR-004, FR-122).
- **FR-078**: La página del evento NO DEBE mostrar precios, fechas, disponibilidad ni condiciones distintas de las informadas por el backend.
- **FR-079**: El checkout DEBE mostrar el desglose de precio y el total calculados por el backend antes de redirigir al pago.
- **FR-080**: El checkout DEBE impedir cantidades fuera de rango y DEBE actualizar el máximo según disponibilidad y configuración.
- **FR-081**: La interfaz DEBE ser responsive y usable en teléfonos, tablets y escritorio.
- **FR-082**: La interfaz DEBE mostrar estados de carga, error, agotado, venta cerrada, pago pendiente y pago rechazado con mensajes claros.
- **FR-083**: La interfaz NO DEBE registrar datos personales, tokens ni secretos en consola.
- **FR-084**: La interfaz NO DEBE contener secretos ni claves privadas.
- **FR-085**: La interfaz DEBE respetar la zona horaria del evento al mostrar fecha y hora.

### 6.8 Evolución multi-evento

- **FR-086**: El sistema DEBE permitir listar eventos publicados con sus datos comerciales propios, sin mezclar precios, capacidades ni fechas. En el MVP solo el evento activo es público.
- **FR-087**: El sistema DEBE permitir una página independiente por evento identificada por `slug`.
- **FR-088**: Toda compra DEBE quedar asociada inequívocamente a un evento.
- **FR-089**: Precio, capacidad, límites y configuración visual DEBEN ser propios de cada evento.
- **FR-090**: El acceso a entradas DEBE conocer el evento correspondiente. El conocimiento del evento por parte del scanner (validación en puerta) es post-MVP (D-20) y se aplica cuando ese módulo exista.
- **FR-091**: Las entradas y operaciones históricas DEBEN conservarse y no reasignarse a otro evento.
- **FR-092**: Las rutas actuales DEBEN mantenerse o redirigirse de forma documentada cuando se habilite multi-evento.
- **FR-093**: El sistema NO DEBE mezclar datos de un evento con otro en listados, compras, tickets o validaciones.

### 6.9 Migraciones y conservación de datos

- **FR-094**: El implementador DEBE inspeccionar las migraciones existentes antes de crear una nueva y DEBE resolver explícitamente duplicados o múltiples heads.
- **FR-095**: Las migraciones DEBEN preservar pagos, entradas, compradores y registros históricos. El sistema NO DEBE permitir que el borrado administrativo de un evento o pago elimine en cascada tickets, pagos o registros de auditoría/conciliación; debe usarse borrado lógico o estados de cancelación. Todas las FKs entre entidades con historial DEBEN usar `ON DELETE RESTRICT` (`data-model.md` §1).
- **FR-096**: La base de datos DEBE crearse desde cero con migraciones versionadas y NO DEBE importar datos del proyecto original (D-10, D-13). El proyecto original permanece intacto y separado.
- **FR-097**: La migración NO DEBE eliminar y recrear tablas para simplificar el cambio.
- **FR-098**: Las migraciones DEBEN ser reversibles cuando sea técnicamente razonable; las excepciones DEBEN documentarse.
- **FR-099**: Las migraciones DEBEN probarse sobre una base de desarrollo aislada y restaurable, nunca directamente sobre producción durante el desarrollo.
- **FR-100**: El sistema DEBE mantener una única cabeza de Alembic después de la migración y DEBE verificarse con los comandos estándar.

### 6.10 Recuperación, operación y controles compensatorios

- **FR-101**: El sistema DEBE ofrecer un camino administrativo autenticado y auditable para reconciliar un pago **en cualquier estado** con el proveedor. La reconciliación DEBE consultar el estado real en el proveedor, aplicar exactamente el mismo algoritmo que el webhook (`data-model.md` §4.3) y ser idempotente. El retorno del navegador NO DEBE aprobar un pago.
- **FR-102**: El sistema DEBE ofrecer una resolución administrativa auditada de las revisiones abiertas (`data-model.md` §4.8). La emisión de entradas para un pago `late_approved` **no está habilitada**: la acción `issue_tickets` responde siempre `409 PAYMENT_STATE_CONFLICT` y no emite, porque B-08 resuelta no autoriza la emisión tardía. La salida es `close_review` con motivo o la gestión de devolución (FR-021).
- **FR-103**: La liberación de reservas vencidas DEBE ser idempotente y segura frente a ejecuciones simultáneas del proceso de limpieza, del webhook y de la reconciliación. Una reserva no puede liberarse dos veces ni liberarse después de convertirse en venta (condición `reservation_status = 'held'`).
- **FR-104**: La autenticación administrativa DEBE ser distinta de la del scanner y NO DEBE basarse en una credencial compartida entre ambos. El mecanismo está resuelto en D-11: credencial única, contraseña con hash seguro, sesión protegida por cookie firmada y sin cuentas de comprador. Toda operación administrativa sensible DEBE requerir autorización, registrar actor (a nivel de credencial) y motivo, y quedar auditada.
- **FR-105**: Los logs, mensajes de error y detalles de excepciones NO DEBEN contener secretos, tokens, emails completos, nombres completos ni cuerpos de solicitud con datos personales. La observabilidad DEBE usar identificadores opacos (por ejemplo `payment_id`, `event_id`, `request_id`).
- **FR-106**: Las garantías críticas de concurrencia, idempotencia, migraciones, restricciones e integridad referencial DEBEN probarse contra PostgreSQL real, aislado y descartable. SQLite solo puede usarse para pruebas unitarias que no dependan de la semántica de PostgreSQL.
- **FR-107**: El límite DEBE aplicarse **solo por compra**, con `max_tickets_per_purchase` (valor inicial 5). **No** existe límite acumulado por comprador, ni por correo, ni entre compras distintas, ni verificación de identidad (D-17). El sistema NO DEBE simular un límite por persona usando el email como identidad verificada.
- **FR-108**: Los controles del token de acceso que DEBEN existir son: token opaco, sin `qr_token` en la respuesta, `Cache-Control: no-store`, `Referrer-Policy: no-referrer` y rate limiting. La revocación administrativa **no existe** en esta especificación. Según D-16, el token **no vence por tiempo** mientras el evento esté vigente, sobrevive a una postergación hasta la nueva fecha y deja de permitir el acceso pasada la fecha definitiva o si la entrada fue cancelada por devolución confirmada. El corte es el fin del día siguiente a la fecha del evento, en su zona horaria (P-04, resuelto 2026-12-11); después la vista y el QR responden `410 TICKET_ACCESS_ENDED`.
- **FR-109**: La definición de `payments.status` DEBE ser consistente entre el modelo SQLAlchemy, el esquema PostgreSQL y las migraciones. La verificación DEBE incluir el tipo real, las restricciones, las cabezas de Alembic, el upgrade/downgrade en base aislada y los datos históricos; no se DEBE asumir un resultado sin evidencia.
- **FR-110**: El sistema DEBE permitir un reenvío de email controlado y auditado para compras cuyo envío falló de forma permanente, sin duplicar entradas ni correos ya entregados. La única excepción es el reenvío **forzado** por el propietario desde el panel (`force: true`), que exige motivo, queda auditado y no crea entradas.
- **FR-111**: La política comercial de reembolso, contracargo, liberación de capacidad y cancelación de tickets está aprobada en D-06 y DEBE implementarse según FR-021: solo una devolución **confirmada** por el proveedor cancela entradas `active` y libera capacidad; ningún otro cambio del proveedor lo hace automáticamente. Los puntos no definidos (devolución parcial, evento `cancelled`, canal de solicitud, entradas usadas) siguen en `decisions.md` §7 y no se inventan.
- **FR-112**: Los cambios administrativos concurrentes DEBEN detectarse y rechazarse de forma explícita (por ejemplo, control de versión optimista), sin sobrescribir silenciosamente datos comerciales.

### 6.11 Estados del proveedor, pago tardío y robustez operativa

- **FR-113**: El sistema DEBE modelar los estados locales `pending`, `in_process`, `approved`, `expired`, `rejected` (histórico), `late_approved`, `partially_refunded`, `refunded`, `in_mediation` y `charged_back`, y DEBE mapear cada estado del proveedor según `data-model.md` §3.3.1. Un estado desconocido NO DEBE emitir ni cambiar capacidad; DEBE abrir revisión con `UNKNOWN_PROVIDER_STATUS`.
- **FR-114**: Un intento de pago rechazado o cancelado en el proveedor NO DEBE cerrar la compra mientras su reserva siga retenida; la compra pasa a `expired` solo al vencer la reserva.
- **FR-115**: Si el proveedor informa un cobro aprobado para una compra cuya reserva ya fue liberada (`expired` o `rejected`), el sistema DEBE pasarla a `late_approved`, registrar el `merchant_payment_id`, abrir revisión con `LATE_APPROVAL`, emitir una alerta y NO DEBE emitir entradas ni modificar la capacidad. Una compra vencida **nunca** se aprueba normalmente ni emite entradas, ni siquiera si hay capacidad disponible: B-08 resuelta no autoriza la emisión tardía. El administrador gestiona la devolución, que se registra y sigue FR-021. El sistema DEBE además impedir, en la medida que permita la integración, que se complete un cobro sobre una reserva vencida, consultando el estado real del pago y no limitándose a ignorar notificaciones tardías. Un segundo cobro aprobado para una compra que **ya tiene entradas** NO DEBE cambiar su estado: DEBE registrarse, abrir revisión con `DUPLICATE_CHARGE`, emitir una alerta y NO DEBE emitir entradas adicionales ni modificar la capacidad. La detección DEBE ser posible desde el webhook, la reconciliación manual y el barrido de reconciliación.
- **FR-116**: Los estados posteriores a la aprobación (`partially_refunded`, `refunded`, `in_mediation`, `charged_back`) DEBEN registrarse como estados distintos, con `refunded_amount` cuando corresponda, revisión y alerta. Una devolución **confirmada** (`refunded`) DEBE cancelar las entradas `active` y liberar su capacidad exactamente una vez (D-06, excepción explícita a B-04); una devolución parcial, una mediación o un contracargo NO DEBEN cancelar entradas ni liberar capacidad automáticamente.
- **FR-117**: Una notificación cuyo procesamiento falló (`error`) o quedó incompleto (`received`, `processing`) DEBE poder reprocesarse en una entrega posterior. Solo las notificaciones `processed` o `ignored` DEBEN responderse como duplicadas sin reprocesar. La marca `processed` DEBE confirmarse en la misma transacción que los cambios de negocio. El backend DEBE responder `200` solo después de confirmar la transacción y `500` ante errores transitorios.
- **FR-118**: La preferencia de pago DEBE crearse con una vigencia que no exceda el vencimiento de la reserva (`expires_at`) y DEBE configurarse explícitamente solo con medios de **acreditación inmediata** (D-18); no se habilitan medios de acreditación diferida. Los campos concretos del proveedor y la lista de medios DEBEN confirmarse en su documentación oficial (V-02, V-03). Aun con esa alineación, el sistema DEBE tratar cualquier cobro posterior según FR-115.
- **FR-119**: El sistema DEBE incluir un barrido de reconciliación idempotente, ejecutable como comando, que consulte al proveedor los pagos con notificaciones en `error` y los pagos `pending`, `in_process` o `expired` dentro de una ventana configurable, y aplique el mismo algoritmo que el webhook. La recuperación NO DEBE depender de que el proveedor reintente las notificaciones.
- **FR-120**: El envío de emails DEBE usar un lease (`locked_until`): un registro en `sending` cuyo lease venció vuelve a ser elegible para envío. Un registro trabado NO DEBE bloquear el reenvío administrativo indefinidamente.
- **FR-121**: La validación en puerta DEBE depender de `events.validation_enabled`, independiente del estado de venta. La ruta con `event_slug` valida solo si el evento tiene la validación habilitada. Sin contexto de evento, el scanner DEBE responder `409 EVENT_CONTEXT_REQUIRED` sin validar ni consultar tickets (solo rechazo).
- **FR-122**: Un evento con `is_published = false` NO DEBE ser accesible por ninguna API pública (listado, detalle, compra): DEBE responder `404`. Solo la API administrativa lo expone.
- **FR-123**: La plataforma nueva NO DEBE implementar la funcionalidad legacy. La ruta heredada de validación responde `409 EVENT_CONTEXT_REQUIRED` para impedir validaciones sin evento (implementada el 2026-12-11 con el backend del scanner, D-20 modificada). `GET /v1/tickets/qr/{qr_token}.png` responde `404`. El proyecto original conserva sus propias rutas y enlaces (D-13); la base nueva no tiene tickets ni enlaces legacy.
- **FR-124**: La aplicación DEBE definir los perfiles `APP_ENV` = `local`, `test`, `staging`, `production`. En `staging` y `production` NO DEBE arrancar si falta una credencial obligatoria o si una credencial tiene un valor vacío o de ejemplo; NO DEBE usar SQLite; NO DEBE crear el esquema con `create_all`.
- **FR-125**: Mercado Pago sandbox DEBE usarse solo en los perfiles `local`, `test` y `staging`. El perfil `production` DEBE usar credenciales productivas y su verificación post-despliegue NO DEBE apuntar a sandbox.
- **FR-126**: El contenido del email DEBE construirse desde los datos del evento de la compra (no constantes globales) y DEBE omitir con gracia los campos opcionales vacíos (dirección, ciudad, textos).

### 6.12 Panel administrativo, compradores y datos opcionales

- **FR-127**: El panel administrativo DEBE exponer un listado paginado de compradores del evento con, como mínimo: nombre y apellido del comprador, email enmascarado, fecha de la compra, cantidad de entradas, estado del pago y estado de las entradas. El listado es de solo lectura y requiere sesión administrativa (D-21).
- **FR-128**: El listado de compradores NO DEBE exponer tokens, secretos ni datos de pago sensibles. El email completo solo puede obtenerse mediante una acción administrativa explícita, con motivo registrado y auditada (D-21), consistente con FR-105; la conservación de ese registro sigue la política de retención de D-19.
- **FR-129**: Cada entrada PUEDE llevar un nombre de acompañante **opcional**, capturado al iniciar la compra, almacenado como snapshot y devuelto en la vista de la entrada. El dato NO DEBE usarse para validar identidad, NO habilita transferencia ni reventa y NO altera el límite de 5 entradas por compra (D-22).
- **FR-130**: El MVP NO DEBE incluir registro manual de ingresos ni check-in manual. La métrica de entradas usadas se actualiza únicamente por la validación automática del scanner (D-20 modificada, D-23).
- **FR-131**: El administrador DEBE poder marcar manualmente el estado de realización del evento (`scheduled`, `suspended`, `postponed`), independiente de `sales_status`, con auditoría. Un evento suspendido o postergado habilita la solicitud de devolución según FR-021; el sistema NO DEBE iniciar devoluciones masivas ni automáticas. Se puede postergar sin fecha nueva ("fecha a confirmar", P-05 resuelto 2026-12-11): el evento sigue visible, las entradas siguen válidas y no vencen, y no se vende hasta cargar la fecha. Un evento suspendido no vende (D-26).

---

## 7. Requisitos no funcionales

- **NFR-001 (Seguridad)**: secretos fuera del repositorio; HTTPS en producción; tokens comparados en tiempo constante; logs sin PII ni secretos.
- **NFR-002 (Integridad)**: invariantes de capacidad y de emisión verificables en base de datos y en pruebas concurrentes.
- **NFR-003 (Disponibilidad)**: el flujo de compra debe degradar con mensajes claros si Mercado Pago o el email fallan; la emisión no depende del email.
- **NFR-004 (Rendimiento)**: la consulta de disponibilidad y el inicio de compra deben responder en menos de 500 ms p95 en condiciones normales; la validación de QR en menos de 500 ms p95 cuando el módulo de scanner exista (post-MVP, D-20).
- **NFR-005 (Accesibilidad)**: formularios con etiquetas, foco visible, contraste adecuado y navegación por teclado.
- **NFR-006 (Observabilidad)**: logs estructurados con identificador de solicitud; auditoría de configuración y de webhooks; alertas ante pagos con monto inconsistente, `late_approved`, cambios post-aprobación, notificaciones en `error` y diferencias de conciliación de capacidad.
- **NFR-007 (Mantenibilidad)**: los datos comerciales no deben requerir despliegue; los cambios de esquema deben ser migraciones versionadas.
- **NFR-008 (Compatibilidad)**: navegadores modernos de teléfonos y escritorio; Next.js Pages Router existente; FastAPI/PostgreSQL existentes.
- **NFR-009 (Privacidad)**: minimización de datos; no exponer email completo en la vista pública del ticket; no incluir PII en QR.
- **NFR-010 (Operación)**: migraciones con backup previo; despliegue con migración explícita y verificable; posibilidad de rollback documentada.
- **NFR-011 (Pruebas PostgreSQL)**: las pruebas de concurrencia, idempotencia, migraciones, restricciones e integridad referencial deben ejecutarse contra PostgreSQL real y descartable. SQLite no es evidencia suficiente para esas garantías.
- **NFR-012 (Logging seguro)**: el registro estructurado debe excluir secretos, tokens y PII, incluidos los detalles de excepciones; debe permitir correlacionar un incidente por identificadores opacos.

---

## 8. Entidades clave (nivel negocio)

- **Evento**: identidad comercial, fecha/hora/zona, lugar, precio base, capacidad, límites, publicación, venta, configuración visual y textos.
- **Compra/Pago**: operación económica de un comprador para un evento, con snapshot de precio, importe, estado e idempotencia.
- **Entrada/Ticket**: unidad emitida, con token de acceso, token de QR, estado y uso.
- **Notificación de pago**: registro de cada webhook con firma válida, su resultado y sus intentos.
- **Revisión de pago**: caso abierto que requiere decisión humana (pago tardío, inconsistencia, cambio post-aprobación).
- **Envío de email**: registro de entrega pendiente/enviada/fallida con reintentos.
- **Auditoría de configuración**: historial inmutable de cambios comerciales.
- **Transición de pago**: historial de estados para trazabilidad y conciliación.

El detalle técnico, campos, relaciones, restricciones e índices está en `data-model.md`.

---

## 9. Criterios de éxito verificables

- **SC-001**: Se puede cambiar nombre, precio, fecha, capacidad, lugar y estado de venta mediante el mecanismo de configuración, y el cambio se refleja en la API y la página sin modificar archivos de código ni redesplegar.
- **SC-002**: Con capacidad pendiente, el sistema no permite publicar ni vender; devuelve un error explícito y no reserva capacidad.
- **SC-003**: Una solicitud de 6 entradas es rechazada por el backend con error de validación, aunque el frontend haya sido manipulado.
- **SC-004**: Una solicitud que incluya precio o total es rechazada o ignorada; el importe final siempre coincide con el cálculo del backend.
- **SC-005**: Un cambio de capacidad genera auditoría y se rechaza si dejaría la capacidad por debajo de las unidades comprometidas; las compras ya iniciadas no se ven afectadas.
- **SC-006**: Un webhook entregado 10 veces, incluidas entregas concurrentes, produce un solo conjunto de tickets y una sola transición de estado.
- **SC-007**: Ningún pago en estado `pending`, `in_process`, `expired`, `rejected`, `late_approved`, `partially_refunded`, `refunded`, `in_mediation`, `charged_back` ni con monto/moneda/referencia inconsistentes produce tickets automáticamente.
- **SC-008**: En una prueba concurrente con capacidad 10 y 50 intentos, `reservas + ventas <= 10` y no se emite más de lo permitido.
- **SC-009**: Dos escaneos simultáneos del mismo QR producen exactamente un resultado válido. (Post-MVP, D-20.)
- **SC-010**: Un ticket del Evento A escaneado con contexto del Evento B es rechazado y no se consume. (Post-MVP, D-20.)
- **SC-011**: La base nueva se crea desde cero, sin importar pagos, tickets ni compradores del proyecto original; el proyecto original sigue intacto y accesible por separado (D-10, D-13).
- **SC-012**: El flujo completo (configurar, comprar, pagar, emitir, enviar y visualizar) se puede ejecutar en un entorno de desarrollo aislado con base de datos descartable. El paso de validación en puerta es post-MVP (D-20) y no forma parte de este criterio.
- **SC-013**: Con dos eventos configurados, solo el evento activo es público y cada compra queda asociada al evento elegido sin mezclar datos.
- **SC-014**: Un webhook con importe distinto al snapshot no emite tickets y deja la compra marcada para revisión, con registro de auditoría.
- **SC-015**: Todo cambio comercial genera un registro de auditoría con actor (a nivel de la credencial administrativa, D-11), fecha, valores anteriores, valores nuevos y motivo.
- **SC-016**: Un fallo de email no revierte la emisión; el envío queda pendiente y se reintenta; un correo marcado `sent` no se reenvía automáticamente; un registro `sending` con lease vencido se reintenta.
- **SC-017**: Los secretos de Mercado Pago, scanner y administración no están en el árbol de trabajo versionado, valores por defecto (incluido `docker-compose.yml`) ni logs, y B-02 está cerrado según su criterio único.
- **SC-018**: `alembic heads` devuelve una sola cabeza y la migración se aplica y revierte en una base aislada, salvo excepciones documentadas.
- **SC-019**: Con una reserva vencida y liberada, un webhook aprobado (y, por separado, una reconciliación) deja el pago en `late_approved`, sin tickets, con los contadores de capacidad sin cambios y una revisión abierta. Ejecutado dos veces, el resultado es idéntico.
- **SC-020**: Una notificación cuyo primer procesamiento falló de forma simulada se reprocesa en la entrega siguiente y produce el mismo resultado que un procesamiento exitoso único.
- **SC-021**: Para cada estado de §3.3.1 de `data-model.md` (incluidos `in_process`, `authorized`, `in_mediation`, `charged_back`, devolución parcial y un valor desconocido), una prueba verifica el estado local resultante, que no se emiten tickets fuera de lo permitido y que la capacidad no cambia automáticamente después de la aprobación.
- **SC-022**: Un registro de email en `sending` con lease vencido es tomado nuevamente por el remitente y termina en `sent` o `failed`.
- **SC-023**: Un evento en borrador responde `404` en todas las rutas públicas y no expone precio ni otros datos.
- **SC-024**: Con la venta cerrada y `validation_enabled = true`, el scanner valida una entrada del evento; con `validation_enabled = false`, responde `409 VALIDATION_NOT_ENABLED` sin consumirla. (Post-MVP, D-20.)

---

## 10. Supuestos

- Mercado Pago seguirá siendo el procesador de pagos y enviará notificaciones al backend.
- Se usará una única cuenta receptora de Mercado Pago; no se implementará split payments.
- El comprador no crea cuenta; accede por token.
- El email del comprador es válido y puede recibir HTML simple.
- La plataforma se implementa sobre una **base de datos nueva**; no se importan datos del proyecto original (D-10 y D-13 resueltos). El nombre comercial del evento inicial sigue pendiente.
- La zona horaria del evento es Argentina; la moneda es ARS para el objetivo inmediato.
- El scanner es una interfaz web; no habrá aplicación nativa.
- La capacidad se confirmará antes de abrir la venta; mientras tanto el evento queda en borrador.
- Las promociones (2x1, códigos, descuentos, bonificadas) no forman parte del MVP: no se implementan ni se habilitan (D-05, D-12 fuera del MVP).
- El MVP opera un solo evento activo; el marketplace y la administración multi-organizador quedan fuera de esta etapa.
- La contabilidad de capacidad está aprobada (B-04, 2026-11-06): disponibilidad = `capacity - reserved_quantity - sold_quantity`; aprobar convierte la reserva en venta y nunca libera capacidad.
- El límite por compra se aplica por transacción. No existe una identidad de comprador estable que permita aplicar y verificar un límite por persona entre compras distintas; esa limitación se documenta y no se simula con el email.
- El `access_token` no vence por tiempo mientras el evento esté vigente; deja de permitir el acceso pasada la fecha definitiva o si la entrada fue cancelada por devolución confirmada (D-16, resuelta 2026-11-26). El corte es el fin del día siguiente a la fecha del evento, en su zona horaria (P-04, resuelto 2026-12-11). No existe revocación administrativa general.
- Un cobro aprobado después de liberada la reserva nunca emite entradas ni ocupa capacidad (FR-115, B-08 resuelta 2026-11-26); el administrador gestiona la devolución.
- Los nombres de estados, campos y comportamientos del proveedor citados en esta especificación deben confirmarse en la documentación oficial vigente de Mercado Pago (`research.md` R19). Ningún requisito asume un comportamiento del proveedor sin esa verificación.

---

## 11. Dependencias

- Enmienda constitucional B-01 **aplicada en esta copia** (constitución v1.1.0); no requiere una nueva aprobación para el alcance multi-evento.
- Decisiones del propietario pendientes: D-01..D-04, D-07..D-09, D-14, D-15 y D-19, según las puertas de `decisions.md` §5, (`decisions.md` §7: P-01, P-04, P-05 y P-07 se resolvieron el 2026-12-11 y P-02 y P-03 el 2026-12-12 con D-29 y D-30). B-01, B-04, B-08, D-06, D-10, D-11, D-13, D-16..D-18 y D-20..D-23 están resueltas; D-05 y D-12 quedaron fuera del MVP.
- Verificación de la documentación oficial de Mercado Pago (`research.md` R19).
- Credenciales de Mercado Pago sandbox y producción rotadas y fuera del repositorio.
- Servicio SMTP o proveedor de email configurado.
- Base de datos PostgreSQL de desarrollo aislada y una copia restaurable para ensayar migraciones.
- Revisión independiente de esta especificación antes de implementar.

---

## 12. Fuera de alcance

- Cuentas de comprador, login de comprador, área personal. (El login administrativo sí está en alcance: D-11.)
- Aplicación móvil nativa.
- Marketplace, múltiples organizadores, multi-tenant.
- Asientos numerados, selección de butacas, mapas de sala.
- Multi-moneda y pagos internacionales.
- Motor genérico de cupones, descuentos acumulables, campañas complejas y **todo tipo de promociones, códigos, 2x1 y entradas bonificadas** (fuera del MVP; D-05 y D-12 no aprobadas).
- Automatización de devoluciones y conciliación contable completa.
- Facturación electrónica.
- Lista de espera, transferencia de entradas, reventa.
- Offline-first del scanner.
- Administración multi-evento con roles y permisos por organizador (futuro).
- Cambios de infraestructura (Redis, colas, Kubernetes) no justificados.

---

## 13. Decisiones del propietario (pendientes y resueltas)

El registro completo, con responsable, opciones, recomendación técnica, consecuencia de no decidir, comportamiento seguro mientras está pendiente y tareas bloqueadas, está en `decisions.md`. Esta tabla es un resumen y no define bloqueos: los criterios de bloqueo están únicamente en `decisions.md` §5.

| ID | Decisión | Puerta afectada |
|---|---|---|
| D-01 | Fecha definitiva (12 o 13/12/2026 u otra). | G-VENTA |
| D-02 | Capacidad total. | G-VENTA |
| D-03 | Precio final (ARS 10.000 es referencia provisional). | G-VENTA |
| D-04 | Horario. | G-VENTA |
| D-05 | Activación y regla del 2x1. | Fuera del MVP (no aprobada) |
| D-06 | Política de reembolsos, mediaciones y contracargos. | **Resuelta (2026-11-26)**: realizado sin devolución por inasistencia; suspendido/postergado con devolución solo a pedido y de entradas no usadas; confirmación del proveedor obligatoria; contracargos manuales. Pendientes P-01..P-03, P-06. |
| D-07 | Ventana de venta. | Ninguna |
| D-08 | Dirección y ciudad. | Ninguna |
| D-09 | Descripción, artistas, textos e imágenes. | Ninguna |
| D-10 | Plataforma nueva o reutilización del proyecto original. | **Resuelta**: plataforma nueva con base de datos nueva; sin importación. |
| D-11 | Mecanismo de autenticación administrativa. | **Resuelta (2026-11-06)**: credencial única, hash seguro, sesión con cookie firmada y auditoría; sujeto a B-06 (custodia y rotación) |
| D-12 | ¿El máximo por compra incluye bonificadas? | Fuera del MVP (no aprobada) |
| D-13 | ¿El proyecto original sigue accesible? | **Resuelta**: el proyecto original permanece intacto y separado; la base nueva no tiene rutas legacy. |
| D-14 | Cuenta de Mercado Pago. | G-OPS, G-VENTA |
| D-15 | Proveedor y remitente de email. | G-OPS, G-VENTA |
| D-16 | Expiración, revocación o aceptación del riesgo del `access_token`. | **Resuelta (2026-11-26)**: sin vencimiento por tiempo mientras el evento esté vigente; deja de permitir acceso pasada la fecha definitiva o si la entrada se canceló por devolución confirmada. Pendiente P-04 (instante exacto). |
| D-17 | Límite por persona entre compras. | **Resuelta (2026-11-26)**: solo límite de 5 por compra; sin límite acumulado por comprador ni por correo. |
| D-18 | Medios de pago permitidos y vigencia de la preferencia. | **Resuelta (2026-11-26)**: solo medios de acreditación inmediata; la lista concreta se verifica en V-02/V-03 (P-07). |
| D-19 | Retención de datos personales y backups. | G-VENTA (decidida o aceptada) |
| D-20 | Scanner QR postergado. | **Resuelta**: post-MVP, no bloqueante. **Modificada (2026-12-11)**: backend implementado; pantalla pendiente |
| D-21 | Listado de compradores. | **Resuelta**: obligatorio en el MVP |
| D-22 | Nombres de acompañantes. | **Resuelta**: opcionales, por entrada |
| D-23 | Registro manual de ingresos. | **Resuelta**: fuera del MVP |

**Las decisiones abiertas no pueden ser resueltas por un agente; las resueltas se registran con evidencia.**

**Pendientes derivados**: D-06, D-16, D-17, D-18 y B-08 están resueltas, pero dejaron puntos no definidos (P-01..P-07) que se listan en `decisions.md` §7. El 2026-12-11 se resolvieron P-01, P-04, P-05 y P-07, y P-06 conservó el comportamiento por defecto. El 2026-12-12 se resolvieron P-02 (D-29: cancelar un evento devuelve el dinero a cada comprador automáticamente) y P-03 (D-30: botón de devolución con confirmación por email). No quedan pendientes derivados abiertos.

---

## 14. Glosario

- **Snapshot de compra**: copia inmutable de precio unitario, cantidad e importes al iniciar la compra.
- **Promoción**: mecanismo comercial (2x1, códigos, descuentos, bonificadas) **retirado del MVP**; no se implementa ni se habilita.
- **Reserva retenida**: unidades de una compra con `reservation_status = 'held'`.
- **Unidades vendidas**: entradas `active` + `used` + `cancelled` sin capacidad liberada (`sold_quantity`).
- **Capacidad comprometida**: reservas retenidas + unidades vendidas.
- **Pago tardío** (`late_approved`): cobro aprobado por el proveedor después de liberada la reserva de la compra.
- **Revisión**: caso con `review_required = true` que requiere una decisión administrativa explícita.
- **Evento publicado**: visible en la API pública. Un evento no publicado responde `404` públicamente.
- **Evento en venta**: `sales_status = 'on_sale'`; acepta compras nuevas.
- **Evento con validación habilitada**: `validation_enabled = true`; el scanner puede validar sus entradas.
- **Evento suspendido**: `occurrence_status = 'suspended'`; el evento no se realiza y habilita la solicitud de devolución (D-06).
- **Evento postergado**: `occurrence_status = 'postponed'`; las entradas conservan su validez hasta la nueva fecha y el comprador puede solicitar devolución (D-06).
- **Idempotencia**: misma operación repetida no produce efectos duplicados.
- **Contexto de evento del scanner**: evento para el cual el operador está validando entradas.

---

## 15. Estado de la especificación

Esta especificación es un **borrador completo** (cuarta corrección documental, 2026-11-26). Incorpora las decisiones del propietario D-06 (devoluciones, suspensiones, postergaciones y contracargos), D-16 (acceso sin vencimiento por tiempo), D-17 (solo límite por compra), D-18 (solo medios de acreditación inmediata) y B-08 (compras vencidas y pagos tardíos, sin emisión tardía). Conserva las decisiones D-20 a D-23 y las aprobaciones D-11 y B-04 (2026-11-06). No reemplaza a `001-compra-entrada` como registro histórico.

**No se autoaprueba**: la aprobación del propietario, el veredicto de preparación y las condiciones que restan para implementar se registran en `audit/FINAL_DOCUMENTATION_READINESS_REPORT.md` y en `audit/T009-INDEPENDENT-REVIEW-REPORT.md`. Los criterios de bloqueo siguen siendo los de `decisions.md` §5 (G-DOC, G-PREP, G-IMPL, G-OPS, G-VENTA). La corrección documental está registrada en `traceability.md`. Ningún hallazgo de código se considera resuelto por haber sido documentado; la implementación y las pruebas siguen pendientes. Las promociones (2x1, códigos, bonificadas) quedaron **fuera del MVP** y sus requisitos fueron retirados, no aprobados.