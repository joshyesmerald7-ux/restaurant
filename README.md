# CELESTSTAR RESTAURANTE
Proyecto académico nuevo basado en los prototipos entregados. Interfaz oscura coral, panel administrativo y cliente web responsive, Android Kotlin con WebView que comparte la interfaz web (no Compose nativo). API Flask y PostgreSQL en producción, SQLite local. Los platos iniciales son ejemplos; las imágenes se pueden agregar mediante URL HTTPS.

## Carpetas
- backend: API, modelos, autenticación, pruebas, configuración Railway.
- frontend: panel y cliente web, configuración Vercel.
- android: proyecto Android Studio, JDK 17, SDK 35, AGP 8.7.3, Gradle 8.9.
- .github: validación automática; render.yaml: configuración Render.

## Ejecutar en Windows (PowerShell)
Abrir terminal en backend:
```
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
$env:ADMIN_EMAIL='admin@celeststar.pe'
$env:ADMIN_PASSWORD='CelestStar2026!'
.\.venv\Scripts\python app.py
```
En otra terminal, desde frontend: `py -m http.server 8080 --bind 0.0.0.0`.
Abrir http://localhost:8080. Entrar a Perfil para iniciar sesión. Administrador: admin@celeststar.pe / CelestStar2026! (solo demostración local). Cliente: crear cuenta en Perfil. Para probar pedidos, entrar como cliente, enviar pedido y después iniciar sesión como admin para cambiar su estado a Entregado. Ventas se calculan de pedidos entregados, no de pagos reales. Reservas de ejemplo: mesas 1 a 10, máximo 6 personas, fecha y hora local; se comprueba coincidencia exacta de horario, no duración ni concurrencia.

## GitHub
Crear repositorio vacío, abrir terminal en la raíz:
```
git init
git add .
git commit -m "CelestStar Restaurante"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/TU_REPOSITORIO.git
git push -u origin main
```
## Railway
Crear proyecto, agregar PostgreSQL. Para backend en Railway agregar servicio desde GitHub, Root Directory /backend, variable DATABASE_URL referenciando Postgres.DATABASE_URL, ADMIN_EMAIL y ADMIN_PASSWORD (contraseña nueva fuerte). Si Railway no detecta railway.json, indicar /backend/railway.json o configurar el start command manualmente: gunicorn --bind 0.0.0.0:$PORT app:app. Generar dominio público. Para usar Render con PostgreSQL de Railway, copiar la URL pública de conexión (no la privada interna); puede generar costos de tráfico. No publicar credenciales en GitHub.
## Render
Crear Web Service desde GitHub, Root Directory backend, runtime Python, build `pip install -r requirements.txt`, start `gunicorn --bind 0.0.0.0:$PORT app:app`. Variables DATABASE_URL (URL pública PostgreSQL), ADMIN_EMAIL y ADMIN_PASSWORD. Copiar URL HTTPS y comprobar que / devuelve status ok. Render y Railway son alternativas para la API; usar una API principal y una sola base de datos. No iniciar ambos simultáneamente durante la primera creación de tablas.
## Vercel
Importar repositorio GitHub, Root Directory frontend, preset Other, sin build command. Antes de desplegar editar frontend/config.js: `window.API_BASE = 'https://TU-API.onrender.com/api';` (o dominio Railway). Commit y push. Abrir URL Vercel. No usar localhost en producción.
## Android Studio
Abrir carpeta android (no la raíz). Instalar SDK 35 y JDK 17, usar Gradle 8.9. Este ZIP no incluye binario gradle-wrapper.jar: si Android Studio solicita wrapper, instalar Gradle 8.9 y ejecutar `gradle wrapper --gradle-version 8.9` en android. Sincronizar y ejecutar emulador. En local iniciar backend y frontend como arriba. En producción editar MainActivity.kt, reemplazar http://10.0.2.2:8080/ por URL HTTPS de Vercel. Cambiar usesCleartextTraffic a false para producción. Build > Generate Signed App Bundle / APK para publicar. Android Studio compila la app; GitHub/Render/Vercel/Railway no sustituyen la instalación APK.
## Alcance y seguridad
Proyecto de demostración: no pagos electrónicos, no subida binaria de fotos, no notificaciones push. Autenticación por token de sesión, contraseña con hash, permisos verificados por API. Para producción añadir expiración de tokens, limitación de intentos, CORS restringido, migraciones, control transaccional de reservas y copias de seguridad. Cambiar contraseña inicial antes de publicar; si ya se creó el administrador, modificar la variable no cambia su contraseña existente. El panel se actualiza mediante botón Actualizar (no WebSocket). No se ha desplegado ni compilado APK en este entorno. Ejecutar pruebas con `python -m unittest discover -s backend` desde raíz con dependencias instaladas.
