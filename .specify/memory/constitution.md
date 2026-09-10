# Festival Wachín Ticketing System Constitution
<!-- Proyecto: Aplicación web mobile-first para venta de entradas online para el Festival Wachín -->

## Core Principles

### I. Simplicidad y alcance controlado
El sistema existe exclusivamente para vender y validar entradas del Festival Wachín. No se deben implementar funcionalidades fuera del MVP ni convertir el proyecto en una plataforma genérica de ticketing.

### II. Spec-First
Las funcionalidades importantes deben estar definidas mediante las especificaciones de Spec Kit antes de su implementación. Las decisiones importantes deben quedar documentadas.

### III. Mobile-First
La experiencia del comprador debe estar optimizada principalmente para teléfonos. El scanner debe funcionar correctamente desde un teléfono utilizando la cámara.

### IV. Backend como fuente de verdad
El frontend nunca determina por sí mismo el estado real de pagos, tickets o validaciones. Las operaciones críticas deben ser determinadas por el backend.

### V. Pago confirmado antes de emitir
Un ticket válido solamente puede emitirse después de que el backend confirme realmente el pago. Una redirección del navegador desde Mercado Pago nunca debe considerarse suficiente para confirmar un pago.

## Additional Constraints

### VI. Tickets de uso único
Cada ticket posee un identificador/QR único y solamente puede utilizarse una vez. La validación debe realizarse contra el backend y debe manejar correctamente solicitudes concurrentes o duplicadas.

### VII. Seguridad por defecto
Los secretos nunca deben almacenarse en el repositorio. La producción debe utilizar HTTPS. Los datos personales, endpoints administrativos, pagos y tickets deben protegerse adecuadamente.

### VIII. Idempotencia
Los flujos que puedan recibir eventos o solicitudes duplicadas deben ser idempotentes, especialmente pagos, webhooks y emisión de tickets.

### IX. Contratos entre agentes
Backend, frontend e infraestructura deben trabajar mediante contratos explícitos. Los cambios que afecten API, base de datos, configuración o interfaces compartidas deben coordinarse.

## Development Workflow

### X. Testing de flujos críticos
El flujo completo de compra, pago confirmado, emisión de ticket, generación de QR y validación debe estar cubierto por pruebas suficientes antes de producción.

### XI. No asumir funcionalidades
Los agentes no deben agregar funcionalidades simplemente porque sean comunes en otras plataformas. Si una funcionalidad no es necesaria para Festival Wachín, queda fuera del alcance hasta que sea aprobada explícitamente.

### XII. Simplicidad operativa
La infraestructura debe mantenerse tan simple como sea razonablemente posible para un único evento. No introducir tecnologías o arquitectura compleja sin una justificación concreta.

### Fuera de alcance explícito
El MVP NO incluye:
* múltiples eventos
* múltiples organizadores
* cuentas para compradores
* aplicación móvil nativa
* aplicación Windows
* marketplace
* asientos numerados
* selección de butacas
* afiliados
* membresías
* suscripciones
* múltiples monedas
* funcionalidades genéricas de una plataforma de ticketing

### Decisiones que NO deben fijarse todavía
No conviertas en principios constitucionales decisiones técnicas que todavía no fueron evaluadas:
* Redis
* Kubernetes
* Nginx vs Caddy
* JWT vs sesiones
* HMAC vs otro mecanismo de QR
* proveedor específico de email
* estrategia offline del scanner
* proveedor concreto de VPS
* estrategia específica de CI/CD

Estas decisiones deberán resolverse posteriormente mediante Specify / Clarify / Plan.

## Governance

La Constitution es la autoridad principal sobre las decisiones y prácticas del proyecto.

Los tres agentes deben respetarla:
* Claude Code → Backend
* Cursor → Frontend
* OpenCode → Infraestructura y coordinación

Ningún agente puede ignorar una regla constitucional para implementar una funcionalidad.

Los cambios a la Constitution requieren aprobación explícita del propietario del proyecto y deben quedar registrados mediante una modificación versionada de la Constitution.

## Versionado

**Version**: 1.0.0 | **Ratified**: 2026-09-04 | **Last Amended**: 2026-09-04