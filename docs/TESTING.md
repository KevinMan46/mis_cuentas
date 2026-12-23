# Pruebas

## Perfil mínimo

```text
uv sync --locked
uv run --no-sync python -m pytest -m "not integration"
```

Las pruebas opcionales requieren su extra. La prueba OTLP se omite cuando no está instalado su SDK. Para enfocar por archivo usa, por ejemplo, `uv run --no-sync python -m pytest tests/unit/test_tasks.py`.

## Suite completa

Instala con `uv sync --locked --all-extras --all-groups`. Inicia PostgreSQL y Redis con `docker compose --profile redis up -d --wait db redis`. En una instancia desechable crea `tasks_test` y `ledger_test` con `docker compose exec -T db createdb -U template tasks_test` y `docker compose exec -T db createdb -U template ledger_test`. Las pruebas requieren 127.0.0.1 y esos nombres exactos. Usa una terminal limpia y excluye cualquier configuración administrativa real de `.env`.

En la base desechable aplica una vez los permisos de ledger después de crear el esquema. La prueba entre instancias utiliza SET LOCAL ROLE ledger_runtime y requiere que la conexión de pruebas pueda asumir ese rol. El rol pertenece al clúster. Si ya existe en un clúster reutilizado, verifica los grants para ledger_test antes de continuar. Para comprobar Vercel sin credenciales sigue la [prueba de ASGI](VERCEL_DEPLOYMENT.md).

**PowerShell**

```powershell
$env:APP_ENV='testing'
$env:APP_PROFILE='tasks'
$env:DATABASE_URL='postgresql+psycopg://template:template@127.0.0.1:5432/tasks_test'
$env:TEST_DATABASE_URL=$env:DATABASE_URL
$env:TEST_LEDGER_DATABASE_URL=$env:DATABASE_URL.Replace('tasks_test','ledger_test')
$env:MIGRATION_DATABASE_URL=$env:TEST_LEDGER_DATABASE_URL
$env:APP_PROFILE='ledger'
uv run --no-sync alembic --name ledger upgrade head
Get-Content -Raw config/postgres/ledger-runtime-privileges.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U template -d ledger_test
$env:APP_PROFILE='tasks'
$env:MIGRATION_DATABASE_URL=$env:TEST_DATABASE_URL
$env:TEST_REDIS_URL='redis://127.0.0.1:6379/0'
uv run --no-sync alembic upgrade head
Remove-Item Env:MIGRATION_DATABASE_URL
uv run --no-sync python scripts/check.py
```

**Linux/macOS**

```bash
export APP_ENV=testing APP_PROFILE=tasks
export DATABASE_URL='postgresql+psycopg://template:template@127.0.0.1:5432/tasks_test'
export TEST_LEDGER_DATABASE_URL='postgresql+psycopg://template:template@127.0.0.1:5432/ledger_test'
APP_PROFILE=ledger MIGRATION_DATABASE_URL="$TEST_LEDGER_DATABASE_URL" uv run --no-sync alembic --name ledger upgrade head
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U template -d ledger_test < config/postgres/ledger-runtime-privileges.sql
export MIGRATION_DATABASE_URL="$DATABASE_URL"
export TEST_DATABASE_URL="$DATABASE_URL" TEST_REDIS_URL='redis://127.0.0.1:6379/0'
uv run --no-sync alembic upgrade head
unset MIGRATION_DATABASE_URL
uv run --no-sync python scripts/check.py
```

`check.py` ejecuta Ruff, formato, mypy, Protobuf si existe el generador y pytest con cobertura del código de aplicación. El umbral es 80 % y excluye stubs. Verifica que la ejecución de integración tenga las variables requeridas y revisa saltos. Ejecuta `uv run --no-sync pip-audit --local` con el entorno que quieras auditar.

## Carga

Configura `ACCESS_TOKEN` y ejecuta `uv run --group performance locust -f tests/performance/locustfile.py --host http://localhost:8000`. Registra throughput, p50/p95/p99, errores, concurrencia, CPU y memoria. Usa credenciales de prueba, cuotas y una carga representativa. El escenario pertenece al módulo de tareas de la plantilla original.
