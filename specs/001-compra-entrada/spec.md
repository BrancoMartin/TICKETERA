# Specification: Compra y emisión de entrada

**Feature**: Compra y emisión de entrada para el Festival Wachín
**Short Name**: compra-entrada
**Directory**: specs/001-compra-entrada
**Created**: 2026-09-04

## Purpose
Permitir a los compradores adquirir una entrada para el Festival Wachín mediante un proceso fluido que incluye la recopilación de datos personales, procesamiento de pago a través de Mercado Pago y generación automática de un ticket digital con QR único. El sistema debe garantizar que el pago sea confirmado por el backend antes de emitir cualquier entrada válida. El comprador accede al ticket mediante un enlace seguro por email sin necesidad de crear una cuenta.

**Datos del Evento:**
- **Fecha**: 07/11/2026
- **Hora**: 16:00
- **Lugar**: Villa Amelia
- **Precio anticipada**: ARS 7.000
- **Capacidad máxima**: 150 personas
- **Máximo de entradas por compra**: 5

El sistema debe impedir que se vendan más de 150 entradas y limitar la compra a 5 entradas por persona/transacción.

## User Scenarios & Testing

### Clarifications
*Session 2026-09-04*

- **Q: Estructura oficial de estados Payment y Ticket.** A: Payment: pending, approved, rejected, refunded. Ticket: active, used, cancelled.
- **Q: Acceso del comprador sin cuenta.** A: El comprador accede por URL/token único por email, sin crear cuenta de usuario.
- **Q: Validez QR al copiarse/capturar.** A: La validez se determina exclusivamente por el backend. Copiar o hacer captura de pantalla del QR no genera una entrada válida nueva.
- **Q: Regla de uso único con intentos concurrentes.** A: El backend acepta múltiples intentos de validación, pero solo el primero (o el ganador de la carrera de condiciones) consume el estado "active" → "used". Los intentos posteriores ven el estado ya cambiado y son rechazados.
- **Q: Métrica de tiempo en criterios de éxito.** A: Eliminar "10 minutos" y reemplazar con criterio cualitativo de "flujo completado sin demoras excesivas".

### Escenario 1: Comprador accede a la web del festival y ve información del evento
- **Precondición**: El comprador tiene acceso a la web del Festival Wachín
- **Pasos**:
  1. El comprador ingresa a la página principal del festival
  2. El comprador visualiza la información del evento (fecha, lugar, descripción)
- **Resultado esperado**: El comprador ve la información del evento correctamente exhibida

### Escenario 2: Comprador inicia la compra de una entrada
- **Precondición**: El comprador ha visto la información del evento y decide comprar
- **Pasos**:
  1. El comprador hace clic en el botón "Comprar entrada"
  2. El sistema muestra el formulario de datos personales
- **Resultado esperado**: El formulario de datos personales se muestra correctamente

### Escenario 3: Comprador ingresa datos y es dirigido a Mercado Pago
- **Precondición**: El comprador ha completado el formulario de datos personales
- **Pasos**:
  1. El comprador ingresa nombre, apellido y email en el formulario
  2. El sistema valida que los datos sean correctos
  3. El sistema redirige al comprador a la pantalla de pago de Mercado Pago
- **Resultado esperado**: El comprador es redirigido a la pantalla de pago de Mercado Pago

### Escenario 4: Backend confirma pago y genera entrada
- **Precondición**: El comprador ha completado el pago en Mercado Pago y es redirigido de regreso al sistema
- **Pasos**:
  1. El backend recibe la notificación del evento de pago de Mercado Pago
  2. El.backend confirma el estado real del pago contra Mercado Pago (Payment: pending → approved)
  3. Si el pago está confirmado (Payment: approved), el backend genera una entrada digital (Ticket: active) con identificador único y QR único
  4. Si el pago no está confirmado (Payment: rejected/pending), el backend no genera la entrada y muestra un mensaje de error
- **Resultado esperado**: Una entrada digital válida es generada solo después de confirmar el pago real con Mercado Pago. El estado del Payment pasa de pending a approved antes de generar el ticket.

### Escenario 5: Comprador accede a su entrada desde la web
- **Precondición**: La entrada ha sido generada tras pago confirmado
- **Pasos**:
  1. El comprador hace clic en el enlace seguro recibido por email (URL con token único)
  2. El sistema valida el token y muestra la entrada digital con QR
  3. **Nota**: No se requiere login ni cuenta de usuario para acceder
- **Resultado esperado**: La entrada digital con QR es mostrada al comprador

### Escenario 6: Sistema envía la entrada por email
- **Precondición**: La entrada ha sido generada tras pago confirmado
- **Pasos**:
  1. El sistema envía un email al comprador con la entrada y el QR adjuntos o un enlace de acceso seguro
  2. El email contiene los datos de la entrada y el QR
- **Resultado esperado**: El email es enviado correctamente con los datos de la entrada

### Escenario 7: Personal administrativa utiliza scanner en la puerta
- **Precondición**: Personal autorizado tiene acceso a la interfaz `/admin/scanner` desde un teléfono
- **Pasos**:
  1. Personal abre la interfaz `/admin/scanner` en un teléfono (diseño mobile-first)
  2. Personal abre la cámara y escanea el QR del ticket del asistente
   3. El sistema envía el token del QR al backend
  4. El backend determina si la entrada es válida consultando el estado real en la base de datos
  5. Se muestra en pantalla:
     - 🟢 **Entrada válida / acceso permitido** (si ticket estado es `active`, se cambia a `used`)
     - 🔴 **Entrada inválida / ya utilizada / cancelada** (si ticket estado es `used` o `cancelled`)
  6. Si es válida, el ticket cambia de estado `active → used` de forma atómica
- **Resultado esperado**: El ingreso al evento se permite o rechaza según el estado real del ticket en el backend. Ante escaneos concurrentes, exactamente uno puede consumir una entrada válida.

### Escenario 8: Comprador visualiza su ticket previamente adquirido desde la web
- **Precondición**: El comprador tiene el email de confirmación y quiere visualizar nuevamente su ticket
- **Pasos**:
  1. El comprador accede al enlace seguro recibido por email
  2. El sistema valida el token y muestra la entrada digital completa
- **Resultado esperado**: El comprador puede visualizar nuevamente su ticket con todos los datos y el QR

## Functional Requirements

### FR-001: Mostrar información del festival
- El sistema debe exhibir información del Festival Wachín:
  - Nombre del evento: "Festival Wachín"
  - Fecha: 07/11/2026
  - Hora: 16:00
  - Lugar: Villa Amelia
  - Precio anticipada: ARS 7.000
  - Capacidad: 150 personas

### FR-002: Formulario de datos personales para compra
- El sistema debe solicitar y validar nombre, apellido y email del comprador antes de iniciar el proceso de pago
- **Validaciones**:
  - Nombre y apellido deben contener solo letras y espacios
  - El email debe tener formato válido
- **Límite de compra**: Máximo 5 entradas por compra

### FR-003: Redirección a Mercado Pago
- Al completar el formulario de datos personales, el sistema debe redirigir al comprador a la pantalla de pago de Mercado Pago
- Se utilizará una única cuenta receptora de Mercado Pago para este evento
- No implementar Split Payments

### FR-004: Confirmación de pago por backend (Principio Crítico)
- El backend debe confirmar el estado real del pago con Mercado Pago **antes** de emitir cualquier entrada
- **Crítico**: Una redirección exitosa desde Mercado Pago por sí sola no constituye confirmación del pago
- El estado del Payment debe pasar de `pending` a `approved` antes de generar el ticket

### FR-005: Generación de entrada digital única
- Una vez confirmado el pago (Payment: approved), el sistema debe generar una entrada digital con estado `active` con:
  - Identificador único por ticket (UUID)
  - QR único por ticket, cuyo estado de validez es determinado exclusivamente por el backend
- El identificador y QR deben estar vinculados al evento Festival Wachín y al comprador (únicamente por email)
- **Importante**: Copiar o hacer captura de pantalla del QR no genera una entrada válida nueva. La validez del ticket depende del estado en el backend.

### FR-006: Contenido de la entrada digital
- La entrada visualizada debe contener:
  - Festival Wachín
  - Fecha: 07/11/2026
  - Hora: 16:00
  - Lugar: Villa Amelia
  - Nombre del comprador
  - Apellido del comprador
  - Tipo de entrada
  - Precio: ARS 7.000
  - Identificador de entrada
  - QR único

### FR-007: Acceso a entrada desde la web (sin cuenta)
- El comprador debe poder consultar/acceder a su entrada digital desde la web
- **Notas**: 
  - No se requiere cuenta de usuario para acceder al ticket
  - El acceso se realiza mediante URL/token único enviado por email
  - El modelo de "área personal" o "login" está fuera del alcance del MVP

### FR-008: Envío de entrada por email
- El sistema debe enviar la entrada generada al email del comprador
- El email debe contener los datos de la entrada y el QR

### FR-009: Scanner web para personal del evento
- El sistema debe incluir una interfaz web en `/admin/scanner` para personal autorizado
- Debe estar diseñada para utilizarse principalmente desde un teléfono
- **Flujo**:
  1. Personal abre `/admin/scanner`
  2. El navegador solicita acceso a la cámara
  3. Se escanea el QR
  4. El token se envía al backend
  5. El backend determina el estado real de la entrada
  6. Si es válida y está `active`, se consume atómicamente y se muestra acceso permitido
  7. Si ya fue utilizada, cancelada, inexistente o inválida, se muestra acceso rechazado
- **No crear aplicación móvil nativa**

## Data Model

### Event
- **Tabla**: `events` con un único registro (Festival Wachín)
- **Campos**: id, name, date, time, location, capacity, reserved_quantity, price
- **Nota**: Es una tabla real, no una constante hardcodeada
- **Capacidad**: Se controla con `reserved_quantity` (reservado en inicio de compra, consumido en aprobación, liberado en rechazo)

### Payment (Mercado Pago)
- **Estados oficiales**: `pending`, `approved`, `rejected`, `refunded`
- **Referencia**: ID de la transacción en Mercado Pago
- **Relación**: Uno-a-muchos con Ticket (una compra genera hasta 5 entradas)
- **Flujo**: `pending` → `approved` (después de confirmación backend) o `rejected`/`refunded`

### Ticket (Entry)
- **Estados oficiales**: `active`, `used`, `cancelled`
- **Identificador**: Identificador único generado por el sistema (UUID)
- **QR**: Código QR único asociado al ticket. **La validez es determinada exclusivamente por el backend**. Copiar o hacer captura de pantalla del QR no cambia el estado del ticket ni genera una entrada válida nueva.
- **Datos del comprador**: nombre, apellido, email (almacenados en el ticket para consulta independiente)
- **Relaciones**: FK → events.id; FK → payments.id
- **Transiciones de estado**:
  - `active` → `used` (cuando el scanner valida el ticket exitosamente por primera vez)
  - `active` → `cancelled` (si el pago es reembolsado o falla después de generar la entrada)
  - No hay transición inversa

### Access Token
- **Ubicación**: Columna `access_token` en la tabla Ticket (no es una tabla separada)
- **Formato**: UUID único por ticket
- **Propósito**: Permitir al comprador acceder a ver su entrada sin crear cuenta
- **Validez**: Nunca expira para MVP; no se consume al ver el ticket

## Success Criteria

### SC-001: Flujo de compra completado
- Un comprador puede completar la compra de una entrada desde el inicio hasta la recepción del email con el ticket
- **Criterio reemplazado**: Flujo completado sin demoras excesivas (en lugar de "menos de 10 minutos")

### SC-002: Generación de entrada solo tras pago confirmado
- El sistema nunca genera una entrada válida si el backend no ha confirmado el pago real con Mercado Pago
- Se deben registrar y reproducir casos de pago fallido o pendiente
- El estado Payment debe ser `approved` antes de crear Ticket estado `active`

### SC-003: Cada entrada tiene QR único
- Cada entrada generada debe poseer un QR único que no sea replicable de otra entrada
- La validación del QR debe ser server-side
- **Aclaración**: Copiar o hacer captura de pantalla del QR no genera una entrada válida nueva. La validez depende del estado backend (active/used/cancelled).

### SC-004: Email de entrada enviado
- Después de confirmado el pago, el sistema debe enviar el email con la entrada dentro de los minutos siguientes
- **Nota**: Sin métrica de tiempo arbitraria; se garantiza envío dentro de ventana razonable

### SC-005: Experience mobile-first
- Todo el flujo de compra debe ser funcional y usable en dispositivos móviles (teléfonos y tablets)

## Key Entities

### Entry (Ticket)
- **Identificador**: Identificador único generado por el sistema (UUID o similar)
- **QR**: Código QR único asociado al ticket, para validación en escaner. Validez determinada exclusivamente por backend.
- **Estado**: `active`, `used`, `cancelled` (estados oficiales definidos)
- **Datos del comprador**: nombre, apellido, email (almacenados momentáneamente para proceso de compra)
- **Evento**: Festival Wachín (único evento del sistema)
- **Relaciones**: Vinculado a Payment (FK); Vinculado a Event (FK)
- **Transiciones**: `active` → `used` (primer escaneo exitoso); `active` → `cancelled` (reembolso/pago fallado posterior)

### Payment (Mercado Pago)
- **Estados**: `pending`, `approved`, `rejected`, `refunded` (estados oficiales definidos)
- **Referencia**: ID de la transacción en Mercado Pago
- **Relación**: Uno-a-muchos con Ticket (una compra genera hasta 5 entradas)
- **Flujo de transición**: `pending` → `approved` (backend confirma) o `pending` → `rejected`/`refunded`

### User Access
- **Sin cuenta de usuario**: El comprador no necesita crear una cuenta
- **Acceso por email**: URL/token único enviado al email permite ver/acceder al ticket
- **Identificación**: El comprador es identificado por la dirección de email proporcionada en el formulario de compra

## Assumptions
- El procesador de pagos Mercado Pago enviará notificaciones de evento al backend después del pago del comprador
- Se utilizará una única cuenta receptora de Mercado Pago para este evento
- No implementar Split Payments
- El email del comprador es válido y capaz de recibir emails con contenido HTML/texto simple
- No se requieren cuentas de usuario permanentes para el proceso de compra
- El festival es un único evento (no hay necesidad de selección de fecha/hora en la compra)
- El acceso al ticket no requiere login; se usa URL/token único por email
- El scanner es una interfaz web, no una aplicación móvil nativa

## Clarifications (Session 2026-09-04)
Estas aclaraciones fueron integradas en esta spec mediante el proceso `speckit-clarify`:
- Payment estados: pending, approved, rejected, refunded
- Ticket estados: active, used, cancelled
- Acceso al ticket sin cuenta de usuario (URL/token por email)
- Validez QR determinada exclusivamente por backend (copiar/captura no crea entrada válida nueva)
- Regla de uso único con manejo de intentos concurrentes (primer ganador consume estado)
- Eliminación de métrica de tiempo arbitraria "10 minutos" en SC-001

### Datos del Evento (definidos)
- Festival: Festival Wachín
- Fecha: 07/11/2026
- Hora: 16:00
- Lugar: Villa Amelia
- Precio anticipada: ARS 7.000
- Capacidad máxima: 150 personas
- Máximo de entradas por compra: 5

### Reglas de Pago
- Única cuenta receptora de Mercado Pago para este evento
- No implementar Split Payments
- Confirmación del pago únicamente via webhook/notificación de Mercado Pago
- No emitir entrada por retorno del navegador desde Mercado Pago
- Si la creación de la preferencia de Mercado Pago falla después de reservar capacidad, el pago queda `pending` con `expires_at` y la reserva se libera automáticamente al expirar

### Política de Expiración de Reservas
- Cada Payment `pending` tiene un campo `expires_at` (= `created_at` + 15 minutos)
- Si el webhook llega para un pago `pending` cuyo `expires_at` ya venció: el pago se transiciona a `rejected` y se libera la reserva (`reserved_quantity -= payment.quantity`) en la misma transacción atómica
- Si el pago expira sin webhook: la reserva queda sujeta a la limpieza por expiración que se evalúa en cada procesamiento posterior
- `reserved_quantity` sigue siendo la fuente de verdad; no se usa ticket count
- No se agregan jobs en background, Redis ni colas. La expiración se evalúa de forma lazy cuando se procesa un webhook o se intenta reutilizar un pago expirado
- La clave `Idempotency-Key` permite reintentos seguros: si el pago ya expiró, se retorna el pago existente con status `rejected`

### Idempotency-Key (POST /payments/start)
- El frontend genera un UUID v4 y lo envía en el header `Idempotency-Key`
- Misma `Idempotency-Key` + mismo payload → devolver el resultado existente (reutilizar la operación)
- Misma `Idempotency-Key` + payload diferente → devolver 409 Conflict con código `IDEMPOTENCY_CONFLICT`
- Una misma operación no puede crear dos Payments (constraint UNIQUE en BD)
- Seguro ante reintentos del cliente: reenviar la misma key retorna el mismo pago

### Scanner
- Interfaz web en `/admin/scanner` para personal del evento
- Diseñada para utilizarse desde un teléfono
- No crear aplicación móvil nativa

---
*Specification generada utilizando la skill `speckit-specify` con autoridad de la Constitution `.specify/memory/constitution.md`
*Clarifications integradas sesión 2026-09-04: 5 preguntas respondidas (todas opción A)
*Datos del evento definidos: Festival Wachín, 07/11/2026, 16:00, Villa Amelia, ARS 7.000, 150 personas, 5 entradas máximo