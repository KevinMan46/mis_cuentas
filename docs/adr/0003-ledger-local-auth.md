# ADR 0003. Identidad local de Mis Cuentas

El administrador de Mis Cuentas pertenece al backend Python y se crea por CLI. El login REST recibe JSON y devuelve un token de sesión opaco de una hora. PostgreSQL guarda la contraseña con Argon2id y un hash SHA-256 por token de sesión. Cerrar sesión revoca el token actual. Restablecer la contraseña revoca todas las sesiones.

Keycloak habría aportado MFA, federación y gestión de múltiples usuarios, con otro servicio que desplegar y configurar. Un usuario local cubre el alcance actual. Se mantiene la validación OIDC para el perfil `tasks` de la plantilla. El perfil `ledger` valida sus propias sesiones y usa el mismo control de permisos para los recursos del registro.

La revisión Alembic agrega dos tablas independientes. Los datos de clientes y las tablas de Laravel quedan disponibles durante la transición. El administrador se provisiona con una nueva contraseña y el operador puede revertir el código y la revisión si decide volver al perfil previo. Revertir la revisión elimina las credenciales y sesiones locales.
