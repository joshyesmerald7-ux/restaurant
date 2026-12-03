# CelestStar Restaurante — actualización profesional

Proyecto para GitHub + Render (Flask) + Railway (MySQL) + Vercel (HTML/CSS/JS) + Android Studio (WebView HTTPS).

## Actualizar sin perder datos
1. Haz una copia de seguridad de MySQL en Railway (Backups) y de tu carpeta local. Detén temporalmente el uso del restaurante durante la actualización. No borres las tablas antiguas `user` y `record`.
2. En Render > Environment conserva DATABASE_URL (URL pública real de Railway). Agrega ADMIN_EMAIL = admin@celeststar.pe y ADMIN_PASSWORD = una contraseña privada de al menos 12 caracteres. Si ya existía ese administrador y necesitas cambiar su contraseña, añade temporalmente RESET_ADMIN_PASSWORD = 1. Guarda. Después del despliegue nuevo elimina RESET_ADMIN_PASSWORD y vuelve a desplegar. No publiques credenciales.
3. Copia el contenido de esta carpeta CelestStar encima de tu carpeta local existente, conservando .git. No crees otro repositorio. Ejecuta `git status`, `git add .`, `git commit -m "Panel administrativo y MySQL normalizado"`, `git push origin main`.
4. Render debe desplegar la rama main, raíz backend, build `pip install -r requirements.txt`, start `gunicorn --bind 0.0.0.0:$PORT app:app`. No crees otro servicio. Espera a Live. Si falla, revisa Logs antes de continuar. La migración se ejecuta al iniciar con un único worker (configuración predeterminada); no ejecutes varias instancias durante la migración.
5. En Railway verifica las tablas usuarios, roles, categorias, platos, mesas, pedidos, detalle_pedidos, reservas, pagos, inventario y migraciones. La migración legacy-v1 copia usuarios (hashes, no tokens), platos, pedidos y reservas de las tablas antiguas, conservando sus IDs. Los detalles históricos no tenían ID de plato: se conserva nombre, cantidad y precio. Las tablas antiguas quedan intactas. No migra datos de una instancia SQLite anterior. Si ya existían tablas nuevas con datos incompatibles, detente y revisa los logs; no borres nada.
6. Vercel: raíz frontend, preset Other, sin build ni variables de base de datos. Espera a Ready. Si Vercel se adelanta a Render, espera al backend nuevo antes de iniciar sesión.
7. Cliente: https://restaurant-frontend-pi-one.vercel.app/ . Administrador: https://restaurant-frontend-pi-one.vercel.app/?admin=1 . Inicia sesión con el correo y contraseña que configuraste. Si el correo ya pertenece a un cliente, el sistema no lo eleva automáticamente a administrador; usa otro correo. El backend verifica el rol en cada ruta administrativa. Las sesiones duran 8 horas y un nuevo login invalida el token anterior.
8. Android Studio: Open > CelestStar/android, sincroniza Gradle con JDK 17 y SDK 35, ejecuta en emulador o teléfono. Es una aplicación WebView que abre el panel administrativo publicado, no una interfaz nativa independiente. Necesita Internet. Si Android Studio solicita Gradle, usa una versión compatible con el plugin del proyecto.

## Pruebas
- GET https://celeststar-backend.onrender.com/ debe devolver database=mysql.
- GET /api/menu debe listar platos. Crea un cliente de prueba, realiza un pedido y confirma que aparece en pedidos y detalle_pedidos.
- Inicia sesión como administrador, cambia el estado de un pedido, registra un pago manual, añade un insumo, configura una mesa. Comprueba los datos en Railway.
- Comprueba que un cliente no puede acceder al panel ni a las rutas administrativas.
- El inventario es manual, no descuenta recetas automáticamente. Los pagos son registros administrativos, no cobran dinero. Los usuarios se consultan; no se implementa edición de roles desde el panel. Eliminar plato lo oculta para preservar historial. Las reservas validan coincidencia exacta de fecha/hora, no intervalos de duración.
- Los gráficos representan pedidos entregados, no necesariamente pagos cobrados.

## Desarrollo local
Python: `cd backend`, `pip install -r requirements.txt`, configura ADMIN_PASSWORD en el entorno, `python app.py`. Para usar el frontend local cambia config.js temporalmente a http://localhost:8000/api y sirve frontend con `python -m http.server 8080`. No subas ese cambio a producción.
Pruebas: `python -m unittest discover -s backend` desde la raíz. GitHub Actions ejecuta pruebas y comprobación JS. No se ha ejecutado una migración real en tu cuenta ni compilado Android en el entorno de preparación.
