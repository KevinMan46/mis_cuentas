# Usar la plantilla

La plantilla ofrece capacidades, no obligaciones. Comienza con Python, uv, FastAPI, REST, Pydantic y Pydantic Settings, SQLAlchemy, PostgreSQL, Alembic, OIDC y autorización para recursos protegidos. Conserva logging, health checks, pytest, Ruff, mypy, Docker y CI básico.

## Crear y configurar el repositorio

1. Obtén una copia autorizada con GitHub **Use this template** o clona la fuente con `git clone <URL-del-repositorio>`. Si quieres eliminar el ejemplo, ejecuta el generador desde un checkout limpio de la plantilla, antes de personalizar el producto. Después inicializa Git en el destino con `git init -b main` y conecta el remoto que corresponda.
2. Usa el mismo comando en PowerShell, Linux y macOS. Añade `--dry-run` para confirmar destino y variante. Omite `--without-example` si deseas conservar tareas, contratos y pruebas del ejemplo.

```text
uv sync --locked
uv run --no-sync python scripts/bootstrap.py ../inventory-api --name inventory-api --product "Inventory API" --description "Gestión de inventario" --without-example
cd ../inventory-api
uv sync --locked
```

El generador exige un destino inexistente con un padre válido. Regenera el lockfile, conserva el repositorio de origen y prepara una revisión Alembic base si retiras el ejemplo. Trata la revisión base y la revisión de tareas como historiales para bases nuevas distintas. En un producto ya desplegado, migra sus datos antes de retirar tablas o contratos. Selecciona la licencia del nuevo repositorio antes de publicarlo.

3. Elige las capacidades con la tabla siguiente. Para cada una, distingue implementación, dependencias, flags y servicios desplegados. Configura `.env` desde `.env.example` o usa variables inyectadas. Revisa `DATABASE_URL`, `TRUSTED_HOSTS`, CORS y el [contrato de identidad](SECURITY.md). Configura nombres, roles, audiencia y URLs del producto. Compose pasa al contenedor las variables declaradas en `compose.yaml`. Para otras variables usa el manifiesto del servicio o ejecuta Python localmente con `.env`.
4. Crea el primer [módulo de negocio](CREATE_MODULE.md). Define modelos, añade su import a Alembic y revisa la migración. Escribe reglas en un servicio, empieza con un router REST y verifica autenticación, permisos y acceso a recursos. Usa las [convenciones de desarrollo](DEVELOPMENT.md) y añade pruebas de comportamiento.
5. Arranca PostgreSQL, aplica migraciones y ejecuta la API. Las credenciales del Compose de desarrollo coinciden con los valores locales de ejemplo. Ajusta `POSTGRES_PORT` y la URL si 5432 está ocupado.

```text
docker compose up -d --wait db
uv run --no-sync alembic upgrade head
uv run --no-sync python -m app
```

6. Revisa el workflow y los controles de rama. Ejecuta las [pruebas](TESTING.md), ajusta servicios de CI al producto y configura secretos en el entorno de despliegue. Completa la [validación previa](PRODUCTION_CHECKLIST.md) y revisa la [evolución](EVOLUTION.md) y el [mantenimiento](MAINTENANCE.md).

## Perfiles recomendados

Estas combinaciones se configuran con los extras, variables y perfiles Compose existentes.

| Perfil | Úsalo para | Empieza por |
| --- | --- | --- |
| A · REST | SaaS, móvil, administración, MVP y API comercial | Stack mínimo. |
| B · Tiempo real | Chat, colaboración, notificaciones y progreso | SSE unidireccional o WebSocket bidireccional. Redis Pub/Sub cuando varias instancias compartan eventos. La memoria de una réplica se pierde al reiniciar. |
| C · GraphQL | Dashboards y clientes con distintas selecciones sobre relaciones | Strawberry con paginación y límites. Si las formas de respuesta son estables, mantén REST. |
| D · Servicios | Comunicación interna entre procesos Python, Go o Java | gRPC y Protobuf. Una llamada directa sigue siendo la forma más simple de colaborar dentro del mismo proceso. |
| E · Datos e IA | ML, automatización, finanzas y procesamiento | Añade NumPy, Pandas, Polars, scikit-learn o un SDK según el problema, usando `uv add <paquete>` en el producto. Aísla cargas prolongadas cuando lo exijan. |
| F · Empresarial | Auditoría, integración y disponibilidad | Proveedor OIDC, observabilidad y escalado según objetivos. Considera Redis, workers y mensajería durable cuando haya requisitos concretos. El monolito modular puede seguir siendo el despliegue principal. |

## Lista de comprobación

- [ ] Producto, nombre de paquete, repositorio, versión, licencia y propietarios configurados.
- [ ] DB aislada por entorno, migraciones revisadas e identidad probada con 401, 403 y acceso válido.
- [ ] Extras y servicios seleccionados según requisitos. Primera ruta, permisos y reglas probados.
- [ ] CI, secretos, logs, backups, restauración, readiness y rollback revisados.

Edita normalmente `pyproject.toml` mediante uv, `.env.example`, `app/modules/`, los puntos de composición, migraciones, tests y documentación. Revisa impacto antes de tocar `core/security.py`, middleware o contratos compartidos. `uv.lock` y los stubs Protobuf se mantienen con sus comandos de generación.

El bootstrap registra el punto de partida en `template-origin.json`. Incluye la versión de plantilla, el commit si existe, si la fuente tenía cambios, el perfil inicial, los pines de Python y uv y el hash del lock inicial. El producto adopta mejoras desde su propio historial.
