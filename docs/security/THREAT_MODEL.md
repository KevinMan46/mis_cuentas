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
