# Actualizaciones, migraciones y recuperación

## Inspeccionar y preparar

Registra versión de origen, objetivo, notas oficiales, cambios incompatibles, APIs retiradas, dependencias asociadas, riesgos y criterios de aceptación. Preserva la revisión y los artefactos de origen. Ejecuta la suite estable antes de abrir un candidato y usa un checkout descartable. Con historial Git puedes abrirlo con `git worktree add --detach ../backend-candidate HEAD`. La revisión debe incluir los cambios que se quieran comprobar.

En PowerShell y Bash, desde el candidato:

```sh
uv lock --check
uv tree --locked --outdated --depth 1 --all-groups
uv tree --locked --invert --package fastapi
uv lock --upgrade-package "fastapi==0.165.2"
git diff -- pyproject.toml uv.lock
uv sync --locked
uv run --no-sync python -m pytest -m "not integration"
uv sync --locked --all-extras --all-groups
uv run --no-sync python scripts/check_versions.py --inventory
uv run --no-sync pip-audit --local
```

Repite `--upgrade-package` para paquetes relacionados cuando las restricciones o release notes lo requieran. Si uv no resuelve, comprueba marcadores, soporte del intérprete y restricciones requeridas por los consumidores antes de editar el manifiesto y ejecutar `uv lock`. `uv tree --locked --invert --package fastapi` muestra consumidores del paquete resuelto. Si el intérprete cambia, usa un entorno nuevo y conserva el de origen.

## Cambiar el intérprete o las herramientas

Usa `uv python list`, `uv python install VERSION` y `uv python pin VERSION` en el checkout candidato. Alinea `requires-python` con el rango que puedas probar y regenera con `uv lock`. Ajusta el target Ruff y el de mypy si se fija explícitamente. Para promover al stack soportado, actualiza el tag y digest del Dockerfile. CI lee `.python-version`. Para actualizar uv, coordina su binario local, imagen, pines Actions y revisión del lockfile.

Comprueba compatibilidad de stdlib, event loop de Windows, wheels y extensiones nativas de grpcio, Psycopg, greenlet, cryptography y pydantic-core. Ejecuta la misma matriz de integración en Windows y Linux. El workflow candidato permite aislar un intérprete exacto del Dockerfile estable. Una imagen del candidato de intérprete requiere su propio tag y digest.

## Frameworks y contratos

Valida primero el perfil mínimo y después las capacidades afectadas sobre PostgreSQL y, cuando se use, Redis. En FastAPI, revisa routing, dependencias globales, lifespan, middleware y TestClient. En Pydantic, comprueba validadores y formatos de JSON. En SQLAlchemy y Alembic, prueba transacciones, esquema y consultas. En Strawberry, ejecuta las operaciones de clientes y controles de seguridad. En gRPC, regenera con `uv run --no-sync python scripts/generate_proto.py` y revisa el diff junto con los descriptores y TLS. En OpenTelemetry, compara exportación y etiquetas. Para Redis, prueba Pub/Sub durante reconexión y coexistencia. Inspecciona Docker y Actions con sus fuentes oficiales y conserva permisos mínimos, digests y checksums.

Una eventual sustitución de FastAPI empieza por inventariar rutas, middleware y flujos OIDC. Reimplementa esos adaptadores sobre los servicios existentes, ejecuta las mismas pruebas de consumidores y transfiere tráfico por contrato al validar identidad, transacciones y rendimiento. Mantén los nombres, formatos y códigos acordados durante la transición.

## Comparación y promoción

Aplica `uv run --no-sync alembic upgrade head` y `uv run --no-sync alembic check` sobre una base de pruebas. Ejecuta `uv run --no-sync python scripts/check.py`, `uv run --no-sync python scripts/check_derived.py`, los controles de seguridad y los builds afectados. Se puede ensayar downgrade en una base aislada y descartable. Completa la aprobación técnica de cambios mayores o de datos y registra evidencia en la matriz.

Cuando haya un objetivo de rendimiento, usa el mismo host, imagen base, datos, concurrencia, duración, calentamiento y carga para comparar ambos artefactos. Guía la comparación por los SLO del producto y usa el escenario de Locust de [pruebas](TESTING.md) si representa ese tráfico. Registra p50/p95/p99, throughput, errores, CPU, RAM, conexiones, arranque, tamaño con `docker image inspect` y planes SQL con `EXPLAIN (ANALYZE, BUFFERS)` solo sobre consultas representativas y datos de ensayo. Repite las mediciones y conserva los informes antes de aprobar.

## PostgreSQL y datos

- **Parche del motor.** Lee las notas de la versión, prueba el driver, extensiones, configuración, backups y consultas, y ejecuta un ensayo de reinicio o failover con la rama actual.
- **Versión mayor.** Crea una instancia y volumen separados. Ensaya dump y restore, o `pg_upgrade --check` y luego `pg_upgrade` con ambos binarios y extensiones compatibles. Para nube, ensaya un clon y el mecanismo del proveedor. Considera replicación lógica para acortar el corte y valida secuencias, DDL y latencia de réplica. [Política del motor](https://www.postgresql.org/support/versioning/)
- **Esquema y datos.** Revisa Alembic por separado. Mide bloqueos, verifica el volumen de filas y valida restricciones. Usa lotes reanudables para backfills y ensaya restauración según RPO/RTO.

Ejemplo aislado en PowerShell o Bash con el servicio `db` y una base descartable `template_restore` nueva:

```sh
docker compose -p template-evolution-lab up -d --wait db
docker compose -p template-evolution-lab exec -T db createdb -U template template_restore
docker compose -p template-evolution-lab exec -T db pg_dump -U template -Fc -f /tmp/template.dump template
docker compose -p template-evolution-lab exec -T db pg_restore -U template -d template_restore --exit-on-error /tmp/template.dump
docker compose -p template-evolution-lab exec -T db psql -U template -d template_restore -c "SELECT * FROM alembic_version"
```

En producción restaura primero en un destino separado. Comprueba filas, permisos, extensiones, restricciones, checksums y transacciones de negocio. Conserva backup y WAL según política, protege el dump y documenta dependencias globales como roles y permisos. Al cortar el tráfico, identifica las escrituras que ocurran en el destino nuevo.

## Expand and Contract

1. Agrega la columna, tabla, campo o variable nueva sin retirar la anterior.
2. Despliega código capaz de operar con ambas representaciones.
3. Rellena datos en lotes idempotentes cuando corresponda. Si hay escrituras en dos representaciones, conserva atomicidad o reconciliación explícita.
4. Comprueba integridad, telemetría de consumidores y convivencia de versiones.
5. Retira lo antiguo cuando se cumpla la ventana de deprecación y todos los consumidores hayan migrado.

En REST, conserva operaciones y propiedades existentes y usa una versión nueva para cambios incompatibles. En GraphQL, aplica deprecación a campos y conserva operaciones de clientes. En Protobuf, conserva tipos, presencia y números y reserva números y nombres retirados. Los eventos, SSE y WebSocket comparten un periodo de convivencia de lectores si cambia el payload. Para configuración, acepta temporalmente ambos nombres con precedencia documentada. [Contratos](../contracts/README.md)

## Identidad y rollback

Ensaya Keycloak u otro proveedor OIDC sobre una copia aislada. Revisa migraciones de base, issuer, audience, TTL, roles, permisos, propiedad, rotación JWKS y certificados TLS. Prueba tokens rechazados, firma incorrecta, algoritmo no admitido, usuario ajeno, errores de discovery y expiración. Para PyJWT o cryptography, comprueba las ruedas y versiones de OpenSSL. Conserva temporalmente claves anteriores mientras las firmas válidas deban verificarse y aplica la política de compromiso cuando corresponda. [Guía Keycloak](https://www.keycloak.org/docs/latest/upgrading/index.html) · [Seguridad del proyecto](SECURITY.md)

Para revertir código, usa el commit, lock, intérprete, imagen por digest y configuración anteriores. En el checkout de recuperación ejecuta `uv sync --locked`, comprueba inventario, arranque y migración de origen si procede. Verifica que la aplicación anterior entiende el esquema y contratos desplegados. Si se retiraron columnas o se escribieron datos incompatibles, la recuperación exige restauración en otro destino con reconciliación de cambios o un roll-forward corregido. Registra la pérdida aceptable, el procedimiento de corte y el último punto de recuperación antes de desplegar.
