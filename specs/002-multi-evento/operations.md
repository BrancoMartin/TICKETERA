# Operación, despliegue y recuperación — Plataforma de Ticketing Multi-Evento

**Estado**: requisitos operativos propuestos (actualización multi-evento, 2026-10-30; revisión T009 2026-11-08). **No ejecutados. No verificados en ningún entorno.**
**Alcance**: evaluación del servidor existente, configuración segura, perfiles de entorno, despliegue, backups, esquema inicial, rollback, operación durante la venta, incidentes y logging. No autoriza operaciones reales. Las puertas de bloqueo están en `decisions.md` §5.

## 1. Principios operativos

1. Ninguna credencial real debe vivir en el repositorio; `.env.example` y `docker-compose.yml` solo deben contener placeholders o interpolación sin valores por defecto utilizables. **Estado actual incumplido**: el árbol contiene credenciales con formato real en `.env.example` y valores embebidos en `backend/src/config.py:18-23`. La exposición y su rotación están registradas como B-02 (abierto) y deben cerrarse antes de G-OPS.
2. Los perfiles `staging` y `production` no arrancan si falta una credencial obligatoria (FR-124).
3. El esquema inicial se prueba en una base aislada antes de producción.
4. Hay backup verificado y restauración probada antes de abrir la venta.
5. Los logs no contienen secretos, tokens completos, emails completos ni datos de tarjeta.
6. Las operaciones administrativas requieren la credencial única del propietario (D-11: contraseña con hash y sesión protegida) y auditoría.

## 2. Infraestructura y configuración segura

### 2.1 Evaluación del servidor existente

Antes de contratar infraestructura, evaluar si el servidor actual soporta la plataforma nueva (CPU, memoria, disco, PostgreSQL, TLS, backups). Si no alcanza, el propietario decide el proveedor como **decisión de infraestructura pendiente** (sin ID asignado; D-19 cubre solo retención, RPO/RTO y backups). La base de datos nueva debe ser independiente de la del proyecto original.

### 2.2 Perfiles y variables (fuente única)

| Perfil (`APP_ENV`) | Uso | Firma de webhook | Mercado Pago | Base |
|---|---|---|---|---|
| `local` | Desarrollo individual. | Puede omitirse solo si `MERCADO_PAGO_WEBHOOK_SECRET` está vacío. | Sandbox. | PostgreSQL local (SQLite solo para unitarios). |
| `test` | Pruebas automatizadas. | Obligatoria (secreto de prueba). | Sandbox o mock. | PostgreSQL descartable. |
| `staging` | Ensayo previo a producción. | Obligatoria. | Sandbox. | PostgreSQL aislado. |
| `production` | Venta real. | Obligatoria. | Productivo (nunca sandbox, FR-125). | PostgreSQL productivo. |

| Variable | Obligatoria en `staging`/`production` | Regla |
|---|---|---|
| `APP_ENV` | Sí | Uno de los cuatro perfiles. |
| `DATABASE_URL` | Sí | PostgreSQL. |
| `BACKEND_PUBLIC_URL` | Sí | URL pública del backend (enlaces de QR y notificación). |
| `FRONTEND_PUBLIC_URL` | Sí | URL pública del frontend (enlaces de tickets y retorno). |
| `CORS_ORIGINS` | Sí | Orígenes explícitos. |
| `MERCADO_PAGO_ACCESS_TOKEN` | Sí | Secreto; nunca en logs. |
| `MERCADO_PAGO_PUBLIC_KEY` | Sí | Se configura por entorno. |
| `MERCADO_PAGO_WEBHOOK_SECRET` | Sí | Valida la firma. |
| `MP_ALLOWED_PAYMENT_TYPES` | Sí | Según D-18 y D-25. Recomendado: `credit_card,debit_card,prepaid_card`. El resto de los tipos se excluye en la preferencia, salvo el dinero en cuenta de Mercado Pago, que el proveedor siempre acepta. |
| `RESERVATION_TTL_MINUTES` | No (default: 15) | Duración de la reserva (B-08); la preferencia vence con ella. |
| `SCANNER_SECRET` | Solo para validar en puerta (D-20 modificada) | Secreto largo y aleatorio, distinto de la credencial de administración. El scanner lo envía como `Authorization: Bearer <secreto>`. Sin él, toda validación responde `401`. |
| `RATE_LIMIT_PURCHASE_IP`, `RATE_LIMIT_PURCHASE_EMAIL`, `RATE_LIMIT_PUBLIC_IP`, `RATE_LIMIT_ADMIN`, `RATE_LIMIT_SCANNER` | No (defaults: 60, 5, 300, 60, 120 por minuto) | Límites por proceso (D-27, `contracts.md` §1.6). Con varias puertas escaneando a la vez, subir `RATE_LIMIT_SCANNER`: el límite es uno solo para todos los dispositivos. |
| `RATE_LIMIT_REFUND_REQUEST_IP`, `RATE_LIMIT_REFUND_REQUEST_EMAIL`, `RATE_LIMIT_REFUND_CONFIRM_IP` | No (defaults: 5 por minuto, 3 por **hora**, 30 por minuto) | Pedido de devolución del comprador por IP y por email, y vista/confirmación del enlace por IP (A6, `contracts.md` §1.6). También por proceso. |
| `REFUND_LINK_TTL_HOURS` | No (default 24) | Vigencia del enlace de devolución que recibe el comprador (A1). |
| `ALERT_EMAIL` | No | Casilla del propietario para avisos de compras que requieren atención (D-28). Sin ella, los avisos quedan en el panel y en los logs. |
| `ADMIN_USER` | Sí | Identificador de la credencial administrativa; distinto del scanner. |
| `ADMIN_CREDENTIAL_HASH` | Sí | Hash Argon2id (o bcrypt ≥ 12) de la contraseña. Nunca se almacena la contraseña en claro, ni en la base, ni en Git (D-11). |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Sí | Remitente verificado (D-15). |
| `EMAIL_LEASE_SECONDS` | — | **No implementada como variable**: el lease del outbox es de 120 segundos (FR-120). |
| `RECONCILIATION_WINDOW_HOURS` | No (default técnico: 24; rango 1..720) | Ventana del barrido (FR-119), usada por el proceso de fondo (§6). |

### 2.3 Validaciones de arranque

- En `staging`/`production`: no arranca si falta una variable obligatoria o si su valor está vacío o es un valor de ejemplo (`changeme`, `test`, placeholders).
- No se permite SQLite ni `create_all` en `staging`/`production`.
- No se registra el valor de ninguna variable secreta, ni truncado.

### 2.4 Credencial administrativa: custodia y rotación (D-11, T006)

La decisión D-11 (2026-11-06) fijó una **credencial única**. Procedimiento:

1. **Custodia**: `ADMIN_CREDENTIAL_HASH` se guarda solo en la configuración del servidor o en el gestor de secretos. Nunca en la base de datos, en Git, en capturas ni en mensajes. La contraseña en claro no se almacena en ningún lado.
2. **Generación**: contraseña aleatoria de al menos 16 caracteres; hash Argon2id (alternativa bcrypt con costo ≥ 12) generado fuera del servidor de producción y cargado como variable.
3. **Sesión**: cookie `HttpOnly`, `Secure`, `SameSite=Strict`, expiración absoluta ≤ 12 h e inactividad ≤ 30 min; el identificador se renueva al autenticar. Sin tabla de sesiones. El valor de la cookie va firmado con HMAC-SHA256 usando una clave derivada de `ADMIN_CREDENTIAL_HASH` (HKDF-SHA256, `info` fijo `admin-session`); por eso rotar la credencial invalida todas las sesiones vigentes y no se agrega una variable secreta nueva. Claims: `sub` (= `ADMIN_USER`), `iat`, `exp` (≤ 12 h) y `last` (última actividad). La inactividad se evalúa comparando `last` firmado contra el reloj del servidor; si supera 30 min se responde `401` y se elimina la cookie; en caso contrario la cookie se reemite con `last` actualizado.
4. **Rotación**: al menos cada 90 días, al cambiar de operador, y de inmediato ante cualquier sospecha o incidente. Rotar = generar un hash nuevo, actualizar la variable, reiniciar el backend e invalidar las sesiones vigentes.
5. **Registro**: quién rotó, cuándo y dónde, sin valores. Cada cambio de configuración y cada consulta sensible queda en `event_audit_log` con `actor_label` de la credencial. Los accesos de autenticación se registran en la misma tabla con `event_id` nulo, `action` `admin.login`/`admin.logout` y `reason` `authentication`, sin contraseña ni hash.
6. **Prohibido**: reutilizar la credencial del scanner, compartirla entre personas o incrustarla en el frontend. El cierre formal de B-06 requiere la confirmación del propietario de este procedimiento.

### 2.5 Rotación de credenciales y decisión sobre la historia (B-02)

Procedimiento pendiente de autorización del propietario. **No ejecutado.**

1. Inventario sin valores: `backend/src/config.py`, `.env.example`, `docker-compose.yml` (valores por defecto de interpolación) y la historia de Git que los contiene.
2. Asumir compromiso: rotar en los proveedores todas las credenciales de Mercado Pago, webhook, scanner y SMTP que aparecen en esos archivos.
3. Reemplazar valores por placeholders y eliminar defaults utilizables (T018).
4. Decisión del propietario: purgar o no la historia. Si se purga, coordinar con todos los clones; si no, registrar que todas las credenciales presentes en la historia fueron rotadas.
5. Registrar quién rotó, cuándo y en qué proveedor, sin valores.
6. Tras rotar: reiniciar y verificar una operación de lectura y una de escritura con el proveedor del perfil correspondiente.

### Puntero de feature local

`.specify/feature.json` contiene `specs/002-multi-evento`, pero `.specify/.gitignore:6` lo excluye del control de versiones. No se versiona: cada clon debe volver a fijar la feature activa. Si una herramienta Spec Kit resuelve otra feature, verificar ese archivo antes de ejecutar comandos. `specs/002-multi-evento` es la única feature vigente de esta copia.

## 3. Despliegue

### 3.1 Precondiciones

- Puerta G-OPS (`decisions.md` §5).
- Esquema inicial verificado en PostgreSQL aislado; backup reciente y restauración probada.
- Variables en el gestor de secretos del entorno.
- Healthcheck sin datos sensibles.

### 3.2 Secuencia en producción

1. Verificar `alembic heads`.
2. Ejecutar backup y verificar su integridad.
3. Ejecutar el esquema inicial con la aplicación detenida o en mantenimiento.
4. Desplegar la aplicación.
5. Verificar healthcheck, conexión a la base, autenticación con las credenciales **productivas** de Mercado Pago mediante una consulta de solo lectura que no genere cobros, y envío de un email de prueba a un buzón interno.
6. Mantener el evento sin venta abierta hasta el go/no-go (T095).

### 3.3 Post-despliegue

- Logs de errores sin PII.
- Conciliación de capacidad consistente (`contracts.md` §7.8).
- Webhook de prueba en `staging` responde `200` y no duplica.
- Reconciliación de un pago de prueba en `staging`.

## 4. Backups y restauración

| Elemento | Requisito |
|---|---|
| Frecuencia | Como mínimo antes de cambios de esquema y durante la venta; valor exacto según D-19. |
| Retención | Según D-19; no inventar valores. |
| Cifrado | En reposo y en tránsito. |
| Acceso | Restringido; credenciales separadas. |
| Verificación | Restauración de prueba en entorno aislado. |
| RPO/RTO | Según D-19. |

Restauración: base aislada; conteos de eventos, pagos, tickets, `payment_events`, `email_outbox`; invariantes de capacidad; documentar resultado y duración; nunca restaurar sobre producción sin autorización y backup previo.

## 5. Esquema inicial y rollback

- `upgrade` y `downgrade` probados en base aislada; orden de `data-model.md` §6.
- FKs con `RESTRICT`; sin backfill ni importación del proyecto original.
- Rollback de aplicación si el esquema es compatible; rollback de esquema solo si se probó; si no, restaurar backup y documentar.
- Tras un rollback: verificar invariantes e informar el incidente.

## 6. Operación durante la venta

- **Monitoreo**: errores de compra, notificaciones en `error`, pagos `pending`/`in_process` antiguos, revisiones abiertas (`late_approved`, inconsistencias, post-aprobación), emails `failed_permanent` y `sending` con lease vencido, capacidad restante y `consistent = false`.
- **Proceso de fondo** (`python -m src.jobs.worker`, servicio `worker` de `docker-compose.prod.yml`): cada 20 segundos consulta una última vez a Mercado Pago por cada reserva que vence en el próximo minuto, libera las reservas vencidas, pide a Mercado Pago las devoluciones en cola (solo con credenciales de Mercado Pago) y envía los emails pendientes; cada 10 minutos corre el barrido de reconciliación (T049), el control de capacidad y la red de seguridad que encola las devoluciones que todavía debe un evento cancelado. `python -m src.jobs.worker --once` ejecuta una sola vuelta. Cada paso registra su resultado en los logs; un paso que falla no detiene a los demás. **Límite conocido**: las vueltas son secuenciales; un barrido largo (muchos pagos en la ventana) demora la última consulta de esa vuelta.
- **Revisiones**: resolverlas con `contracts.md` §3.5. Un pago tardío nunca emite entradas (B-08). Una devolución confirmada por Mercado Pago cancela las entradas no utilizadas y libera su capacidad una sola vez (D-06); una devolución parcial abre revisión y el administrador elige qué entrada cancelar (P-01). Cada revisión abierta envía un aviso a `ALERT_EMAIL` (D-28).
- **Devoluciones automáticas (D-29, D-30)**: cancelar un evento encola la devolución de cada compra cobrada; el panel del evento muestra `refund_summary`. Una devolución `failed` abre la revisión `REFUND_FAILED` y avisa a `ALERT_EMAIL`: hay que devolver a mano desde Mercado Pago (causas habituales: pago de más de 180 días o saldo insuficiente en la cuenta). Antes de cancelar un evento con muchas ventas, verificar que la cuenta de Mercado Pago tenga saldo para todas las devoluciones. Las compras en reclamo se gestionan a mano (`DISPUTE_NOT_REFUNDED`).
- **Validación en puerta (D-20 modificada)**: configurar `SCANNER_SECRET` y habilitar `validation_enabled` del evento antes de abrir puertas, con independencia del estado de venta. El backend está listo; la pantalla de escaneo llega con la etapa de frontend.
- Si se detecta sobreventa o capacidad inconsistente: detener la venta y escalar; no corregir contadores a mano sin auditoría (usar `contracts.md` §3.7).
- Si el proveedor falla: no emitir sin verificación; reconciliar cuando vuelva.
- Si el email falla: la compra no se revierte; reintento o reenvío.

## 7. Incidentes

| Severidad | Ejemplo | Acción |
|---|---|---|
| Crítica | Cobro sin entrada, pago tardío sin revisión, emisión duplicada, credencial expuesta, sobreventa. | Detener venta, contener, rotar si aplica, comunicar, auditar. |
| Alta | Webhooks fallidos, pagos varados, email masivo fallido. | Barrido, reconciliación, monitoreo. |
| Media | Error de UI, email individual. | Corregir y reintentar. |
| Baja | Texto o imagen. | Backlog. |

Contención: detener la venta antes que cobrar con estado incierto; preservar `payment_events`, `webhook_events`, `event_audit_log` y logs; no prometer reembolsos sin política aprobada.

## 8. Logging y privacidad

- Sin secretos, `qr_token`, `access_token` (enmascarar rutas en logs de acceso), emails completos ni datos de tarjeta.
- Identificadores opacos (`payment_id`, `event_id`, `request_id`). Los logs se escriben en JSON, una línea por evento; cada respuesta lleva `X-Request-ID` con el mismo `request_id` de sus líneas de log.
- Las rutas con tokens se registran con su plantilla (por ejemplo `/v1/tickets/{access_token}`), nunca con el valor. Los errores de base de datos no incluyen los parámetros de la consulta.
- Los ingresos fallidos al panel y las notificaciones con firma inválida se registran como eventos de seguridad, con la IP truncada y sin datos personales.
- Errores del proveedor con código, sin payload sensible.
- Retención de logs según D-19.

## 9. Checklist de salida operativa

Ningún ítem está verificado. Se marca solo con evidencia.

- [ ] Perfiles y variables obligatorias validados en `staging` y `production`.
- [ ] B-02 cerrado según su criterio único.
- [ ] PostgreSQL verificado; SQLite solo en unitarios; base nueva separada del original.
- [ ] Esquema inicial con una cabeza; upgrade/downgrade probados.
- [ ] Backup y restauración probados.
- [ ] Rollback documentado y probado.
- [ ] Webhook idempotente con duplicados, concurrencia y reproceso tras fallo.
- [ ] Pago tardío detectado y revisión visible.
- [ ] Reconciliación manual y barrido probados.
- [ ] Reenvío de email y recuperación de lease probados.
- [ ] Rate limiting activo.
- [ ] Logs sin secretos ni PII.
- [ ] Monitoreo, alertas y frecuencia de comandos programados definidos.
- [ ] Runbook de incidentes revisado por el responsable.

## 10. Pendientes que no puede resolver un agente

- D-19: retención, RPO/RTO y frecuencia de backups.
- Proveedor de backups y gestor de secretos.
- D-14, D-15: cuenta de Mercado Pago y remitente.
- D-18: medios de pago y duración de la reserva.
- D-11: **resuelta** (credencial única). Falta la confirmación del propietario del procedimiento de custodia y rotación (§2.4) para cerrar B-06.
- D-06 y B-08: reembolsos, contracargos y pago tardío.
- B-02: autorización para rotar y decisión sobre la historia de Git.
