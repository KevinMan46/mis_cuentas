# Validación previa a producción

Repite estos ejercicios en staging con los mismos ingress, políticas, límites y estrategia de réplicas que producción. Guarda configuración probada, fecha, métricas, resultados y responsable.

| Área | Ejercicio y criterio de validación |
| --- | --- |
| Proxy e IP | Limita el acceso directo al backend. Configura el edge para eliminar y reconstruir `Forwarded` y `X-Forwarded-For` de acuerdo con su cadena de confianza. Prueba con dos clientes y cabeceras falseadas. El entrypoint desactiva `proxy_headers`: el rate limit local usa la IP del peer ASGI y puede agrupar clientes detrás del proxy. Implementa cuota por cliente en el edge o evalúa, prueba y limita explícitamente los proxies confiables antes de usar esas cabeceras en el backend. |
| Rate limiting y Redis | Prueba ráfagas y cuotas con varias réplicas. El limitador HTTP local es por proceso y no usa Redis. Configura cuota global en gateway si el requisito la exige. Con Redis activo, la aplicación exige conexión al arrancar; durante una caída Pub/Sub reintenta, pierde mensajes y readiness solo verifica PostgreSQL. Define respuesta operativa y prueba el fallo. |
| WebSocket y SSE | Abre sesiones activas, cambia de estado y reinicia una réplica. Verifica cancelación y cierre; prueba heartbeat, buffering, timeouts, expulsión de clientes lentos y reconexión con backoff y credencial vigente. Recupera estado con REST. Pub/Sub no garantiza replay. |
| gRPC | Verifica HTTP/2 y TLS en la ruta real. Comprueba método de health, deadlines, cancelación, tamaños y credenciales desde el cliente objetivo. Confirma compatibilidad del balanceador con el modelo TLS del servicio. |
| PostgreSQL | Presupuesta `réplicas × procesos × (DATABASE_POOL_SIZE + DATABASE_MAX_OVERFLOW)` más jobs, herramientas y otros servicios. Prueba saturación, tiempos máximos de operación y comportamiento transaccional. Aplica Alembic una vez por release y verifica compatibilidad durante rollout. Realiza backup y restaura en una base separada; mide RPO y RTO. |
| Configuración y secretos | Comprueba `APP_ENV=production`, hosts, orígenes, HTTPS, docs deshabilitadas y variables efectivas. Prueba rotación de credenciales, JWKS y conexiones. Protege health endpoints operativos en el edge y limita los secretos al servicio que los consume. |
| Operación y rollback | Comprueba liveness, readiness, alarmas por errores, latencia, disponibilidad y correlación de logs. Prueba apagado con tráfico activo, rollback de versión y compatibilidad de DB. Documenta cuándo restaurar y quién declara un incidente. Actualiza imágenes y aplica parches después de validar. |

[Pruebas locales ejecutadas](VALIDATION.md) · [Opciones de despliegue](DEPLOYMENT.md)

## Controles a cargo del despliegue

Configura límites de bytes de cabeceras, request-target y cuerpo en el gateway y exige framing HTTP coherente en toda la ruta. Configura arquitectura de egress y DNS para bloquear metadata cloud y destinos no autorizados. Para una réplica usa cuotas locales por peer. Para varias, usa un gateway con cuota por identidad u operación o un limitador distribuido atómico con política de fallo que conserve límites de operaciones sensibles. Redis Pub/Sub de la plantilla no implementa cuotas. Traslada mTLS, separación de roles de DB, ACL Redis, MFA administrativo, secretos y auditoría a configuración revisada del producto.

Para una imagen desplegada conserva usuario no root, filesystem de solo lectura, tmpfs acotado, no-new-privileges, eliminación de capacidades y límites de PIDs, CPU y memoria. Los valores de Compose son de desarrollo. Restringe redes y puertos y valida probes, watchdog, backpressure y apagado en el manifiesto real.
