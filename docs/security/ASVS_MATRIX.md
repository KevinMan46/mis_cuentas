# Matriz de evidencias ASVS 5.0.0

Objetivo inicial L2 para el backend. IDs y niveles comparados con la [fuente de OWASP](https://asvs.owasp.org/downloads/). La matriz cubre requisitos priorizados para esta revisión. Los demás requisitos hasta L2 permanecen pendientes de evaluar en el producto y su infraestructura. Las descripciones son resúmenes del requisito, con alcance y responsables explícitos.

| ID | Nivel | Requisito resumido | Estado y alcance | Control y evidencia | Riesgo residual / responsable |
| --- | --- | --- | --- | --- | --- |
| V4.1.1 | 1 | Tipo de respuesta coherente | Parcial, aplicación | [HttpGuard](../../app/core/middleware.py) y [tests HTTP](../../tests/security/test_policy.py) | Validar todos los formatos y proxy. Equipo de producto. |
| V4.1.2 | 2 | HTTPS sin redirecciones transparentes de API insegura | Infraestructura | [Validación previa](../PRODUCTION_CHECKLIST.md) | Probar listeners públicos, proxy y red. Plataforma. |
| V4.1.3 | 2 | Cabeceras de intermediarios protegidas | Verificado en backend, pendiente en edge | Uvicorn utiliza peer directo. [Prueba de cuota](../../tests/security/test_policy.py) | Cadena de confianza real. Plataforma. |
| V4.2.1 | 2 | Framing coherente HTTP | Infraestructura | [Validación previa](../PRODUCTION_CHECKLIST.md) | Validar proxy y servidor juntos. Plataforma. |
| V4.3.1 | 2 | Limitar coste GraphQL | Verificado en ejemplo | [Límites y operación](../../app/modules/tasks/graphql.py) y [prueba](../../tests/integration/test_transports.py) | Medir presupuestos y cada resolver nuevo. Producto. |
| V4.3.2 | 2 | Introspección de producción restringida | Verificado en backend | [Configuración](../../app/core/config.py) y [pruebas](../../tests/security/test_policy.py) | Repetir en variantes del producto. Producto. |
| V8.1.1 | 1 | Reglas de autorización definidas | Documentado para ejemplo | [Identidad](../SECURITY.md) | Definir recursos del producto. Producto. |
| V8.1.2 | 2 | Reglas por campo | Parcial | [DTOs de tareas](../../app/modules/tasks/schemas.py) | Clasificar campos según rol y sensibilidad. Producto. |
| V8.2.1 | 1 | Permiso explícito por función | Verificado para tareas | [Servicio](../../app/modules/tasks/service.py), [REST](../../tests/integration/test_transports.py) y [RPC](../../tests/integration/test_grpc.py) | Nuevas funciones y roles requieren pruebas. Producto. |
| V8.2.2 | 1 | Permiso por objeto | Verificado para tareas | [Repositorio](../../app/modules/tasks/repository.py) y [pruebas de transporte](../../tests/integration/test_transports.py) | Separación entre tenants depende del diseño. Producto. |
| V8.2.3 | 2 | Permiso por campo | Parcial | Modelos de entrada y salida separados. [Schemas](../../app/modules/tasks/schemas.py) | Incorporar autorización granular donde haya campos sensibles. Producto. |
| V8.3.1 | 1 | Control en capa confiable | Verificado para tareas | El servicio aplica permisos. [Servicio](../../app/modules/tasks/service.py) | Revisar todo adaptador nuevo. Producto. |
| V9.1.1 | 1 | Firma de tokens | Verificado en backend | [Verificador](../../app/core/security.py) y [pruebas JWT](../../tests/security/test_auth.py) | Proteger clave e issuer reales. Identidad. |
| V9.1.2 | 1 | Lista de algoritmos permitidos | Verificado en backend | RS256 fijado en JWKS/JWT. [Verificador](../../app/core/security.py) | Validar algoritmos de cada proveedor. Identidad. |
| V12.1.1 | 1 | Versiones TLS recomendadas | Infraestructura | TLS/mTLS de gRPC probado. [Pruebas TLS](../../tests/integration/test_grpc_tls.py) | Medir versiones, suites y cadena en proxy y PostgreSQL. Plataforma. |
| V13.1.1 | 2 | Inventario de conexiones salientes | Documentado | [Flujos STRIDE](THREAT_MODEL.md) | Añadir proveedores del producto y política egress. Plataforma. |
| V13.3.1 | 2 | Gestión del ciclo de vida de secretos | Organización e infraestructura | [Política y escaneo](SUPPLY_CHAIN.md) | Implementar vault, revocación y rotación. Plataforma. |
| V13.3.2 | 2 | Acceso a secretos con mínimo privilegio | Organización e infraestructura | [Guía](SUPPLY_CHAIN.md) | Comprobar roles de runners, contenedores y agentes. Plataforma. |
| V14.2.1 | 1 | Credenciales fuera de URLs | Verificado para transportes de ejemplo | [HTTP y streams](../REALTIME.md) y [código](../../app/modules/tasks/realtime.py) | Proteger clientes, proxy y SDK del producto. Producto. |
| V14.2.2 | 2 | Caché de datos sensibles | Parcial | `no-store` HTTP y SSE. [Prueba](../../tests/security/test_policy.py) | Configurar CDN y proxy. Plataforma. |
| V16.2.2 | 2 | Timestamps UTC o con zona | Parcial | [Formato UTC](../../app/core/middleware.py) | Sincronizar todos los clocks y destinos. Plataforma. |
| V16.2.5 | 2 | Logs según sensibilidad | Parcial | Eventos con código sin token, URLs de conexión fuera de repr. [Pruebas](../../tests/security/test_policy.py) | Inventario, acceso y retención reales. Operaciones. |

## Evidencia de Mis Cuentas

| ID | Alcance | Control y evidencia |
| --- | --- | --- |
| V8.2.1, V8.2.2, V8.3.1 | Administrador único | El servicio exige `ledger:manage` y usa los IDs de cliente o cuenta para acotar los listados. Se rechazan tokens ausentes, inválidos, expirados o revocados. [Pruebas](../../tests/integration/test_ledger.py) |
| V8.1.2, V8.2.3 | Campos de cliente, cuenta y movimiento | Los DTOs permiten editar campos concretos y bloquean la reasignación de recursos. [Pruebas](../../tests/integration/test_ledger.py) |
| V13.1.1, V14.2.2, V16.2.5 | PostgreSQL y login local | URLs configuradas por el operador, respuestas `no-store` y fallos de conexión sin credenciales. Las credenciales de login se verifican con Argon2id. TLS remoto exige `verify-full`. Se comprueban [privilegios mínimos](../../tests/security/ledger_privileges.sql). [Operación](../MIS_CUENTAS.md) · [Pruebas](../../tests/integration/test_ledger.py) |
| V13.1.1, V14.2.2, V16.2.5 | FastAPI en Vercel | Host y CORS explícitos, TLS estricto, CA temporal, errores genéricos, logs sin cuerpo ni URL de base. [Pruebas de producción](../../tests/unit/test_vercel.py) y [pendientes remotos](../VERCEL_READINESS.md). |
