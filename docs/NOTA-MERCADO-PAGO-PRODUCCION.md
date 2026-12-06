# Nota: pasar Mercado Pago de prueba a producción

Formato: ASD-STE100 en español. Una instrucción por oración.

## 1. Qué cambia

El sistema usa Mercado Pago de prueba si las credenciales empiezan con `TEST-`.
El sistema usa Mercado Pago real si las credenciales empiezan con `APP_USR-`.
Con `APP_ENV=production`, el backend rechaza las credenciales `TEST-` y no arranca.
No cambies código. Cambia solo las variables de entorno.

## 2. Variables que debes cambiar

| Variable | Valor de producción |
|---|---|
| `APP_ENV` | `production` |
| `MERCADO_PAGO_ACCESS_TOKEN` | Access Token de producción (`APP_USR-...`) |
| `MERCADO_PAGO_PUBLIC_KEY` | Public Key de producción (`APP_USR-...`) |
| `MERCADO_PAGO_WEBHOOK_SECRET` | Clave secreta del webhook de producción |
| `MP_ALLOWED_PAYMENT_TYPES` | Tipos de pago permitidos, por ejemplo `credit_card,debit_card,account_money` |
| `BACKEND_PUBLIC_URL` | `https://tu-dominio.com` |
| `FRONTEND_PUBLIC_URL` | `https://tu-dominio.com` |

## 3. Procedimiento

### 3.1 Obtener las credenciales

1. Abre `https://www.mercadopago.com.ar/developers/panel`.
2. Selecciona tu aplicación.
3. Si la cuenta no está activada, completa la activación de credenciales de producción.
4. Abre **Credenciales de producción**.
5. Copia el **Access Token** y la **Public Key**.

### 3.2 Configurar el webhook

1. En la aplicación, abre **Webhooks**.
2. Selecciona el modo **Producción**.
3. Escribe esta URL:

```
https://tu-dominio.com/v1/webhooks/mercado-pago
```

4. Activa el evento **Pagos**.
5. Guarda.
6. Copia la **clave secreta** que muestra Mercado Pago.

### 3.3 Actualizar el archivo `.env`

1. Abre el archivo `.env` en el servidor.
2. Reemplaza los valores de la sección 2.
3. Guarda el archivo.
4. No subas `.env` a Git.

### 3.4 Reiniciar

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

Si no usas Docker, reinicia el proceso del backend.

## 4. Cómo verificar

1. Abre `https://tu-dominio.com/health`. Espera estado 200.
2. Si el backend no arranca, lee el log. El log indica el nombre de la variable con error. El log no muestra su valor.
3. Compra una entrada de bajo precio con una tarjeta real.
4. Confirma estos resultados:
   1. El pago aparece como aprobado en Mercado Pago.
   2. El pago aparece como aprobado en el panel de administración.
   3. El comprador recibe el correo con el código QR.
5. Si es necesario, reembolsa la prueba desde el panel de Mercado Pago.

## 5. Advertencias

- No uses una cuenta de prueba y una credencial de producción al mismo tiempo.
- No uses credenciales `TEST-` en producción. El backend las rechaza.
- No compartas el Access Token ni la clave del webhook. Si se filtran, regenera las credenciales en el panel.
- El webhook debe usar HTTPS y un dominio público. `localhost` no funciona.
- Si el webhook falla, el pago no se confirma. Revisa la clave secreta.
- Configura también el correo (`SMTP_*`) con datos reales. Sin correo, el comprador no recibe su entrada.

## 6. Volver a modo de prueba

1. Cambia `APP_ENV` a `staging` o `local`.
2. Pon las credenciales `TEST-...`.
3. Reinicia el backend.
