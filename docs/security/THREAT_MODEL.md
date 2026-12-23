# Modelo de amenazas STRIDE

Alcance de la plantilla. Activos principales: credenciales y claves, registros de tareas y propietarios, disponibilidad HTTP/RPC, canal de eventos y artefactos de entrega. Actores: usuarios legítimos, usuarios con permisos de lectura, cuentas de servicio, clientes anónimos, operadores, mantenedores, agentes de desarrollo y productores de eventos. El token solo establece identidad dentro del issuer configurado.

```mermaid
flowchart LR
  U[Cliente web o móvil] -->|HTTPS / WSS| P[Proxy o gateway]
  S[Cuenta de servicio] -->|HTTP/2 TLS| P
  subgraph runtime[Red de aplicación]
    P --> A[FastAPI REST y GraphQL]
    P --> W[WebSocket y SSE]
    P --> G[gRPC]
    A --> B[Servicios de módulos]
    W --> B
    G --> B
  end
  A -->|Discovery y JWKS| I[Proveedor OIDC]
  G -->|Discovery y JWKS| I
  B -->|Sesiones SQL| D[(PostgreSQL)]
  B -->|Pub/Sub opcional| R[(Redis)]
  A -->|OTLP opcional| T[Collector]
  H[Humano o agente] --> C[Git y CI]
  C -->|Imagen, SBOM y gates| runtime
```

| STRIDE | Escenario y exposición | Control y riesgo residual |
| --- | --- | --- |
| Suplantación | Token de otra API, cabecera de proxy falsa o handshake sin credencial | RS256, audiencia e issuer exactos, peer directo, autenticación antes de operar. El operador protege IdP, TLS y gateway. |
| Manipulación | Campos de propietario, cambio de estado concurrente o productor de eventos no autorizado | DTOs, reglas y transacciones del servicio, filtro por dueño, ACL por canal. Redis con credenciales de publicación comprometidas sigue siendo una frontera rota. |
| Repudio | Acciones sin correlación suficiente | IDs, estado y eventos de rechazo, sin credenciales. El producto define eventos administrativos, identidad auditada, retención e integridad centralizadas. |
| Divulgación | Lectura de objeto ajeno, cache intermedio, errores o configuración imprimible | Propiedad, `no-store`, errores públicos acotados, URLs sensibles fuera de repr. Revisar retención y permisos de logs, backups y PII según producto. |
| Denegación | Cuerpos, intensidad GraphQL, clientes lentos, streams y rotación frecuente | Límites de cuerpo, tiempo, proceso, coste y conexiones. El gateway resuelve cuotas distribuidas, cabeceras y protección antes de abrir conexiones hacia la app. |
| Elevación | Ruta nueva sin auth, rol impropio, migrador usado como runtime o obligación del agente alterada | Denegación inicial, permisos de servicio, cuenta SQL restringida, controles de CI independientes. Revisar rutas Starlette/subapps, cambios de roles, firmas y permisos del agente. |
| Manipulación de cadena | Dependencia, imagen, acción, plugin MCP o instrucción de tercero comprometida | Locks, digests, checksums, inventario y controles humanos. El repositorio remoto y el sandbox deben imponer los permisos efectivos. |

Las conexiones salientes previstas son PostgreSQL, discovery/JWKS, Redis y OTLP según perfil. El backend no consume URLs proporcionadas por clientes. Refuerza egress para impedir redirecciones por DNS hacia redes sensibles, metadata cloud y destinos fuera del inventario. Si el producto necesita importar URLs de usuarios, diseña un fetcher aislado y una política separada. Actualiza este modelo si cambian protocolos, identidades, almacenes, tenants o terceros.

## Perfil Mis Cuentas

| STRIDE | Exposición | Control y alcance |
| --- | --- | --- |
| Suplantación y elevación | Robo de contraseña, token inventado o sesión revocada | Cuenta singleton provisionada por CLI, Argon2id, token aleatorio de 256 bits con hash persistido y vigencia de una hora. El permiso `ledger:manage` se concede únicamente tras validar la sesión en PostgreSQL. El administrador administra todos los objetos. |
| Manipulación | Reasignación de cuentas o movimientos, montos fuera de rango o pérdida por cascada | DTOs cerrados, decimales de dos lugares, relaciones fijas y transacciones con bloqueo de la fila padre para altas y borrados. Las cuentas con movimientos y clientes con cuentas se protegen con un rechazo explícito. |
| Repudio | Cambios o borrados de movimientos por un administrador | El middleware conserva IDs de solicitud. El borrado de un movimiento es definitivo. Los timestamps mantienen el momento de creación y de la última edición mientras la fila existe. |
| Divulgación | Exposición de nombres, teléfonos, montos o credenciales | Rutas privadas, respuestas `no-store`, errores de dependencia sin datos internos, operador SQL con CRUD en tres tablas, lectura del administrador y gestión de sesiones y CA para verificar TLS fuera de local y pruebas. |
| Denegación | Fuerza bruta contra el login, listados grandes, bloqueo o caída de PostgreSQL | Login público explícito con límite de diez solicitudes por IP, minuto y proceso. Hasta dos verificaciones de contraseña concurrentes por proceso, límite de 100 filas por página y límites SQL. Un proxy puede aplicar cuotas distribuidas. |

La conexión saliente de negocio de este perfil es PostgreSQL. El esquema privado queda fuera de la Data API. El rol de ejecución solo lee el administrador. La CLI y Alembic usan una conexión separada. La exposición de esa credencial permitiría cambiar la identidad, por lo que se excluye del despliegue. [Guía de Mis Cuentas](../MIS_CUENTAS.md)

## Vercel y el límite de confianza

El acceso por proxy introduce suplantación de IP y Host. Solo en Vercel se usa una dirección única de la cabecera de plataforma para cuotas. Los hosts y orígenes son explícitos. Un rewrite no confiere identidad. La denegación por conexión masiva sigue siendo posible porque NullPool no limita el número de peticiones y las cuotas no son globales. Verifica la regla del firewall antes de exponer la API.

Para evitar divulgación entre entornos, Preview exige staging y credenciales aisladas por el operador. La aplicación no puede distinguir dos URLs válidas que apuntan al mismo proyecto. No se admite la conexión administrativa en la API de producción. Los certificados temporales solo contienen raíces públicas. Una instancia nueva valida sesiones en PostgreSQL. [Controles y recuperación](../VERCEL_DEPLOYMENT.md)
