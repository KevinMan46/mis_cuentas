# Validación de la consolidación

Validación local del 30 de noviembre de 2026 en Windows con Python 3.15.2, uv 0.13.10 y contenedores Linux. El checkout de partida tenía el monolito modular y los transportes de ejemplo, con Git inicializado y sin commits. Se conservó el stack y el lockfile del repositorio fuente.

## Hallazgos y cambios

- La suite básica fallaba al importar gRPC o iniciar la prueba OTLP sin extras. Ahora gRPC se carga en sus pruebas y OTLP se omite cuando falta el SDK. El job base de CI ejecuta la suite rápida.
- El backend y el migrador compartían etiqueta de imagen. Docker y Compose permiten elegir extras, el migrador tiene etiqueta propia y gRPC instala su extra por defecto. El modo `INSTALL_OPTIONAL=true` sigue disponible.
- Bootstrap conservaba guías con enlaces a páginas retiradas, copiaba archivos locales dentro de carpetas permitidas y el CI derivado levantaba Redis sin que el ejemplo siguiera presente. Ahora preserva las referencias de la plantilla claramente marcadas, filtra artefactos y adapta CI y Makefile. El producto arranca sin extras.
- El README y AGENTS.md recomendaban comandos de instalación completa como punto de partida. El [manual](TEMPLATE_USAGE.md) y el [catálogo](CAPABILITIES.md) describen el mínimo y el flujo para activar cada extra.

## Proyecto piloto

Se generó una API de inventario temporal fuera de la plantilla con `--without-example`. Se creó un módulo con categorías, productos y movimientos, rutas REST, roles de lectura y escritura y reglas transaccionales para impedir stock negativo. Se aplicaron la revisión base y la revisión con tablas propias. `alembic check` confirmó alineación con modelos.

El piloto pasó **16 pruebas** y omitió la prueba OTLP, que requiere el extra. La prueba de negocio usó tokens RSA firmados, discovery/JWKS de prueba y PostgreSQL real. Comprobó 401, 403, 201, duplicados, movimientos válidos y rechazo de stock negativo. El restore local recuperó stock 5 y dos movimientos, cuya suma también fue 5. La imagen Docker arrancó con usuario 10001, readiness 200 y 401 en una ruta protegida sin credenciales. OpenAPI mostró inventario y no mostró rutas de tareas.

La instalación mínima expuso el problema de importación de tests opcionales. También hizo visible la diferencia entre una copia con README de arranque y un producto con su propio mapa de permisos y registro Alembic. Los cambios de código del piloto permanecen en el directorio temporal.

## Capacidades y calidad

| Combinación | Comprobación local |
| --- | --- |
| Base | Arranque, readiness con PostgreSQL, ausencia de extras y controles REST. Suite rápida: 18 aprobadas, 1 omitida por OTLP, 6 fuera del filtro. |
| REST + GraphQL | Extra aislado, montaje de GraphQL y rechazo de consulta protegida sin credenciales. |
| REST + gRPC | Extra aislado, tres pruebas de RPC, TLS y mTLS. La imagen de Compose importa gRPC sin extras ajenos. |
| REST + WebSocket | Extra aislado, rechazo de Origin inesperado. WebSocket real autenticado y reconexión en Compose. |
| REST + SSE | Flag sin extra, montaje y 401 sin credenciales. SSE real autenticado y reconexión en Compose. |
| REST + Redis | Arranque con Redis real. Si Redis está configurado e inaccesible, el arranque falla. |
| REST + observabilidad | Arranque con SDK aislado y prueba local de exportación de trazas y métricas OTLP. |
| Completa | Instalación con todos los extras, build Docker, **25 pruebas aprobadas con 91,83 %**. Incluye flujos autenticados, persistencia y eventos Redis. |

Pasaron `uv lock --check`, Ruff, formato, mypy, Protobuf, revisión Alembic y auditoría `pip-audit` del entorno local, con cero vulnerabilidades conocidas reportadas. Se ejecutaron localmente los comandos de ambos jobs. Se validó la sintaxis de GitHub Actions con [actionlint 1.7.12](https://github.com/rhysd/actionlint/releases/tag/v1.7.12). El Quick Start emitió un token real de Keycloak y una creación devolvió 201 en PowerShell y Git Bash. No se usó un host macOS.

El límite local conservó la misma cuota ante cambios de `Forwarded` y `X-Forwarded-For`. En un reinicio local con sesiones activas, WebSocket cerró con 1012, SSE se interrumpió, ambos clientes reconectaron y REST recuperó el estado persistido. La prueba se hizo en una réplica local.

## Tamaño y alcance operativo

Medición local por longitud de archivos, con KiB y MiB redondeados. Código en `app` ~74 KiB, pruebas ~32 KiB y documentación ~55 KiB antes de este informe. El entorno local instalado ocupaba ~229 MiB, las cachés de herramientas ~66 MiB y la metadata Git ~26 KiB al inicio. El lock resuelve 116 paquetes para los grupos y plataformas soportados. La imagen base Linux instaló 30 distribuciones, con una medida de `docker image inspect` de ~60,3 MiB. Las variantes con GraphQL y WebSocket y con todos los extras midieron ~61,3 y ~70,5 MiB, respectivamente. Las imágenes de producción excluyen herramientas de pruebas y desarrollo.

Pendientes: ejecución real del workflow en GitHub Actions, validación con ingress y cuotas distribuidas del destino, comportamiento ante reinicios de varias réplicas, rotación real de secretos, RPO/RTO del proveedor y benchmark de carga representativo. Usa la [lista previa a producción](PRODUCTION_CHECKLIST.md) y el [plan de mantenimiento](MAINTENANCE.md).

## Archivos de esta fase

- Operación y entrega: `Dockerfile`, `compose.yaml`, `Makefile`, `.dockerignore`, `.gitignore`, `.env.example`, `.github/workflows/ci.yml` y `scripts/bootstrap.py`.
- Pruebas ajustadas: `tests/integration/test_grpc.py`, `tests/integration/test_grpc_tls.py` y `tests/unit/test_telemetry.py`.
- Navegación, proceso y cambios: `README.md`, `AGENTS.md`, `PLANS.md`, `CHANGELOG.md` y las guías enlazadas en el [índice](README.md).
