# ADR 0001 · Monolito modular y PostgreSQL

**Estado** · Aceptado

Mantener las funcionalidades en el mismo repositorio y agrupar cada una en `app/modules`. Los transportes invocan servicios compartidos y los servicios controlan transacciones. FastAPI y uv reducen la configuración inicial y PostgreSQL con SQLAlchemy ofrece transacciones, consultas tipadas y migraciones con Alembic.

El despliegue inicial es simple. La extracción futura exigirá contratos versionados, pruebas entre servicios y una estrategia para separar los datos.
