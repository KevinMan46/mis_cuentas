# PostgreSQL y migraciones

## Mis Cuentas

Sigue la [guía operativa](SUPABASE_SETUP.md). Usa `uv run alembic --name ledger revision --autogenerate -m "change ledger"` y revisa el SQL antes de aplicarlo. Solo se comparan las tablas registradas del esquema privado. Las eliminaciones y cambios de constraints requieren revisión manual. El directorio `migrations/ledger_versions` y `config/mariadb` son históricos. Para ambas líneas activas configura `MIGRATION_DATABASE_URL` fuera del desarrollo local.

## Ejemplo con APP_PROFILE=tasks

Configura `DATABASE_URL` con el driver `postgresql+psycopg`. Ajusta el pool considerando conexiones máximas por réplica. Las sesiones viven dentro de la operación, los timestamps se escriben en UTC y el ejemplo usa UUID. El índice de propietario y fecha sostiene el orden principal y un constraint valida los estados.

```text
uv run alembic current
uv run alembic revision --autogenerate -m "add products"
uv run alembic upgrade head
uv run alembic check
```

Registra los nuevos modelos en `migrations/env.py`. Revisa los tipos, índices, restricciones y las operaciones `downgrade` autogeneradas. Aplica cambios amplios en fases para que versiones consecutivas de la app convivan. Haz un backup con `pg_dump` y verifica recuperación en un entorno aislado con `pg_restore`. Ejecuta una reversión que borre datos solo tras confirmar una recuperación válida.

Usa `EXPLAIN (ANALYZE, BUFFERS)` en un entorno controlado para comparar planes con datos representativos. Considera paginación por cursor cuando offsets altos afecten p95. Esta API no administra la tabla de usuarios porque la identidad reside en el proveedor OIDC. Usa claves foráneas para relaciones que pertenezcan a módulos persistidos localmente.
