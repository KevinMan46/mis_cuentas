# Diagnóstico

- **PostgreSQL o readiness 503.** Comprueba el puerto, credenciales, salud de Compose y `uv run alembic current`. En Windows usa `uv run python -m app`; elige el event loop que admite Psycopg.
- **401.** Confirma el issuer exacto, la audiencia, el tipo y la vigencia del access token. Usa un JWKS accesible desde el proceso y evita confundir tokens de ID y access tokens.
- **403 o 404 en tareas.** Revisa el rol y verifica que el token pertenezca al propietario. Una tarea ajena devuelve 404.
- **Un extra no está disponible.** Ejecuta `uv sync --locked --extra <nombre>` y habilita su flag. En Compose ajusta `INSTALL_EXTRAS`, habilita el flag, activa el perfil de infraestructura si corresponde y reconstruye.
- **No llegan eventos entre procesos.** Comprueba que ambos procesos comparten Redis y el mismo canal. Para pérdida de eventos, vuelve a consultar la API.
- **Formato o Protobuf no coinciden en CI.** Usa `uv run ruff format .` y `uv run --group codegen python scripts/generate_proto.py`.
