# Mis Cuentas con PostgreSQL y Supabase

Angular llama a FastAPI. Solo el backend se conecta a PostgreSQL. La identidad sigue en Mis Cuentas. No se necesitan claves de la Data API, Supabase Auth ni Docker para usar Supabase.

## 1. Preparar el equipo

Desde la raíz en PowerShell, con uv y Python 3.15 disponibles, ejecuta lo siguiente.

```powershell
uv sync --locked
```

Elige una de las dos rutas siguientes. Los comandos de copia respetan el archivo personal. Si ya existe `.env`, guarda una copia privada fuera del repositorio y edita manualmente las variables indicadas. Las variables de la terminal tienen prioridad sobre el archivo. Usa una terminal nueva si acabas de correr pruebas.

### PostgreSQL local

Usa un volumen de desarrollo vacío. El servicio db escucha en 127.0.0.1 y usa el puerto 5432 por defecto. Si está ocupado, cambia `$env:POSTGRES_PORT` antes de iniciar Compose y ajusta la URL. El resto del Compose corresponde al ejemplo tasks.

```powershell
docker compose up -d --wait db
if (!(Test-Path .env)) { Copy-Item .env.mis-cuentas.example .env }
```

El ejemplo local usa el usuario de desarrollo de Compose y la base template. También puedes usar una base vacía propia. Con `APP_ENV=local` o `testing`, si el host es local o el servicio db y el modo es direct o session, la CLI y Alembic pueden usar `DATABASE_URL` cuando falta `MIGRATION_DATABASE_URL`. Continúa en el paso 3. Para usar permisos separados sigue también el paso 4.

## 2. Preparar Supabase Free

Crea un proyecto vacío, guarda su contraseña de base de datos en un gestor y abre **Connect**. Copia el host, referencia y base de las cadenas del pooler compartido. Mantén `ledger` fuera de **Exposed schemas** de la Data API, incluso después de futuras migraciones. Si el proyecto solo sirve a este backend puedes desactivar la Data API.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.mis-cuentas.supabase.example .env }
notepad .env
```

Completa el [ejemplo remoto](../.env.mis-cuentas.supabase.example). Conserva `APP_PROFILE=ledger`, `APP_NAME=Mis Cuentas`, `APP_ENV=local` y el prefijo `postgresql+psycopg://`. Para la contraseña dentro de la URL codifica cada carácter reservado una sola vez en UTF-8. Por ejemplo, `a@b:c/#%` se convierte en `a%40b%3Ac%2F%23%25`. Usa la contraseña original en los diálogos de contraseña. No uses codificadores web ni pegues secretos en comandos.

| Uso | Configuración |
| --- | --- |
| Alembic y CLI | `MIGRATION_DATABASE_URL` con postgres.PROJECT_REF y Session Pooler 5432 para IPv4, o conexión directa con su usuario y host originales si hay conectividad. |
| API persistente | `DATABASE_MODE=session` y `DATABASE_URL` con ledger_runtime.PROJECT_REF en 5432. El rol se crea después de migrar. |
| API serverless | `DATABASE_MODE=transaction` y URL de ejecución en 6543. Sin pool local ni preparación automática. |
| PostgreSQL directo | `DATABASE_MODE=direct`, por defecto. Usa el host y usuario de la conexión directa. |

Activa la exigencia de SSL en el proyecto. Conserva `?sslmode=verify-full` en las dos URLs. Descarga la CA de la configuración SSL de la base y apunta `DATABASE_TLS_CA` al archivo accesible por el proceso, por ejemplo `C:/certs/supabase-ca.crt`. Comprueba la cadena del host elegido. Si el pooler usa una CA pública, utiliza un paquete de confianza que incluya su emisor. Si libpq ya tiene la CA correcta puedes omitir esa variable. Usa el nombre DNS exacto. Ante errores de certificado revisa host y cadena sin reducir la verificación. Consulta [conexiones](https://supabase.com/docs/guides/database/connecting-to-postgres) y [TLS de Supabase](https://supabase.com/docs/guides/platform/ssl-enforcement).

## 3. Comprobar y migrar

Confirma el destino administrativo sin mostrar contraseñas. En una base nueva Alembic inicializa el esquema al ejecutar su entorno. Revisa el destino antes de ejecutar cualquier comando de Alembic.

```powershell
uv run --no-sync python -c "from app.core.config import Settings; from sqlalchemy.engine import make_url; u=make_url(Settings().administrative_url); print(u.host,u.port,u.database)"
uv run --no-sync alembic --name ledger upgrade head
uv run --no-sync alembic --name ledger current
uv run --no-sync alembic --name ledger check
```

Espera `pg_ledger_0001 (head)`. En SQL Editor o Navicat comprueba las cinco tablas y `ledger_alembic_version`.

```sql
SELECT current_database(), current_user;
SELECT table_name FROM information_schema.tables
WHERE table_schema = 'ledger' ORDER BY table_name;
```

## 4. Crear el rol de ejecución

En el SQL Editor del proyecto nuevo, como propietario de la migración, ejecuta una vez [ledger-runtime-privileges.sql](../config/postgres/ledger-runtime-privileges.sql). Si el rol ya existe, revisa propiedad y permisos antes de continuar. Asigna una contraseña aleatoria al rol con el gestor de roles o con psql conectado como administrador. Para psql sustituye los marcadores y escribe la contraseña cuando la pida.

```powershell
psql "host=POOLER_HOST port=5432 dbname=postgres user=postgres.PROJECT_REF sslmode=verify-full sslrootcert=C:/certs/supabase-ca.crt"
```

En psql ejecuta `\password ledger_runtime` y sal con `\q`. Completa `DATABASE_URL` con esa credencial. El rol solo lee el administrador, puede consultar, insertar y eliminar sesiones y tiene CRUD de negocio. Las columnas IDENTITY generan IDs sin permisos directos sobre secuencias. No le concedas propiedad, CREATE ni acceso a la tabla de versión. Revisa permisos de objetos nuevos en cada revisión.

## 5. Administrador y API

```powershell
uv run --no-sync python -m app.modules.ledger.admin admin
uv run --no-sync python -m app
```

La CLI pide la contraseña dos veces sin mostrarla. Para cambiarla y revocar las sesiones usa `uv run --no-sync python -m app.modules.ledger.admin admin --reset`. Mantén la conexión administrativa solo en el entorno de administración. Retírala del entorno de la API remota después del alta.

En otra terminal ejecuta `Invoke-RestMethod http://127.0.0.1:8000/health/ready`. En [Swagger](http://127.0.0.1:8000/docs) usa POST /api/v1/auth/login con username y password. Pega únicamente access_token en Authorize, consulta GET /api/v1/auth/me y GET /api/v1/clients. Prueba POST /api/v1/auth/logout y confirma que /auth/me devuelve 401. [Colección Postman y contratos](MIS_CUENTAS.md).

En Navicat selecciona PostgreSQL, el host de Session Pooler, puerto 5432, base postgres, usuario con sufijo de proyecto y verificación completa con CA. Prueba la conexión, actualiza los esquemas y revisa ledger. Con el rol de ejecución la tabla de versión no debe ser visible mediante consultas. Evita exportar contraseñas o hashes.

## 6. Preparar la futura importación

Trabaja en una copia vacía con respaldo, sin escritores y con el propietario. Exporta CSV UTF-8 con encabezados. Conserva IDs positivos como texto sin notación científica y comprueba que quepan en BIGINT. JavaScript pierde precisión por encima de 9007199254740991. Conserva los importes con punto decimal, dos decimales y signo. Valida rangos, duplicados, referencias y movimientos distintos de cero. Usa fechas con zona explícita o NULL para fechas históricas ausentes.

Importa clients, accounts e inputs en ese orden, incluyendo id. Omite administrador, sesiones y versión. Valida conteos y saldos antes de confirmar la carga. Después ejecuta [ledger-reseed.sql](../config/postgres/ledger-reseed.sql) con la API detenida. Para tablas pobladas el siguiente ID será el máximo más uno. En tablas vacías empezará en uno. Comprueba margen antes de BIGINT máximo. Los cambios de setval no se deshacen con rollback. Este script se reserva para la carga inicial, no para mantenimiento periódico. Verifica saldos contra el origen antes de reabrir escrituras.

## 7. Futuro despliegue en Vercel

Configura `APP_PROFILE=ledger`, `APP_NAME=Mis Cuentas`, `APP_ENV=production`, `APP_DEBUG=false`, `DOCS_ENABLED=false`, `TRUSTED_HOSTS` como lista JSON de dominios exactos de la API y `CORS_ALLOWED_ORIGINS` como lista JSON de orígenes HTTPS de Angular. Usa `DATABASE_MODE=transaction`, `DATABASE_URL` con el rol restringido y TLS verificado, y proporciona la CA en una ruta legible si hace falta. Excluye `MIGRATION_DATABASE_URL`. Ejecuta migraciones desde un entorno administrativo independiente.

Los valores iniciales son `DATABASE_CONNECT_TIMEOUT=5` segundos, `DATABASE_STATEMENT_TIMEOUT_MS=10000` y `DATABASE_LOCK_TIMEOUT_MS=3000`. En direct y session también aplican `DATABASE_POOL_SIZE=2`, `DATABASE_MAX_OVERFLOW=0` y `DATABASE_POOL_TIMEOUT=5` segundos por proceso. Dimensiona según conexiones disponibles. Antes de desplegar valida el punto de entrada ASGI, versión de Python, dependencias binarias, ciclo de vida, latencia, conexiones concurrentes, certificados, proxy e IP de cliente. El límite de login es por proceso. Evalúa cuotas compartidas antes de escalar. [Runtime Python](https://vercel.com/docs/functions/runtimes/python).
