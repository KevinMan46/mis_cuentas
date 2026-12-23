# ADR 0002. Persistencia de Mis Cuentas

La persistencia fue sustituida por el [ADR 0004](0004-ledger-postgresql.md). La decisión de identidad de esta revisión fue sustituida por el [ADR 0003](0003-ledger-local-auth.md).

Mis Cuentas usa MariaDB 11.8 para continuar con el esquema de Laravel y sus registros. Mantiene REST, SQLAlchemy asíncrono, Alembic y OIDC en el monolito modular. El perfil se selecciona por el driver de `DATABASE_URL`. PostgreSQL sigue disponible para el ejemplo del template.

El módulo `ledger` controla clientes, cuentas y movimientos. El saldo se calcula en las consultas SQL con decimales exactos, lo que evita sincronizar un saldo almacenado cuando se corrige o elimina un movimiento. Keycloak entrega el permiso administrativo global. El libro se opera con una sola moneda.

Migrar las tablas a PostgreSQL exigiría mover datos y verificar tipos y claves. Reutilizar las tablas de identidad de Laravel exigiría incorporar credenciales y sesiones de otra aplicación. La elección incorpora el extra `mariadb`, una revisión Alembic separada y pruebas de integración en MariaDB. La revisión de adopción valida el esquema existente y la recuperación se hace mediante el respaldo de la base.
