# Informe de migración de Mis Cuentas

## Resultado

La API usa PostgreSQL mediante SQLAlchemy asíncrono y psycopg 3. El perfil predeterminado ledger mantiene la autenticación local y los permisos REST. tasks requiere selección explícita. No se cambiaron Angular, la base original ni el archivo personal de configuración. No se importaron datos, ejecutaron cambios remotos ni crearon commits.

La revisión pg_ledger_0001 crea las tres tablas de negocio, el administrador y las sesiones en ledger. Usa BIGINT IDENTITY BY DEFAULT, fechas con zona, BYTEA de 32 bytes y NUMERIC(10,2) y NUMERIC(8,2). Se conserva la expiración en segundos Unix. Las FK impiden borrar padres con hijos. El código 23503 se traduce a conflicto. Los fallos operativos, incluidos bloqueo, deadlock y serialización de psycopg, devuelven indisponibilidad sin reintentos de escrituras. Otros errores de integridad conservan su tratamiento independiente.

Se retiró asyncmy del lock con uv y se promovieron argon2-cffi y anyio a dependencias base. No se añadió otro driver ni se cambió Python. Se mantuvo la imagen de PostgreSQL existente. El Dockerfile instala las dependencias base y copia las migraciones sin cambios adicionales. [Decisión](adr/0004-ledger-postgresql.md) y [recuperación](../PLANS.md).

## Evidencia local

| Verificación | Resultado |
| --- | --- |
| Windows, CPython 3.15.2, PostgreSQL 17.6 desechable y Redis 8.0.5 en WSL | 73 pruebas aprobadas, 92,20 % de cobertura. Incluye concurrencia, expiración, CLI, rollback, hashes, UTC y saldo de −75,00. |
| Entorno mínimo, selección de CI | 54 aprobadas, 2 omitidas por ausencia de gRPC y OpenTelemetry SDK, 17 excluidas por el filtro. Suite completa final sin omisiones. |
| Proyecto derivado sin tasks | 19 aprobadas. |
| scripts/check.py con uv 0.13.10 aislado | Versiones, lock, Ruff, formato, mypy en 51 archivos y Protobuf aprobados. |
| Alembic | Creación desde cero, segunda ejecución, ciclo de downgrade y reconstrucción en base desechable, SQL offline y check sin diferencias. Check también pasó para tasks. |
| Privilegios | Scripts de ambos perfiles probados. Login, escrituras de negocio y logout con ledger_runtime, alta y reset con conexión administrativa y entrada de contraseña simulada. |
| API | Uvicorn mínimo respondió 200 en readiness. OpenAPI ordenado idéntico tras normalizar exclusivamente el máximo de ID. |
| Operación | Reseed vacío y con filas, validación YAML y docker compose config correctos. Gitleaks sin hallazgos en directorio e historial. pip-audit local sin vulnerabilidades conocidas. Trivy no detectó hallazgos altos o críticos en Dockerfile con las reglas integradas. La descarga de reglas externas falló por el gestor de credenciales de Docker. |

## Límites y puesta en marcha

Docker Desktop no tenía motor activo. Quedan pendientes arranque Compose, imágenes, SBOM y análisis de imágenes, Linux en CI y las versiones exactas de servicios del pipeline. Se probaron las opciones de ambos modos de pooler contra PostgreSQL local. Falta verificar TLS, permisos gestionados y conectividad de Supabase, interfaz Angular, Navicat y Vercel. No se ha probado la importación real. Revisar IDs superiores al entero seguro de JavaScript y el límite de login por proceso.

La [guía de puesta en marcha](SUPABASE_SETUP.md) detalla variables definitivas, comandos PowerShell, CA, pasos de Supabase, verificación con Swagger y Navicat, preparación CSV, ajustes de secuencias y trabajo futuro para Vercel. Las [instrucciones de prueba](TESTING.md) separan las dos bases desechables.

## Inventario de entrega

No se eliminaron archivos. Las revisiones y el SQL de MariaDB quedan como referencia histórica.

### Creados

- `.env.mis-cuentas.supabase.example`
- `config/postgres/ledger-reseed.sql`
- `config/postgres/ledger-runtime-privileges.sql`
- `docs/POSTGRESQL_MIGRATION.md`
- `docs/SUPABASE_SETUP.md`
- `docs/adr/0004-ledger-postgresql.md`
- `migrations/ledger_postgres/pg_ledger_0001_create_ledger.py`
- `tests/security/ledger_privileges.sql`
- `tests/unit/test_ledger_database.py`

### Modificados

- `.env.example`
- `.env.mis-cuentas.example`
- `.github/workflows/ci.yml`
- `.github/workflows/compatibility.yml`
- `.gitignore`
- `PLANS.md`
- `README.md`
- `alembic.ini`
- `app/core/config.py`
- `app/core/database.py`
- `app/core/dependencies.py`
- `app/core/runtime.py`
- `app/main.py`
- `app/modules/ledger/admin.py`
- `app/modules/ledger/auth.py`
- `app/modules/ledger/models.py`
- `app/modules/ledger/schemas.py`
- `app/modules/ledger/service.py`
- `compose.yaml`
- `docs/COMPATIBILITY.md`
- `docs/DATABASE.md`
- `docs/MIS_CUENTAS.md`
- `docs/SECURITY.md`
- `docs/TESTING.md`
- `docs/adr/0002-ledger-mariadb.md`
- `docs/adr/0003-ledger-local-auth.md`
- `docs/postman/Mis-Cuentas.postman_collection.json`
- `docs/security/ASVS_MATRIX.md`
- `docs/security/THREAT_MODEL.md`
- `migrations/env.py`
- `pyproject.toml`
- `scripts/bootstrap.py`
- `tests/architecture/test_public_surface.py`
- `tests/conftest.py`
- `tests/contracts/test_foundation_contract.py`
- `tests/contracts/test_tasks_contract.py`
- `tests/e2e/test_foundation.py`
- `tests/integration/test_ledger.py`
- `tests/security/test_policy.py`
- `tests/unit/test_http.py`
- `uv.lock`

