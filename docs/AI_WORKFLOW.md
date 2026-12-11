# Trabajar con agentes de IA

Entrega la meta, el módulo o flujo, ejemplos de entradas y salidas, qué contratos deben conservarse, restricciones operativas y pruebas de aceptación. Un cambio acotado cabe en un prompt breve. Para un módulo, describe estados, permisos y transacciones. Usa un plan en [PLANS.md](../PLANS.md) para migraciones, cambios incompatibles o nuevas fronteras y revisa el plan antes de autorizar ejecución. [Contrato del agente](../AGENTS.md)

## Prompts reutilizables

- **Producto nuevo.** «Usa esta plantilla para [producto]. Lee AGENTS.md, TEMPLATE_USAGE.md y ARCHITECTURE.md. Genera un derivado nuevo sin el módulo de ejemplo. Empieza con REST, PostgreSQL y OIDC. Define los módulos y verifica creación, migraciones y una petición autorizada».
- **Módulo.** «Crea `products` siguiendo CREATE_MODULE.md. Implementa [reglas], persistencia, REST y permisos. Prueba acceso permitido, falta de permiso y casos inválidos. Justifica cualquier extra».
- **Funcionalidad.** «Implementa [flujo] en [módulo]. Inspecciona contratos y reutiliza el servicio existente. Conserva compatibilidad con [clientes]. Prueba [casos de aceptación]».
- **Tiempo real.** «Compara polling, SSE y WebSocket para [frecuencia, dirección y latencia]. Usa la opción mínima. Justifica Redis si los eventos cruzan instancias y define reconexión, recuperación y pruebas».
- **gRPC.** «Evalúa gRPC para [procesos y consumidores]. Si aplica, versiona Protobuf, reutiliza el servicio y prueba autenticación, permisos y deadlines. Indica compatibilidad y operación».
- **Auditoría.** «Revisa los límites y permisos de [flujo]. Entrega hallazgos comprobados con ubicación, impacto y verificación. Separa mejoras opcionales y conserva contratos existentes».
- **Rendimiento.** «Mide [p95, consultas, memoria o uso de CPU] en [carga]. Revisa conexiones, índices y bloqueos. Propón la mejora de menor costo con una comparación reproducible».
- **Dependencia.** «Verifica [paquete] con fuentes oficiales y avisos de seguridad. Actualiza solo lo necesario mediante uv. Comprueba lockfile, tests y compatibilidad».
- **Migración.** «Introduce [columna] manteniendo compatibilidad con la versión anterior. Explica backfill, límites, ensayo en base desechable y rollback. Solicita autorización para cambios de datos irreversibles».
