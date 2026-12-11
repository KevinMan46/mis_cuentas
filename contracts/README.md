# Contratos públicos

Cada cambio público debe identificar a sus consumidores y conservar su operación durante la ventana de transición. Para cambios incompatibles crea una versión de contrato, documenta sustituto, fecha de retirada y criterios de adopción. Para contratos internos entre módulos documenta los símbolos expuestos y conserva pruebas de comportamiento donde haya consumidores.

| Superficie | Qué protege la plantilla con ejemplo |
| --- | --- |
| OpenAPI y REST | Operaciones, autenticación, códigos de respuesta y campos que consumen clientes. La integración verifica validaciones, permisos, propiedad, transacciones y errores. |
| GraphQL | Operaciones reales de consulta y mutación, autorización, límites e interoperabilidad con REST. Mantén temporalmente los campos deprecados. |
| Protobuf | Servicio v1, métodos, números, tipos, cardinalidad y presencia. Conserva números y nombres y decláralos reservados al retirar un campo. Genera con `uv run --group codegen python scripts/generate_proto.py`. |
| Eventos, WebSocket y SSE | Tipo de mensaje, identidad de la tarea, estado y privacidad del propietario. Conserva framing y payload durante una migración de consumidores. |
| Configuración | Variables esenciales y flags. Documenta precedencia y un periodo de convivencia antes de retirar un alias. |

El control combina aserciones acotadas sobre esquemas y consumidores reales, con pruebas de arquitectura para el límite de imports. Evoluciona esas aserciones con la política de versión. Aplica herramientas de comparación de esquema cuando el número de consumidores o contratos haga insuficientes los controles actuales. [Guía de actualización](../docs/UPGRADING.md)
