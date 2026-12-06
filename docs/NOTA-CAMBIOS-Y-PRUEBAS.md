# Nota de cambios y pruebas

Formato: ASD-STE100 en español. Una instrucción por oración.

## 1. Alcance

Esta nota describe los cambios de actualización y de endurecimiento.
No se leyeron las especificaciones (`specs/`).
**No se hizo el despliegue.** No hay destino de despliegue definido. Docker no está instalado en esta computadora.
Esta nota explica cómo desplegar (sección 5).

## 2. Cambios hechos

| Área | Cambio | Archivo |
|---|---|---|
| Dependencias | Next.js actualizado de 14.2.18 a 14.2.35 (parches de seguridad). | `frontend/package.json` |
| Seguridad API | Se limita el intento de inicio de sesión del administrador. Después de 5 fallos en 15 minutos, la API responde 429. | `backend/src/api/admin_session.py` |
| Seguridad API | CORS permite solo los métodos y las cabeceras necesarios. | `backend/src/main.py` |
| Seguridad API | Se agregan las cabeceras `X-Frame-Options` y `Referrer-Policy`. | `backend/src/main.py` |
| Seguridad web | Next.js envía cabeceras de seguridad. Next.js oculta la cabecera `X-Powered-By`. | `frontend/next.config.mjs` |
| Seguridad proxy | Caddy agrega HSTS, `X-Frame-Options`, `Referrer-Policy` y `Permissions-Policy`. Caddy limita el cuerpo de la petición a 1 MB. | `Caddyfile` |
| Contenedores | El backend se ejecuta con un usuario sin privilegios. | `backend/Dockerfile` |
| Contenedores | Nuevo `frontend/Dockerfile.prod`: compila una vez y ejecuta sin dependencias de desarrollo, con usuario `node`. | `frontend/Dockerfile.prod` |
| Producción | `docker-compose.prod.yml` ya no ejecuta `npm run build` al arrancar. Usa `Dockerfile.prod`. Agrega `no-new-privileges`. | `docker-compose.prod.yml` |
| Pruebas | Nueva prueba del límite de inicio de sesión. Nuevo reinicio automático del límite entre pruebas. | `backend/tests/` |

El `Dockerfile` de desarrollo no cambió, salvo el usuario sin privilegios del backend.

## 3. Resultado de las verificaciones

- Pruebas del backend: 491 aprobadas, 0 fallidas.
- Compilación del frontend (`npm run build`): correcta.

## 4. Riesgos que quedan

- `npm audit` todavía reporta una alerta de Next.js 14. La corrección existe solo en Next.js 15 o 16.
  Esa actualización cambia la API. No se hizo sin tu permiso.
- El límite de inicio de sesión vive en la memoria de cada proceso.
  Producción usa 2 procesos. El límite real es hasta 10 intentos.
- El límite de inicio de sesión no cubre los otros endpoints.
- No hay CI (`.github/workflows` no existe).
- `.env.example` tiene cambios sin confirmar. No se leyó ese archivo.

## 5. Cómo probar en local

1. Inicia PostgreSQL.
2. Abre una terminal en la raíz del repositorio.
3. Ejecuta las pruebas del backend:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg2://postgres:postgres@127.0.0.1:5432/ticketera_test"
cd backend
..\.venv\Scripts\python.exe -m pytest -q
```

4. Resultado esperado: `491 passed`.
5. Compila el frontend:

```powershell
cd frontend
npm run build
```

6. Resultado esperado: la compilación termina sin error.
7. Prueba el límite de inicio de sesión:
   1. Abre `http://localhost:3000/admin`.
   2. Escribe una clave incorrecta 5 veces.
   3. Escribe la clave correcta.
   4. Resultado esperado: error 429 durante 15 minutos.
   5. Reinicia el backend para borrar el límite.
8. Prueba las cabeceras:

```powershell
curl.exe -I http://localhost:8000/health
```

9. Resultado esperado: la respuesta incluye `X-Frame-Options: DENY`.

## 6. Cómo desplegar (no ejecutado)

Requisitos: un servidor con Docker y un dominio con DNS apuntando al servidor.

1. Copia el repositorio al servidor.
2. Crea el archivo `.env` con todas las variables de `docker-compose.prod.yml`.
3. Define `APP_ENV=production` y `DOMAIN=tu-dominio.com`.
4. Ejecuta:

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

5. Verifica `https://tu-dominio.com/health`.
6. Resultado esperado: estado 200.

El backend se niega a arrancar si falta una variable o si un valor es de ejemplo.
