# ADR 0004. PostgreSQL para Mis Cuentas

Decisión aceptada. Sustituye la persistencia del ADR 0002 y conserva la identidad local del ADR 0003. El perfil predeterminado `ledger` comparte SQLAlchemy asíncrono y psycopg 3 con `tasks`. Cada uno mantiene sus rutas, autenticación, metadatos e historial de Alembic.

El esquema privado evita publicar datos financieros en la Data API y permite dar permisos por tabla. La API usa una cuenta distinta de la de migraciones. Un bloqueo transaccional común al login y al cambio de contraseña evita emitir sesiones con la contraseña anterior sin conceder UPDATE en la tabla del administrador.

Las conexiones persistentes usan un pool acotado. Transaction Pooler usa NullPool y desactiva preparación automática. Abrir conexiones y aplicar límites por transacción añade latencia. Medirla antes de desplegar. El límite de login sigue siendo local a cada proceso.

La revisión pg_ledger_0001 parte de cero. Solo se importarán datos de negocio tras verificar rangos y secuencias. Conservar la versión anterior para recuperación. El downgrade elimina las cinco tablas y no recupera datos. [Operación](../SUPABASE_SETUP.md)
