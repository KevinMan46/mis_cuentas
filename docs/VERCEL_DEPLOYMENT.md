# Mis Cuentas en Vercel Hobby

Angular, FastAPI y Supabase se administran por separado. Este procedimiento corresponde solo al repositorio del backend. Los pasos que crean recursos o publican código quedan para el propietario. Para resultados locales e inventario consulta el [informe de preparación](VERCEL_READINESS.md).

## 1. Preparar Windows

Necesitas Git, uv, Python 3.15, acceso al repositorio GitHub y al equipo personal de Vercel, y un proyecto Supabase con el esquema privado `ledger`. El entorno actual ya tiene migraciones y administrador. No vuelvas a crearlos. Para una base nueva sigue [Supabase](SUPABASE_SETUP.md). Docker solo es una opción para pruebas locales.

Desde la raíz en PowerShell, usa una terminal limpia. Los comandos de verificación no necesitan variables reales de conexión.

```powershell
git status --short
git check-ignore .env .vercel/project.json
uv sync --locked
uv run --no-sync python -m pytest -m "not integration and not ledger_integration"
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
```

El [runtime Python](https://vercel.com/docs/functions/runtimes/python) admite 3.15. El proyecto fija 3.15.2 para desarrollo y admite parches 3.15.x. La [detección de FastAPI](https://vercel.com/docs/frameworks/backend/fastapi) usa `[tool.vercel]` y `entrypoint = "asgi:app"`. Se crea una aplicación al importar el módulo. El motor, la autenticación y la CA temporal se inicializan en lifespan. No hay migraciones, conexión SQL durante la importación ni servidor propio en el punto de entrada. El comando habitual `uv run python -m app` sigue usando la fábrica y el archivo local `.env`.

### Probar el punto de entrada sin tocar Supabase

En una ventana nueva usa una conexión local deliberadamente inaccesible. No reutilices esta terminal para administrar bases. El punto de entrada `asgi.py` solo lee el entorno del proceso.

```powershell
$env:APP_ENV='testing'
$env:APP_PROFILE='ledger'
$env:DATABASE_URL='postgresql+psycopg://unused@127.0.0.1:1/unavailable'
$env:DATABASE_MODE='transaction'
$env:DOCS_ENABLED='false'
uv run --no-sync python -c "import uvicorn; uvicorn.run('asgi:app', loop='app.core.loops:uvicorn_loop', host='127.0.0.1', port=8001, proxy_headers=False, access_log=False)"
```

En otra terminal, comprueba 200 y 503 respectivamente. Cierra el servidor con Ctrl+C. El selector de eventos del proyecto es necesario para psycopg asíncrono en Windows.

```powershell
curl.exe -sS -i http://127.0.0.1:8001/health/live
curl.exe -sS -i http://127.0.0.1:8001/health/ready
```

Para el ciclo completo con PostgreSQL desechable y el perfil de ejemplo sigue [Pruebas](TESTING.md). No uses URLs de Supabase para las pruebas.

## 2. Preparar la conexión de ejecución

En Supabase abre **Connect → Transaction pooler**. Copia el host exacto del pooler compartido, el identificador del proyecto y el nombre de la base. Usa el puerto 6543, el usuario `ledger_runtime.PROJECT_REF` con su propia contraseña y el driver `postgresql+psycopg`. Codifica solo los componentes reservados de la contraseña una vez, por ejemplo `@` como `%40`. No uses una URL de administrador.

Comprueba con el propietario que el rol existe y que `ledger` no está entre los esquemas expuestos por la Data API. El [script de privilegios](../config/postgres/ledger-runtime-privileges.sql) crea el rol una sola vez en bases nuevas. No lo repitas si ya existe. Esta consulta de auditoría no modifica datos. Los indicadores deben ser falsos y debe aparecer una fila.

```sql
SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls,
       has_schema_privilege(rolname,'ledger','CREATE') AS can_create,
       has_table_privilege(rolname,'ledger.ledger_admin','UPDATE') AS can_edit_admin
FROM pg_roles WHERE rolname = 'ledger_runtime';
```

Revisa también membresías heredadas y propiedad de objetos. El rol necesita USAGE en ledger, CRUD en clients, accounts e inputs, lectura del administrador y SELECT, INSERT y DELETE en sesiones. No debe ser propietario, tener permisos DDL en ledger ni acceder a la versión de Alembic. Evita modificar permisos globales del proyecto compartido.

El [pooler transaccional](https://supabase.com/docs/guides/database/connecting-to-postgres) recibe conexiones cortas de SQLAlchemy con `NullPool` y `prepare_threshold=None`. Cada transacción aplica `SET LOCAL` para tiempo de consulta, espera de bloqueo e inactividad (30 s). El login y el cambio de contraseña se coordinan con el mismo advisory lock transaccional. La sesión de autenticación se cierra antes de la operación de negocio. Una petición privada puede abrir dos conexiones consecutivas. Una instancia concurrente puede abrir varias a la vez. NullPool no limita su número. Vigila conexiones activas, espera del pooler, fallos 503 y duración en Supabase y Vercel. No reintentes POST financieros automáticamente.

### TLS

El navegador usa HTTPS con Vercel. La función abre otra conexión TLS al pooler. Exige `sslmode=verify-full` para validar nombre DNS y cadena. Mantén activo el requisito de SSL en Supabase. Consulta [SSL de Supabase](https://supabase.com/docs/guides/platform/ssl-enforcement) y [libpq](https://www.postgresql.org/docs/16/libpq-connect.html).

1. Empieza con `DATABASE_TLS_CA=system`. libpq 16 o posterior usa las raíces de confianza disponibles para su OpenSSL. La instalación de Windows y la imagen Linux pueden tener almacenes diferentes. El certificado del pooler no tiene por qué compartir emisor con el de conexión directa.
2. Si falla la cadena, verifica primero el nombre de host y el emisor con el proveedor. Obtén la raíz o cadena pública apropiada de una fuente oficial. No confíes automáticamente en el certificado de servidor recibido. Verifica el origen y la huella de la CA.
3. Como alternativa elimina `DATABASE_TLS_CA` y registra `DATABASE_TLS_CA_PEM` con el texto de los certificados públicos PEM, con saltos de línea reales. La API valida el formato y escribe un archivo temporal privado una vez por instancia. Lo elimina al cerrar normalmente. Una terminación abrupta puede dejar el archivo público en el espacio temporal efímero. Nunca incluyas claves privadas. Para desarrollo también puedes usar `DATABASE_TLS_CA` con una ruta local legible. No combines fuentes de CA ni añadas `sslrootcert` a la URL del ejemplo.
4. Vuelve a desplegar después de cambiar variables. Verifica readiness y un inicio de sesión. Si falla, conserva la validación estricta.

## 3. Importar desde GitHub cuando decidas publicar

Primero revisa el diff, ejecuta CI y comprueba el autor de los commits de GitHub. Para Hobby usa un repositorio personal compatible con el plan. La rama actual de trabajo debe revisarse antes de integrarla en la rama de producción.

| Ajuste en el dashboard | Selección |
| --- | --- |
| Add New → Project → Import Git Repository | Repositorio GitHub de FastAPI, separado de Angular |
| Team y plan | Equipo personal Hobby |
| Project Name | Por ejemplo `mis-cuentas-api`, sujeto a disponibilidad |
| Framework Preset | FastAPI |
| Root Directory | `./`, raíz donde están pyproject.toml y asgi.py |
| Build Command, Install Command, Output Directory | Mantener los valores automáticos, sin activar Override |
| Python | 3.15 según el proyecto, sin requirements.txt adicional |
| Functions → Region | `iad1`, Washington D. C., cerca de AWS us-east-1 |
| Fluid Compute | Activado. No se necesita un servidor permanente |
| System Environment Variables | Activar exposición de variables del sistema al proceso |
| Production Branch | Rama estable elegida en GitHub. Comprobar antes de importar |

El [plan Hobby admite una región](https://vercel.com/docs/functions/configuring-functions/region). Los proyectos nuevos usan iad1 por defecto. Si la opción no aparece en la importación, compruébala en Settings → Functions después de crear el proyecto y vuelve a desplegar si cambias la región. No se necesita vercel.json.

## 4. Variables del dashboard

En Environment Variables selecciona **Production** de forma explícita. Copia los nombres de [.env.vercel.example](../.env.vercel.example), sustituye los marcadores y guarda la URL como Sensitive. No subas el archivo completado. Los valores JSON necesitan comillas dobles internas. La columna de entorno indica también qué adaptar en Preview cuando exista una base distinta.

| Nombre | Ejemplo | Función | Requisito | Clasificación | Entorno |
| --- | --- | --- | --- | --- | --- |
| APP_NAME | Mis Cuentas | Nombre en logs | Recomendado | Pública | Ambos |
| APP_PROFILE | ledger | API financiera | Explícito recomendado | Pública | Ambos |
| APP_ENV | production | Seguridad de la instancia | Obligatoria, staging en Preview | Pública | Ambos |
| APP_DEBUG | false | Desactivar depuración | Predeterminado obligatorio | Pública | Ambos |
| DOCS_ENABLED | false | Desactivar Swagger, ReDoc y OpenAPI | Obligatoria | Pública | Ambos |
| LOG_LEVEL | INFO | Eventos JSON | Opcional | Pública | Ambos |
| DATABASE_MODE | transaction | Pooler sin pool local | Obligatoria | Pública | Ambos |
| DATABASE_URL | `postgresql+psycopg://ledger_runtime.PROJECT_REF:ENCODED_PASSWORD@POOLER_HOST:6543/postgres?sslmode=verify-full` | Credencial de ejecución propia de cada base | Obligatoria | Sensible | Separada por entorno |
| DATABASE_TLS_CA | system | Raíces de libpq | Una fuente de CA | Pública | Ambos |
| DATABASE_TLS_CA_PEM | Certificados públicos PEM | Alternativa a system | Solo sin DATABASE_TLS_CA | Configuración protegida | Ambos |
| DATABASE_CONNECT_TIMEOUT | 5 | Conexión en segundos | Opcional | Pública | Ambos |
| DATABASE_STATEMENT_TIMEOUT_MS | 10000 | Tiempo máximo de consulta | Opcional | Pública | Ambos |
| DATABASE_LOCK_TIMEOUT_MS | 3000 | Espera de bloqueo | Opcional | Pública | Ambos |
| TRUSTED_HOSTS | `["mis-cuentas-api.vercel.app"]` | Hosts exactos del backend sin protocolo ni puerto | Obligatoria salvo VERCEL_URL automático | Pública | Separada por entorno |
| CORS_ALLOWED_ORIGINS | `["https://mis-cuentas-web.vercel.app"]` | Orígenes HTTPS directos de Angular sin ruta ni barra final | Opcional, por defecto `[]` | Pública | Separada por entorno |
| UV_NO_DEFAULT_GROUPS | 1 | Excluir grupos dev y test durante uv sync | Recomendado en build | Pública | Ambos |
| REQUESTS_PER_MINUTE | 120 | Cuota local por IP | Opcional | Pública | Ambos |
| MAX_BODY_BYTES | 65536 | Tamaño máximo de solicitud | Opcional | Pública | Ambos |
| VERCEL | 1 | Indica ejecución en la plataforma | Automática | Pública | Ambos |
| VERCEL_ENV | production o preview | Comprueba coherencia de APP_ENV | Automática | Pública | Ambos |
| VERCEL_URL | dominio generado del despliegue | Único Host alternativo si se omite TRUSTED_HOSTS | Automática | Pública | Ambos |

No registres `MIGRATION_DATABASE_URL`, contraseñas de administrador, claves de Supabase, tokens de Vercel, secretos de GitHub, credenciales de pruebas ni rutas Windows en el backend remoto. No expongas DATABASE_URL en Angular. No hacen falta APP_HOST, APP_PORT, OIDC, Redis ni extras del template. [Variables del sistema](https://vercel.com/docs/environment-variables/system-environment-variables).

### Dominios y entornos

- **Development** usa `APP_ENV=local` y la configuración local existente. El acceso directo desde Angular local usa un origen exacto, por ejemplo `http://localhost:4200`.
- **Production** usa solo la base real. Si aún no conoces el dominio de la API, omite TRUSTED_HOSTS por completo. Con las variables del sistema habilitadas se acepta únicamente VERCEL_URL de ese despliegue. Prueba esa URL, luego configura el alias estable exacto en TRUSTED_HOSTS y vuelve a desplegar. Un alias no incluido devuelve 400. No copies una URL temporal a producción por defecto.
- Si aún no existe Angular, usa `CORS_ALLOWED_ORIGINS=[]`. Añade el origen definitivo cuando esté disponible y vuelve a desplegar. Un rewrite del proyecto Angular debe preservar `/api/v1/...`, método, autorización y cuerpo, y entregar como Host el dominio permitido de la API. Comprueba el Host efectivo. No se confía en X-Forwarded-Host, no se hacen redirecciones HTTPS en la aplicación y las rutas canónicas no llevan barra final.
- **Preview** usa `APP_ENV=staging`, otro proyecto Supabase y credenciales independientes. Sin base de pruebas, no asignes secretos a Preview y omite esos despliegues con Ignored Build Step personalizado `[ "$VERCEL_ENV" = "preview" ]` si está disponible. En ese paso salir con 0 omite el build y 1 permite continuar. Comprueba el filtro en un PR. Aunque se construya un preview sin credenciales, no arrancará con acceso financiero. Nunca compartas el alcance All Environments para secretos reales.

## 5. Primer despliegue y comprobaciones

Solo cuando autorices la publicación, pulsa **Deploy** en la importación de GitHub. La conexión al repositorio puede disparar despliegues automáticos. Revisa los entornos antes de publicar. Si la aprobación inicial no permite separar Production de Preview, no introduzcas datos reales en el formulario de importación. Configura los secretos con alcance Production en Settings y genera un nuevo despliegue de la rama estable. Una compilación verde no comprueba por sí sola que funcionen PostgreSQL o las sesiones.

Comprueba en los logs del build que se seleccionan Python 3.15, uv y FastAPI. En Functions revisa región, tamaño, arranque y errores. Usa tu dominio autorizado.

```powershell
$api = 'https://mis-cuentas-api.vercel.app'
curl.exe -i "$api/health/live"
curl.exe -i "$api/health/ready"
curl.exe -i "$api/api/v1/clients"
curl.exe -i "$api/openapi.json"
curl.exe -i -X OPTIONS "$api/api/v1/clients" -H "Origin: https://mis-cuentas-web.vercel.app" -H "Access-Control-Request-Method: GET" -H "Access-Control-Request-Headers: Authorization,Content-Type,X-Request-ID,X-Correlation-ID"
```

Resultados previstos con el origen configurado y sin una pantalla de protección de Vercel interpuesta:

- live y ready devuelven 200 y `Cache-Control: no-store`. Live no consulta SQL. Ready ejecuta SELECT 1 y responde 503 al fallar. El presupuesto es el menor entre el tiempo de conexión más 2 segundos y 12 segundos. El valor inicial es 7 segundos. Un arranque en frío añade latencia fuera de esta medida.
- Clientes sin autenticación devuelve 401 y OpenAPI devuelve 404. El preflight autorizado devuelve el origen exacto. Uno ajeno no debe recibir autorización CORS. Las cabeceras de respuesta incluyen X-Request-ID y X-Correlation-ID. La API genera su propio ID y usa como correlación un UUID válido del cliente, primero X-Correlation-ID y después X-Request-ID.
- En Postman local, sin sincronizar secretos, usa POST `/api/v1/auth/login` con username y password del administrador. Guarda temporalmente access_token como secreto y envíalo como Bearer en GET `/api/v1/auth/me`. Comprueba 200, luego POST `/api/v1/auth/logout` con el mismo token y verifica 204. Repite /auth/me y espera 401. No copies tokens a informes ni crees movimientos ficticios en producción.

En **Logs** filtra por despliegue y busca `request_id`. El evento request_complete usa la plantilla de ruta del router, método, duración, código e IDs. Revisa también fallos de inicio de la función. No añadas trazas de cuerpos, cabeceras, SQL o variables. Los registros de plataforma tienen su propia política de acceso y retención. Evita datos personales en URLs.

| Síntoma | Comprobación |
| --- | --- |
| Fallo al importar ASGI | Verifica raíz, entrypoint, versión de Python y variables presentes en el entorno correcto. Los errores de configuración se resumen para proteger secretos. |
| 400 Invalid host | Autoriza el host de destino exacto, sin esquema ni ruta. Comprueba el dominio que usa el rewrite. |
| Preflight bloqueado | Verifica HTTPS, dominio, puerto, método y cabeceras. Un error de red o un 429 previo a CORS puede quedar oculto por el navegador. |
| 401 o 403 | Distingue la protección de despliegues de Vercel del Bearer de la API. Comprueba vigencia, revocación y reloj. |
| 429 | Respeta Retry-After. Comprueba si un proxy concentra varias IP. |
| 503 o 504 | Revisa proyecto activo, DNS, CA del pooler, puerto, rol, límites de conexiones y esperas. 504 indica límite de procesamiento. Verifica el estado antes de repetir operaciones. |
| Ready correcto, login falla | SELECT 1 no verifica tablas ni permisos. Revisa versión del esquema, privilegios y administrador existente. |

## 6. Seguridad y límites

La [cabecera de Vercel](https://vercel.com/docs/headers/request-headers#x-vercel-forwarded-for) se usa para cuotas solo en la plataforma con VERCEL=1 y entorno production o preview. Se exige una IP única y válida. Si falta o resulta ambigua, las solicitudes comparten el contador desconocido. Fuera de Vercel se usa el peer ASGI. No simules esas variables en servidores accesibles directamente. No se usa la IP para conceder permisos. Comprueba el comportamiento real desde el dominio directo y desde el rewrite antes de abrir el acceso.

El límite de login es de diez intentos por IP, minuto y proceso. Las instancias y reinicios impiden garantías globales. En [Firewall → Rate Limiting](https://vercel.com/docs/vercel-firewall/vercel-waf/rate-limiting) evalúa la regla disponible en Hobby para POST a /api/v1/auth/login por IP. Empieza con observación, revisa usuarios tras NAT y fija una ventana soportada por el plan. No se creó ninguna regla remota.

[Hobby](https://vercel.com/docs/plans/hobby) está orientado a uso personal no comercial. Revisa cuotas de CPU, memoria e invocaciones. Los [límites publicados](https://vercel.com/docs/functions/limitations) incluyen 2 GB, 1 vCPU, 300 segundos con Fluid Compute y 500 MB sin comprimir para Python. La aplicación acota el cuerpo a 64 KiB y la espera hasta iniciar respuesta a 15 segundos. Vigila consumo y pausas de la base gratuita. No uses pings artificiales. Activa MFA en GitHub, Vercel y Supabase, conserva códigos de recuperación y respaldos cifrados, prueba restauraciones y rota credenciales ante incidentes.

## 7. Publicación continua y recuperación

1. **Validación y pruebas.** GitHub Actions comprueba la versión, lock, Ruff, mypy, Protobuf, pruebas, privilegios, cobertura y seguridad con servicios desechables. No requiere secretos reales. Las pruebas del entrypoint participan en pytest automáticamente.
2. **Construcción.** El builder Python toma el [código incluido](https://vercel.com/docs/deployments/vercel-ignore), instala el lock y genera una función. .vercelignore incluye la aplicación Python y los metadatos. Git solo envía lo versionado y la CLI puede ver archivos locales. No dependas de exclusiones para proteger secretos. Revisa el inventario real tras cada cambio de herramienta.
3. **Despliegue.** La [integración GitHub](https://vercel.com/docs/git) reacciona a los pushes. No hay otro deploy en Actions. Protege la rama de producción con revisiones y checks cuando el repositorio lo permita. Un despliegue iniciado por push puede ejecutarse en paralelo a CI.
4. **Migraciones futuras.** Usa una estación administrativa y una terminal separada con configuración local segura, sin variables VERCEL. Apunta MIGRATION_DATABASE_URL al Session Pooler 5432 con TLS verificado. Verifica proyecto y respaldo, prueba el cambio en una copia, revisa SQL y aplica solo revisiones aprobadas con `uv run --no-sync alembic --name ledger upgrade head`. Comprueba `uv run --no-sync alembic --name ledger current` y `uv run --no-sync alembic --name ledger check`. Planifica cambios compatibles primero y retira columnas después de la ventana de reversión. Nunca ejecutes Alembic en la función.
5. **Rollback.** En Deployments usa [Instant Rollback](https://vercel.com/docs/deployments/rollback-production-deployment) de producción. Hobby permite el despliegue inmediatamente anterior. Vuelve a verificar dominios, configuración, health y sesiones. Recupera la rama estable antes de reactivar promociones. El rollback del código no revierte PostgreSQL. Si es el primer despliegue, detén el acceso o corrige y vuelve a desplegar. Evita downgrade destructivo sobre datos reales.
