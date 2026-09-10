# Quickstart: Compra y emisión de entrada - Festival Wachín

Guía para validar el flujo end-to-end de compra de entradas.

## Prerrequisitos

- Python 3.11+
- Node.js 18+
- PostgreSQL 14+ running
- Cuenta Mercado Pago (sandbox)
- ngrok o similar (para webhook en desarrollo)

## 1. Backend Setup

```bash
cd backend

# Entorno virtual
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# Dependencias
pip install -r requirements.txt

# Variables de entorno
cp .env.example .env
```

**.env** debe contener:
```env
# Base de datos
DATABASE_URL=postgresql://user:pass@localhost:5432/festival_waching

# Mercado Pago
MERCADO_PAGO_ACCESS_TOKEN=TEST-xxx-xxx-xxx
MERCADO_PAGO_PUBLIC_KEY=TEST-xxx-xxx-xxx
MERCADO_PAGO_WEBHOOK_SECRET=your_webhook_secret

# Scanner
SCANNER_SECRET=your_scanner_secret_here

# Email (opcional para testing)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
```

```bash
# Migraciones
alembic upgrade head

# Servidor
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 2. Frontend Setup

```bash
cd frontend

# Dependencias
npm install

# Variables de entorno
cp .env.example .env
```

**.env** debe contener:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000/v1
NEXT_PUBLIC_MERCADO_PAGO_PUBLIC_KEY=TEST-xxx-xxx-xxx
```

```bash
# Servidor
npm run dev
```

## 3. Exponer Webhook (desarrollo)

Mercado Pago necesita alcanzar tu backend. Usa ngrok:

```bash
ngrok http 8000
```

Copiar la URL (ej: `https://abc123.ngrok.io`) y configurarla como webhook URL en tu cuenta Mercado Pago sandbox.

## 4. Flujo de Compra End-to-End

### Paso A: Acceder a la web
1. Abrir `http://localhost:3000`
2. Ver información del Festival Wachín:
   - Fecha: 07/11/2026
   - Hora: 16:00
   - Lugar: Villa Amelia
   - Precio: ARS 7.000
   - Capacidad: 150 personas

### Paso B: Iniciar compra
1. Hacer clic en "Comprar entrada"
2. Completar formulario:
   - Nombre: `Juan`
   - Apellido: `Pérez`
   - Email: `juan.perez@example.com`
   - Cantidad: `2`
3. Hacer clic en "Continuar a Mercado Pago"

### Paso C: Pago en Mercado Pago
1. Ser redirigido a Mercado Pago (sandbox)
2. Pagar con tarjeta de prueba de Mercado Pago:
   - Usar las credenciales y tarjetas de prueba vigentes documentadas en [Mercado Pago Testing](https://www.mercadopago.com.ar/developers/en/docs/checkout-pro/additional-content/your-integrations/test/cards)
   - Incluir datos de prueba: número de tarjeta, vencimiento, CVV y DNI
3. Confirmar pago

### Paso D: Webhook + Confirmación
1. Mercado Pago envía webhook a `POST /webhooks/mercado-pago`
2. Backend valida firma HMAC
3. Backend consulta API Mercado Pago para status real
4. Backend ejecuta transacción: actualiza Payment a `approved`, genera 2 tickets (status `active`), ajusta `reserved_quantity`
5. Backend envía email de confirmación

### Paso E: Acceder al ticket
1. Revisar email recibido
2. Hacer clic en enlace: `http://localhost:3000/ticket/{access_token}`
3. Ver entrada digital completa:
   - Festival Wachín
   - 07/11/2026 - 16:00
   - Villa Amelia
   - Nombre y apellido
   - Precio: ARS 7.000
   - QR code

### Paso F: Escanear en puerta
1. Abrir `http://localhost:3000/admin/scanner`
2. Ingresar token de scanner (`SCANNER_SECRET`)
3. Permitir acceso a cámara
4. Escanear QR del ticket
5. Ver resultado:
   - Verde: "Entrada validada - acceso permitido"
   - Rojo: "Entrada ya fue utilizada"

## 5. Probar Casos Específicos

### Compra exitosa
1. Seguir pasos A-E
2. Verificar email enviado
3. Verificar Payment status `approved` en BD
4. Verificar 2 tickets con status `active` en BD
5. Verificar QR generados

### Pago fallido
1. En Mercado Pago sandbox, cancelar el pago
2. Verificar webhook llega con status `rejected`
3. Verificar Payment status `rejected` en BD
4. Verificar reserved_quantity se decrementa (reserva liberada)
5. Verificar NO se generan tickets

### Pago expirado
1. Iniciar compra ( Payment status `pending`, reserved_quantity incrementado)
2. No completar el pago en Mercado Pago (esperar 15+ minutos o modificar expires_at en BD para testing)
3. Cuando el webhook llegue o se intente procesar, verificar que Payment pasa a `rejected`
4. Verificar reserved_quantity se decrementa (reserva liberada)

### Ticket ya utilizado
1. Acceder al ticket (status `active`)
2. Escanear QR con el scanner
3. Primera vez: acceso permitido
4. Segunda vez: "Entrada ya fue utilizada"
5. Verificar status `used` en BD

### Capacidad máxima
1. Vender 150 entradas (30 compras de 5)
2. Intentar comprar más
3. Verificar error 409 "Capacidad insuficiente"

### Límite por compra
1. Intentar comprar 6 entradas
2. Verificar error 400 "quantity must be between 1 and 5"

### Concurrencia
1. Abrir 2 pestañas con el formulario de compra
2. Enviar ambas compras simultáneamente (quantity=5 cada una)
3. Verificar que solo una pasa si solo quedan 5 entradas
4. La otra recibe error 409

## 6. Health Check

```bash
curl http://localhost:8000/health
```

Respuesta esperada:
```json
{
  "status": "healthy",
  "services": {
    "database": "connected"
  }
}
```

## 7. Comandos Útiles

```bash
# Verificar reserved_quantity directamente
psql -d festival_waching -c "SELECT capacity, reserved_quantity, capacity - reserved_quantity AS available FROM events;"

# Verificar tickets vendidos
psql -d festival_waching -c "SELECT COUNT(*) FROM tickets WHERE status IN ('active', 'used');"

# Verificar payments por status
psql -d festival_waching -c "SELECT status, COUNT(*) FROM payments GROUP BY status;"

# Verificar un ticket específico
psql -d festival_waching -c "SELECT id, status, access_token, qr_token FROM tickets LIMIT 5;"

# Verificar evento
psql -d festival_waching -c "SELECT * FROM events;"
```

## 8. Troubleshooting

### Webhook no llega
- Verificar que ngrok está corriendo
- Verificar URL del webhook en Mercado Pago sandbox
- Verificar `MERCADO_PAGO_WEBHOOK_SECRET` en .env

### QR no escanea
- Verificar que la cámara tiene permisos
- Verificar que el QR es visible y bien iluminado
- Probar con otro dispositivo

### Email no llega
- Verificar configuración SMTP en .env
- Revisar carpeta de spam
- Verificar logs del backend

### Error 409 Capacidad insuficiente
- Verificar reserved_quantity: `SELECT capacity, reserved_quantity, capacity - reserved_quantity AS available FROM events;`
- Verificar que no hay pagos pending expirados: `SELECT id, status, expires_at FROM payments WHERE status = 'pending';`
