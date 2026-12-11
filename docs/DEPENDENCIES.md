# Dependencias y ciclo de vida

Genera el inventario de la revisión que estás evaluando, en PowerShell o Bash:

```sh
uv sync --locked
uv run --no-sync python scripts/check_versions.py --inventory
uv tree --locked --all-groups --universal
uv tree --locked --outdated --depth 1 --all-groups
uv tree --locked --invert --package starlette
```

`pyproject.toml` declara restricciones y perfiles. `uv.lock` registra resoluciones, variantes y hashes. `.python-version`, el Dockerfile y Compose fijan intérprete, gestor e infraestructura. El inventario incluye dependencias directas, transitivas, extras y herramientas. Consulta la [matriz](COMPATIBILITY.md) para saber qué combinaciones se probaron. Una versión publicada o aceptada por el resolver todavía requiere validación.

## Política y puntos de revisión

Fuentes revisadas el 6 de diciembre de 2026 para el piloto y las fechas de soporte publicadas. Para los componentes sin calendario registrado, consulta sus releases y avisos en cada revisión. El soporte del proyecto corresponde a la combinación publicada en la matriz.

| Componentes | Estado y política de actualización | Fuente oficial |
| --- | --- | --- |
| CPython | Serie 3.15 en fase de corrección de errores. Fin previsto en octubre de 2031. Antes de promocionar una serie, revisa asyncio, stdlib, análisis estático y ruedas nativas en Windows y Linux. | [Calendario](https://devguide.python.org/versions/) |
| uv | Versión fijada para desarrollo, CI y build. Revisa formato del lock, selección de intérprete y sincronización reproducible. | [Releases](https://github.com/astral-sh/uv/releases) |
| FastAPI, Starlette, Uvicorn, HTTPX, HTTPX2 | Revisa restricciones y notas de ASGI, servidor, transporte y TestClient. HTTPX se usa en OIDC y HTTPX2 en las pruebas de Starlette. Valida seguridad, OpenAPI, middleware y streams. | [FastAPI](https://fastapi.tiangolo.com/release-notes/) · [Starlette](https://www.starlette.io/release-notes/) · [Uvicorn](https://www.uvicorn.org/release-notes/) · [HTTPX](https://pypi.org/project/httpx/) · [HTTPX2](https://pypi.org/project/httpx2/) |
| Pydantic y Pydantic Settings | Conserva contratos, alias, validación, campos omitidos y serialización. Revisa `pydantic-core` para ruedas por plataforma. | [Pydantic](https://docs.pydantic.dev/latest/changelog/) · [Settings](https://pypi.org/project/pydantic-settings/) |
| SQLAlchemy, Alembic, Psycopg | Verifica autogeneración, migraciones, transacciones, bloqueos y pool. Revisa `greenlet`, `psycopg-binary` y SelectorEventLoop en Windows. | [SQLAlchemy](https://docs.sqlalchemy.org/) · [Alembic](https://alembic.sqlalchemy.org/) · [Psycopg](https://www.psycopg.org/psycopg3/docs/) |
| PostgreSQL | La rama 18 recibe parches hasta el 14 de noviembre de 2030 según el calendario del proveedor. Un cambio mayor requiere ensayo de datos y drivers. | [Soporte](https://www.postgresql.org/support/versioning/) |
| PyJWT, cryptography, Keycloak y OIDC | Revisa advisories, OpenSSL, certificados y rotación. Keycloak Compose es identidad de desarrollo. Los proveedores de producción siguen su propia política. | [PyJWT](https://pyjwt.readthedocs.io/en/stable/changelog.html) · [cryptography](https://cryptography.io/en/latest/changelog/) · [Keycloak](https://www.keycloak.org/docs/latest/upgrading/index.html) |
| Strawberry y graphql-core | Revisa resolver, esquema y validación. Valida consultas de clientes, límites y permisos. | [Strawberry](https://github.com/strawberry-graphql/strawberry/releases) · [graphql-core](https://pypi.org/project/graphql-core/) |
| grpcio, grpcio-tools, grpcio-health-checking y Protobuf | La serie gRPC se mantiene alineada según el manifiesto. Verifica compatibilidad del runtime Protobuf con protoc, genera stubs, ejecuta pruebas de descriptor, TLS y salud. | [gRPC](https://github.com/grpc/grpc/releases) · [Protobuf](https://protobuf.dev/support/cross-version-runtime-guarantee/) |
| Redis y redis-py, WebSockets | Valida Pub/Sub y reconexión, incluyendo aislamiento y framing SSE/WS. WebSockets permanece en el rango verificado con Uvicorn. | [Redis](https://redis.io/docs/latest/) · [redis-py](https://github.com/redis/redis-py/releases) · [WebSockets](https://websockets.readthedocs.io/en/stable/project/changelog.html) |
| OpenTelemetry SDK, exportadores y Collector | Comprueba la resolución del SDK, API, convenciones y exporter. Prueba recepción de trazas y métricas con el Collector seleccionado. | [Python](https://github.com/open-telemetry/opentelemetry-python/releases) · [Collector](https://github.com/open-telemetry/opentelemetry-collector/releases) |
| Ruff, mypy, pytest y plugins, pip-audit, packaging y Locust | Grupos de verificación, inventario y carga. Valida targets del intérprete, plugin asyncio, cobertura y precisión de informes. | [Ruff](https://docs.astral.sh/ruff/) · [mypy](https://mypy.readthedocs.io/en/stable/) · [pytest](https://docs.pytest.org/) · [pip-audit](https://github.com/pypa/pip-audit) · [packaging](https://packaging.pypa.io/) · [Locust](https://docs.locust.io/) |
| Imágenes OCI, Actions y escáneres | Comprueba base y digest por plataforma. Los escáneres tienen versión y checksum explícitos. Antes de cambiar preserva severidad, permisos y evidencia. | [Docker Official Images](https://docs.docker.com/docker-hub/image-library/official-images/) · [Cadena de suministro](security/SUPPLY_CHAIN.md) |

## Dependabot

`uv`, Docker, Docker Compose y GitHub Actions se revisan semanalmente. Los parches web y de datos, la serie gRPC, la telemetría y las herramientas tienen grupos acotados. Los demás paquetes, incluidos extras independientes, conservan actualizaciones individuales. Revisa cada cambio mayor de un componente crítico. Mantén activadas las alertas y actualizaciones de seguridad en GitHub, con prioridad sobre el calendario semanal. Conserva los PR de seguridad independientes y revisa el lock y el gate de contenedores. Las alertas, los PR y el programa dependen de la configuración del repositorio remoto. La tabla oficial documenta uv v0.11 para Dependabot. La escritura del lock actual con el servicio hospedado queda pendiente de comprobar. [Opciones oficiales](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference)

Revisa juntos los pines que deban coincidir entre Docker, Compose y workflows. Las descargas por checksum dentro de comandos shell requieren revisión propia. Dependabot y la validación semanal cubren el flujo actual. Para evaluar otro actualizador registra primero una carencia concreta. [Ecosistemas soportados](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories)
