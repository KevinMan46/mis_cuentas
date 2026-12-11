# Mantenimiento y política de soporte

La combinación soportada se publica en la [matriz](COMPATIBILITY.md). Su referencia es la revisión actual con el lock verificado. Para sostener más de una combinación, registra propietario, pruebas automatizadas y fecha de retirada de cada una.

| Estado | Uso |
| --- | --- |
| Producción | Intérprete estable, lock aprobado, controles de seguridad y artefactos verificados en el entorno del producto. El estado se asigna por producto tras aprobar el despliegue. |
| Compatible | Combinación con evidencia positiva para los perfiles y plataformas declarados. Puede pasar a producción después de sus gates y aprobación. |
| Candidata | Código estable en ensayo aislado. Registra resultado y alcance antes de promoverlo. |
| Experimental | Pre-release, arquitectura o plataforma en evaluación. Su informe se revisa de forma independiente al CI estable. |
| Obsoleta | Combinación en retirada. Registra reemplazo, fecha y ventana de transición en el changelog. |
| Sin soporte | Fuera del rango declarado, retirada por el proveedor sin excepción operativa aprobada o sin una combinación comprobada. |

Revisa mensualmente el inventario, fechas de soporte y señales de obsolescencia. Atiende avisos de seguridad en cuanto se publiquen. Cuando sea posible usa parches pequeños y conserva el diff, resultados y procedimiento de rollback. Tramita una actualización mayor con su plan de migración, comparación de rendimiento cuando aplique y aprobación del responsable.

## Versiones de plantilla y producto

Aplica Semantic Versioning a los contratos de plantilla, configuración, estructura de bootstrap y comandos. Usa patch para correcciones compatibles, minor para cambios aditivos y major para cambios incompatibles. Durante 0.x, señala explícitamente cualquier cambio incompatible y su guía de migración incluso cuando corresponda incrementar minor. Publica notas de cada release con la revisión, stack comprobado, restricciones, cambios de seguridad y pasos de adopción. El changelog recoge deprecación, reemplazo, ventana y retirada.

Cada producto controla su versión y adopta cambios en su propio calendario. Compara el origen que registra `template-origin.json`, selecciona parches de infraestructura, seguridad o calidad y revisa cada diff contra las reglas de negocio del producto. Cambios en límites, datos o despliegue requieren ADR enlazado a su versión de plantilla. Conserva los ADR anteriores como historial. Prueba bootstrap con ejemplo y sin ejemplo al cambiar su interfaz. [Generación de productos](TEMPLATE_USAGE.md) · [Actualización y recuperación](UPGRADING.md)

## Advertencias y contratos

Ruff aplica las reglas de actualización de Python y mypy detecta usos marcados como obsoletos por los stubs. Pytest trata como error avisos `DeprecationWarning` y `FutureWarning` atribuidos a `app` y muestra los externos. Revisa atribución según el stack de la advertencia, ventana de retirada y si afecta código de arranque, pruebas o runtime. Registra cualquier excepción específica por mensaje, módulo, motivo y plazo.

Los tests de consumidor cubren configuración y OpenAPI base. El ejemplo incluye REST, GraphQL, WebSocket, SSE y Protobuf. Activa los extras pertinentes antes de promover sus cambios. Si aumenta la superficie pública, incorpora un diff semántico con un baseline de la última versión publicada. [Política de contratos](../contracts/README.md)
