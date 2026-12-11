# Matriz de compatibilidad

Consulta el inventario de la revisión para reproducir los valores exactos, restricciones, variantes y hashes. Esta tabla registra combinaciones probadas y candidatos concretos. El rango de resolución de `pyproject.toml` orienta a uv. La compatibilidad comprobada corresponde a las versiones y plataformas de esta matriz. [Inventario y ciclo de vida](DEPENDENCIES.md)

| Capa | Línea estable | Candidato y verificación |
| --- | --- | --- |
| Python, uv y plataforma | CPython 3.15.2, uv 0.13.10. Windows x86-64 y contenedor Linux amd64. `requires-python` limita a la serie 3.15. | La selección exacta del workflow admite versiones candidatas. Series distintas, ejecutores alojados, macOS y ARM64 quedan pendientes de verificación. |
| FastAPI y Starlette | FastAPI 0.165.0, Starlette 1.10.0. Perfil REST y adaptadores opcionales. | FastAPI 0.165.2 en copia aislada. Starlette queda en 1.10.0. Se verifican OpenAPI, REST autenticado y middleware. |
| Pydantic y Settings | Pydantic 2.14.4 y Settings 2.16.3. | Mismos pines. Pruebas de validación, variables y serialización. |
| SQLAlchemy, Alembic, Psycopg y PostgreSQL | 2.1.9, 1.20.1, 3.3.9 y 18.7 Alpine. | Mismos pines en el piloto. PostgreSQL 19 requiere ensayo de actualización mayor y datos. |
| MariaDB y asyncmy | MariaDB 11.8.2 y asyncmy 0.2.18 verificados en Windows x86-64 con CPython 3.15.2. | La suite de Mis Cuentas cubre REST, saldos y concurrencia. La adopción se verificó sobre una copia de esquema Laravel simulada. [Operación](MIS_CUENTAS.md) |
| Redis y cliente Python | Redis 8.12.0 Alpine y redis-py 8.2.0. | Mismos pines. Pub/Sub y SSE en la suite de integración. |
| Keycloak | 26.8.2 en el entorno local de identidad. | Mismo pin. Los proveedores externos se validan en el entorno del producto. |
| Strawberry y graphql-core | 0.341.3 y 3.3.2. | Mismos pines. Consultas, mutaciones y permisos en integración. |
| gRPC y Protobuf | grpcio, tools y health-checking 1.86.0. Protobuf 7.36.2. | Mismos pines. Contrato binario, regeneración, health, permisos y TLS. |
| OpenTelemetry | SDK y OTLP/HTTP 1.45.2, Collector 0.166.0 en Compose. | Mismos pines. El piloto verifica exportación hacia un receptor HTTP de prueba. |

## Candidatos y promoción

`Candidate compatibility` funciona bajo demanda y semanalmente. En el horario semanal prueba actualizaciones dirigidas de FastAPI y Starlette. Usa los campos `packages` o `python` para otros ensayos aislados. El piloto del 9 de diciembre de 2026 pasó 57 pruebas en Windows x86-64 y 57 en Linux amd64. [Resultados del piloto](UPGRADE_VALIDATION.md) Las actualizaciones mayores que requieren editar restricciones se preparan en una rama de evaluación. El workflow publica inventarios, diff y resultados. Los gates del workflow estable siguen siendo obligatorios. [Procedimiento de promoción](UPGRADING.md)
