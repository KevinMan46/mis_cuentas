# Arquitectura práctica

Monolito modular evolutivo, organizado por funcionalidad. FastAPI conecta adaptadores a servicios. El servicio decide permisos, invariantes y transacciones. PostgreSQL aporta integridad y persistencia. El ejemplo `tasks` reúne estos elementos y publica notificaciones tras commit.

```mermaid
flowchart LR
    T[REST / GraphQL / gRPC] --> ID[Identidad OIDC]
    T --> S[Servicio del módulo]
    S --> PG[(PostgreSQL)]
    S --> E[Eventos después del commit]
    E --> RT[WebSocket / SSE]
    E -. varias instancias .-> R[(Redis Pub/Sub)]
```

| Responsabilidad | Ejemplo práctico | Evita |
| --- | --- | --- |
| Entradas y errores HTTP | Router interpreta HTTP y Pydantic valida forma y límites. El servicio lanza `AppError` con código de dominio, y el adaptador lo traduce al protocolo | Lanzar `HTTPException` desde lógica compartida con gRPC. |
| Seguridad | Extrae `Principal` en el transporte. En el servicio aplica permiso y filtra por propietario al consultar | Confiar en un ID de usuario enviado en el body o verificar solo en REST. |
| Negocio | Pasa transición de estado o cambio de stock al servicio del módulo | Repetir reglas en REST y GraphQL o meterlas en `core`. |
| Persistencia | El servicio abre la transacción. Concentra filtros repetidos en un repositorio local cuando aporte valor | Consultar una tabla privada de otro módulo. Un repositorio genérico puede ocultar límites transaccionales. |
| Integraciones | Coloca un proveedor de pagos o inventario en el módulo dueño. Comparte clientes técnicos desde el lifespan si son comunes | Hacer depender a `core` de lógica de un módulo. |
| Intermódulos | Expón una función, servicio o DTO explícito. Compón dependencias desde fuera. Publica un evento tras commit para trabajo tolerante a pérdida | Importar routers desde servicios o crear dependencias circulares. |

Un primer módulo puede usar router, servicio y modelos, con consultas simples dentro del servicio. Extrae esquemas, repositorio o adaptadores cuando el cambio sea más fácil de localizar, probar o reutilizar. Evalúa cohesión y responsabilidad antes de dividir. Comprueba límites con `tests/architecture`. [Estructura](PROJECT_STRUCTURE.md) · [Decisión inicial](adr/0001-modular-monolith.md) · [Evolución](EVOLUTION.md)
