# Constitución — Plataforma de Ticketing Multi-Evento

<!-- Copia multi-evento. El proyecto original de Festival Wachín conserva su propia
constitución v1.0.0 y no se modifica desde aquí. -->

## Core Principles

### I. Alcance multi-evento controlado

El sistema gestiona uno o más eventos culturales con aislamiento de datos por evento y preservación del historial. La operación inicial es un único evento activo; la arquitectura debe permitir crear otros eventos en el futuro sin convertirse en un marketplace genérico.

Toda compra, pago, entrada, validación de acceso y registro de auditoría pertenece a un evento identificable. Ninguna operación puede mezclar entradas, pagos o capacidad de eventos distintos.

### II. Spec-First

Las funcionalidades importantes deben estar definidas mediante las especificaciones de Spec Kit antes de su implementación. Las decisiones importantes deben quedar documentadas.

### III. Mobile-First

La experiencia del comprador debe estar optimizada principalmente para teléfonos. El scanner debe funcionar correctamente desde un teléfono utilizando la cámara.

### IV. Backend como fuente de verdad

El frontend nunca determina por sí mismo el estado real de pagos, tickets o validaciones. Las operaciones críticas deben ser determinadas por el backend.

### V. Pago confirmado antes de emitir

Una entrada válida solamente puede emitirse después de que el backend confirme realmente el pago con Mercado Pago Checkout Pro. Una redirección del navegador desde Mercado Pago nunca debe considerarse suficiente para confirmar un pago; la confirmación requiere webhooks verificados y consulta al proveedor.

## Additional Constraints

### VI. Tickets de uso único

Cada ticket posee un identificador/QR único y solamente puede utilizarse una vez. La validación debe realizarse contra el backend y debe manejar correctamente solicitudes concurrentes o duplicadas.

### VII. Seguridad por defecto

Los secretos nunca deben almacenarse en el repositorio. La producción debe utilizar HTTPS. Los datos personales, endpoints administrativos, pagos y tickets deben protegerse adecuadamente. El panel administrativo se protege con usuario y contraseña; el mecanismo técnico concreto se decide en la planificación.

### VIII. Idempotencia

Los flujos que puedan recibir eventos o solicitudes duplicadas deben ser idempotentes, especialmente pagos, webhooks y emisión de tickets.

## Development Workflow

### IX. Desarrollo asistido por IA con OpenCode

OpenCode es el entorno principal de desarrollo y gestión. El propietario selecciona y alterna entre modelos gratuitos y de pago: los gratuitos se priorizan para tareas simples y los de pago se reservan para tareas difíciles o críticas cuando aportan valor.

El trabajo es principalmente secuencial: un modelo realiza una tarea, se verifican los resultados y luego se puede seleccionar otro modelo. Se pueden usar agentes, subagentes o ejecución paralela cuando resulten útiles y estén soportados, pero no son un requisito. No existe una distribución obligatoria de backend, frontend e infraestructura entre herramientas distintas.

El agente puede trabajar en tareas delimitadas, pero debe pedir aprobación antes de cambios destructivos, decisiones importantes o despliegues. Los modelos pueden recomendar decisiones, pero nunca aprobarlas en nombre del propietario.

### X. Pruebas de flujos críticos

El flujo completo de compra, pago confirmado, emisión de ticket, generación de QR y validación debe estar cubierto por pruebas suficientes antes de producción. Las pruebas de integración usan PostgreSQL. Los cambios críticos requieren pruebas automatizadas pertinentes y revisión adicional de otro modelo cuando sea posible y útil.

### XI. No asumir funcionalidades

Los agentes no deben agregar funcionalidades simplemente porque sean comunes en otras plataformas. Si una funcionalidad no es necesaria para la ticketera, queda fuera del alcance hasta que sea aprobada explícitamente.

### XII. Simplicidad operativa

La infraestructura debe mantenerse tan simple como sea razonablemente posible. Se admite multi-evento cuando el aislamiento por evento, la trazabilidad y la reversibilidad estén demostrados; la complejidad se justifica por una necesidad operativa concreta, no por anticipación.

### Fuera de alcance explícito

El MVP NO incluye:

- múltiples organizadores
- cuentas para compradores
- aplicación móvil nativa
- aplicación Windows
- marketplace
- asientos numerados
- selección de butacas
- afiliados
- membresías
- suscripciones
- múltiples monedas
- funcionalidades genéricas de una plataforma de ticketing
- sectores o tipos de entrada
- cupones dinámicos, códigos de descuento, promociones 2x1 y entradas bonificadas
- tandas de precios
- pagos parciales
- transferencia y reventa de entradas
- campañas de marketing y recordatorios opcionales por correo

### Decisiones que NO deben fijarse todavía

No conviertas en principios constitucionales decisiones técnicas que todavía no fueron evaluadas:

- Redis
- Kubernetes
- Nginx vs Caddy
- JWT vs sesiones
- HMAC vs otro mecanismo de QR
- proveedor específico de email
- estrategia offline del scanner
- proveedor concreto de VPS
- estrategia específica de CI/CD

Estas decisiones deberán resolverse posteriormente mediante Specify / Clarify / Plan.

## Governance

La Constitución es la autoridad principal sobre las decisiones y prácticas del proyecto.

El agente debe respetarla:

- OpenCode

El agente no puede ignorar una regla constitucional para implementar una funcionalidad.

Los cambios a la Constitución requieren aprobación explícita del propietario del proyecto y deben quedar registrados mediante una modificación versionada de la Constitución.

## Versionado

**Version**: 1.1.0 | **Ratified**: 2026-09-04 | **Last Amended**: 2026-10-29

| Versión | Fecha | Cambio |
|---|---|---|
| 1.0.0 | 2026-09-04 | Versión original del proyecto Festival Wachín (evento único). |
| 1.1.0 | 2026-10-29 | Enmienda B-01 aplicada a la copia multi-evento: alcance multi-evento controlado (I), excepción de "múltiples eventos" eliminada, simplicidad operativa adaptada (XII), modelo de desarrollo con OpenCode incorporado (IX), pruebas críticas con PostgreSQL explicitadas (X), exclusiones del MVP ampliadas. Autorizada por el propietario el 2026-10-29 como actualización documental; no aprueba decisiones comerciales ni técnicas pendientes (B-02 a B-08, D-01 a D-19). |
