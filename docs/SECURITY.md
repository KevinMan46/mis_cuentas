# Seguridad e identidad

Keycloak es opcional. La verificación de identidad y autorización es obligatoria para recursos protegidos. La plantilla usa OIDC como Resource Server y delega autenticación, sesiones y contraseñas al proveedor. Usa un proveedor que emita el access token que admite el backend.

| Concepto | Cómo se usa |
| --- | --- |
| Usuario autenticado | Persona que demostró identidad al proveedor. Puede tener permisos distintos según el contexto. |
| Identidad del proveedor | El token prueba un `sub` dentro del `iss` configurado. Usa esa identidad estable. Cambiar de issuer exige plan para reasociar propietarios. |
| Perfil de negocio | Datos del producto, como preferencias o pertenencia a una organización. El módulo los controla. |
| Rol y permiso | El proveedor emite roles; `OIDC_ROLE_PERMISSIONS` los traduce a acciones concretas. |
| Propiedad | Relación entre identidad y recurso. Compruébala en SQL o en la política del módulo además del permiso. `tasks` oculta recursos ajenos con 404. |
| Cuenta de servicio | Identidad máquina con permisos limitados, secretos rotados y flujo Client Credentials. |

## Proveedor local y externo

El perfil `ledger` de Mis Cuentas usa un administrador local. Su excepción pública es `POST /api/v1/auth/login`, con un límite de diez solicitudes por minuto por IP y proceso. La CLI provisiona la cuenta, PostgreSQL guarda el hash Argon2id de la contraseña y el token de sesión dura una hora. El cierre de sesión y el restablecimiento de contraseña revocan sesiones. [Configuración y uso](MIS_CUENTAS.md)

En local, el [inicio rápido](../README.md) levanta Keycloak con el realm `template` y usa Client Credentials de `template-machine`. Para el cliente público `template-web`, crea un usuario en el realm, asigna un rol y usa Authorization Code con PKCE S256, `state` y una redirect URI registrada. Canjea con el `code_verifier` original mediante una librería OAuth. Guarda credenciales máquina fuera del navegador y emplea identidades dedicadas en pruebas.

Con un proveedor externo, configura `OIDC_ISSUER` exactamente como `iss`, `OIDC_AUDIENCE` como el recurso y `OIDC_ROLE_PERMISSIONS` como JSON, por ejemplo `{"inventory-reader":["inventory:read"]}`. El verificador lee roles en `realm_access.roles` o `roles` si no hay objeto `realm_access`. Comprueba que tu proveedor emita estos claims. El token admite **RS256**, `kid` y un claim **`typ` en el payload** conforme a `OIDC_TOKEN_TYPE` (por defecto `Bearer`). Una cabecera JWT `typ` por sí sola es insuficiente. La aplicación usa discovery y JWKS. Usa `OIDC_JWKS_URL` cuando necesites una ruta distinta y confiable, como la dirección interna del proveedor en Compose.

Se validan firma y clave, issuer, audiencia, expiración, `iat`, `nbf` cuando existe, tipo y sujeto. Las claves se guardan cinco minutos y la recarga por `kid` desconocido se limita a una cada diez segundos. Configura solapamiento al rotar claves. Conserva comprobación real al depurar. Si un producto requiere autenticación propia, evalúa responsabilidad por credenciales, recuperación, MFA, auditoría y cumplimiento antes de diseñarla.

## Aplicación por transporte

- **REST.** Usa la dependencia de autenticación, pasa `Principal` al servicio y verifica 401, 403, acceso permitido y acceso cruzado.
- **GraphQL.** Conserva consulta acotada y autorización en los resolvers y servicios. Comprueba introspección, profundidad y consumo de páginas.
- **gRPC.** Envía `authorization` como metadata y propaga deadlines. Usa TLS fuera de local/testing y mTLS cuando aplique. Conserva autorización en las operaciones.
- **WebSocket y SSE.** Valida Origin del navegador para WebSocket, usa autenticación en el primer mensaje de WS o cabecera para SSE y acota sesiones a vigencia de la credencial. Verifica dueño de los eventos y reconexión.

## Entornos

Inyecta `APP_ENV=production` explícitamente en el despliegue, con `DOCS_ENABLED=false`, hosts explícitos y un proveedor HTTPS. El proceso exige un entorno explícito. Compose declara `local`. En ejecución directa, usa `.env.example` para desarrollo o variables del manifiesto para producción. Staging y producción rechazan credenciales de base de ejemplo, docs públicas y hosts sin restricción. Conserva `APP_DEBUG=false`, `GRAPHQL_IDE=false` y `GRAPHQL_INTROSPECTION=false`. Usa el proxy para TLS y límites de tráfico y añade protección CSRF si el producto introduce autenticación por cookies.

Los logs incluyen IDs de correlación, estado y latencia. Conserva tokens, cabeceras sensibles, cuerpos y secretos fuera de los logs. [Validación previa a producción](PRODUCTION_CHECKLIST.md)

## Controles reforzados

Las rutas FastAPI HTTP requieren autenticación por defecto. El inventario central permite GET en `/health/live` y `/health/ready`. Swagger, ReDoc y OpenAPI dependen de `DOCS_ENABLED` y están deshabilitados en staging/producción. `GET /graphql` solo queda público para el IDE expresamente habilitado en un entorno local o de pruebas. Montajes ASGI y rutas especiales requieren revisión independiente. Los permisos siguen en los servicios de negocio. El ejemplo usa un solo issuer y vincula propiedad por sub. En un producto multi-tenant, vincula identidad mediante issuer y subject, deriva el tenant desde la membresía y filtra todas las consultas y eventos por tenant. Considera RLS como defensa adicional.

Discovery acepta JWKS del mismo origen. Para otros orígenes fija `OIDC_JWKS_URL` de forma explícita. Las solicitudes de identidad desactivan proxies de entorno y redirecciones, tienen timeout, límite de 64 KiB y hasta 32 claves. El verificador requiere tokens RS256 con claves RSA de 2048 a 8192 bits y fechas enteras, rechaza campos JSON ambiguos y limita la vigencia aceptada a una hora por defecto. Si la caché agota su vigencia y el proveedor falla, rechaza tokens que no puedan verificarse. Para invalidación inmediata, usa mecanismos del proveedor y coordina reinicios o drenaje de streams según exposición.

Staging y producción requieren credenciales SQL explícitas de un rol de ejecución, `sslmode=verify-full` y hosts concretos. Para Redis habilitado, usa `rediss://`, usuario ACL y un canal propio por entorno. Protege sus credenciales fuera de la configuración versionada. Las URLs no aparecen en repr y los errores de Pydantic ocultan valores de entrada en la salida textual. Evita serializar el objeto de settings o publicar `ValidationError.errors()` para fallos de configuración.

Usa `config/postgres/runtime-privileges.sql` como punto de partida en una base dedicada ya migrada. Mantén roles separados para administración, migraciones y runtime. Da lectura separada cuando haga falta y conserva `alembic_version` fuera de privilegios de runtime. Configura certificados, backups cifrados y restauración periódica. Las sesiones aplican límites a consultas, bloqueos y tiempo inactivo en transacción.

[Guías, modelo y evidencias](security/README.md)
