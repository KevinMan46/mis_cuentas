# Desarrollo cotidiano

Instala Python con `uv python install`, dependencias con `uv sync --locked` y copia `.env.example` a `.env` con `Copy-Item` en PowerShell o `cp` en Linux/macOS. Levanta PostgreSQL y migra con `docker compose up -d --wait db` y `uv run --no-sync alembic upgrade head`. Ejecuta `uv run --no-sync python -m app`. En Windows ese entrypoint elige el event loop requerido por Psycopg.

| Cambio | Dónde trabajar y cómo verificar |
| --- | --- |
| Endpoint REST | Añade la ruta al router del módulo, contratos Pydantic y principal autenticado. Llama al servicio, prueba 401, 403 y el resultado. Abre `/openapi.json` en local o ejecuta `uv run --no-sync python -c "from app.main import create_app; print(create_app().openapi()['paths'].keys())"`. |
| Módulo nuevo | Sigue [crear un módulo](CREATE_MODULE.md). Registra el router en el punto de composición y modelos en Alembic si hay persistencia. |
| Regla o validación | Valida forma y límites en `schemas.py`. Pon invariantes de negocio en el servicio y restricciones persistentes cuando sean necesarias. Prueba el caso válido y la violación. |
| Entidad y migración | Actualiza `models.py` y registra su import en `migrations/env.py`. Usa `uv run --no-sync alembic revision --autogenerate -m "add category"`, revisa la revisión, aplica y ejecuta `alembic check`. |
| Consulta | Empieza en el servicio o el repositorio del módulo. Incluye filtros de propiedad, parámetros y paginación en SQL. Prueba límites contra PostgreSQL. |
| Integración externa | Construye el cliente en el módulo dueño. Usa timeouts y reintentos acotados, con idempotencia para mutaciones. El cliente HTTP compartido se crea en el lifespan. |
| Permiso | Declara el nombre cerca del servicio, configura el mapa `OIDC_ROLE_PERMISSIONS` y aplica `Principal.require` en la operación. Verifica acceso cruzado si aplica. |
| Prueba | Empieza por `uv run --no-sync python -m pytest tests/unit/test_tasks.py`. Para filtros por nombre usa `-k`. Aísla datos e identidad en pruebas de integración. |
| Depuración | Usa `docker compose logs --tail=100 backend`, `/health/ready` y el ID de correlación. Reproduce en local con el mismo flag o extra. Consulta [diagnóstico](TROUBLESHOOTING.md). |
| Dependencias | Cambia solo las afectadas con `uv add` o `uv lock --upgrade-package <paquete>`. Revisa versión, compatibilidad y hashes del diff. Ejecuta `uv lock --check`, pruebas y `pip-audit --local`. |
| Protobuf | Instala `--group codegen` y ejecuta `uv run --no-sync python scripts/generate_proto.py`. Verifica con `--check` y prueba clientes que dependan del contrato. |

Usa `uv run --no-sync ruff check .` y `uv run --no-sync ruff format --check .` en cambios locales. Para tipos y cobertura de la plantilla completa usa la [suite de CI](TESTING.md).
