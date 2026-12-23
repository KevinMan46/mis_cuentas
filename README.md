# Mis Cuentas

Backend REST para registrar el dinero que te encargan familiares y amigos. Un saldo negativo indica cuánto les debes y uno positivo indica cuánto te deben. La aplicación usa PostgreSQL con psycopg 3 y un usuario administrador gestionado directamente por el backend. [Instalación y endpoints de Mis Cuentas](docs/MIS_CUENTAS.md)

El perfil predeterminado es `ledger`. Sigue la [guía de PostgreSQL local y Supabase](docs/SUPABASE_SETUP.md) para configurar las conexiones, crear el esquema privado y dar de alta al administrador. Si ya tienes un archivo `.env`, conserva una copia privada y sustituye manualmente la configuración antigua.

Para publicar la API en un proyecto independiente de Angular, sigue la [guía de Vercel Hobby](docs/VERCEL_DEPLOYMENT.md). Consulta el [estado de las verificaciones](docs/VERCEL_READINESS.md) antes del primer despliegue.

## Plantilla con APP_PROFILE=tasks

Base para APIs y servicios Python. Empieza con REST, PostgreSQL y seguridad OIDC. El código se organiza por funcionalidad en un monolito modular evolutivo. El módulo de tareas sirve de ejemplo de autorización, persistencia y pruebas. Usa otros transportes cuando el producto los necesite.

## Inicio rápido del ejemplo tasks

Necesitas Docker con Compose y conocimientos básicos de HTTP y SQL. Para trabajar fuera del contenedor instala [uv](https://docs.astral.sh/uv/getting-started/installation/). Desde la raíz, el mismo comando funciona en PowerShell, Linux y macOS.

```text
docker compose --profile identity up --build -d --wait
```

Abre [Swagger](http://localhost:8000/docs) y comprueba [readiness](http://localhost:8000/health/ready). El perfil `identity` inicia Keycloak para desarrollo. Espera a que el endpoint de token responda. Usa estas credenciales de ejemplo únicamente en local.

**PowerShell**

```powershell
$token = (Invoke-RestMethod 'http://localhost:8080/realms/template/protocol/openid-connect/token' -Method Post -Body @{grant_type='client_credentials';client_id='template-machine';client_secret='local-machine-only'}).access_token
Invoke-RestMethod 'http://localhost:8000/api/v1/tasks' -Method Post -Headers @{Authorization="Bearer $token"} -ContentType 'application/json' -Body '{"title":"Primera tarea"}'
```

**Linux y macOS**

```bash
TOKEN=$(curl -fsS --data 'grant_type=client_credentials&client_id=template-machine&client_secret=local-machine-only' http://localhost:8080/realms/template/protocol/openid-connect/token | docker compose exec -T backend python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
curl -fsS http://localhost:8000/api/v1/tasks -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"title":"Primera tarea"}'
```

## Desarrollo

```text
uv sync --locked
uv run --no-sync python -m pytest -m "not integration and not ledger_integration"
```

Para ejecutar la API desde el entorno local, inicia la base, copia `.env.example` a `.env` para declarar `APP_ENV=local` y ejecuta `uv run --no-sync alembic upgrade head` y `uv run --no-sync python -m app`. Levanta PostgreSQL con `docker compose up -d db` y evita ocupar el mismo puerto con el backend en Docker. [Desarrollo cotidiano](docs/DEVELOPMENT.md) · [Suite completa](docs/TESTING.md)

## Empezar un producto

```text
uv run --no-sync python scripts/bootstrap.py ../inventory-api --name inventory-api --product "Inventory API" --description "Gestión de inventario" --without-example
```

Añade `--dry-run` para revisar la operación. El destino debe ser nuevo y estar fuera del repositorio de origen.

- [Manual de la plantilla](docs/TEMPLATE_USAGE.md) para inicializar un producto y preparar su despliegue.
- [Catálogo de capacidades](docs/CAPABILITIES.md) para elegir e instalar extras.
- [AGENTS.md](AGENTS.md) y [trabajo con IA](docs/AI_WORKFLOW.md) para cambios asistidos.
- [Índice de documentación](docs/README.md) para arquitectura, seguridad, mantenimiento y guías por protocolo.
