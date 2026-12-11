# Pruebas

## Perfil mínimo

```text
uv sync --locked
uv run --no-sync python -m pytest -m "not integration"
```

Las pruebas opcionales requieren su extra. La prueba OTLP se omite cuando no está instalado su SDK. Para enfocar por archivo usa, por ejemplo, `uv run --no-sync python -m pytest tests/unit/test_tasks.py`.

## Suite completa

Instala con `uv sync --locked --all-extras --all-groups`. Inicia PostgreSQL y Redis con `docker compose --profile redis up -d --wait db redis`. Para Mis Cuentas, prepara una base MariaDB 11.8 dedicada a pruebas y aplica la revisión con `DATABASE_URL` apuntando temporalmente a esa base. Usa las mismas credenciales en `TEST_LEDGER_DATABASE_URL` durante la suite. [Migración de Mis Cuentas](MIS_CUENTAS.md)

**PowerShell**

```powershell
$env:APP_ENV='testing'
$env:DATABASE_URL='postgresql+psycopg://template:template@127.0.0.1:5432/template'
$env:TEST_DATABASE_URL=$env:DATABASE_URL
$env:TEST_REDIS_URL='redis://127.0.0.1:6379/0'
uv run --no-sync alembic upgrade head
uv run --no-sync python scripts/check.py
```

**Linux/macOS**

```bash
export APP_ENV=testing
export DATABASE_URL='postgresql+psycopg://template:template@127.0.0.1:5432/template'
export TEST_DATABASE_URL="$DATABASE_URL" TEST_REDIS_URL='redis://127.0.0.1:6379/0'
uv run --no-sync alembic upgrade head
uv run --no-sync python scripts/check.py
```

`check.py` ejecuta Ruff, formato, mypy, Protobuf si existe el generador y pytest con cobertura del código de aplicación. El umbral es 80 % y excluye stubs. Verifica que la ejecución de integración tenga las variables requeridas y revisa saltos. Ejecuta `uv run --no-sync pip-audit --local` con el entorno que quieras auditar.

## Carga

Configura `ACCESS_TOKEN` y ejecuta `uv run --group performance locust -f tests/performance/locustfile.py --host http://localhost:8000`. Registra throughput, p50/p95/p99, errores, concurrencia, CPU y memoria. Usa credenciales de prueba, cuotas y una carga representativa. El escenario pertenece al módulo de tareas de la plantilla original.
