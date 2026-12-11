# Notificaciones en tiempo real

WebSocket ofrece comunicación bidireccional. En el ejemplo, el cliente autentica la conexión con su primer mensaje JSON `{"token":"<access token>"}` antes de que transcurran cinco segundos. El servidor exige `tasks:read`, valida el Origin del navegador contra `CORS_ALLOWED_ORIGINS` y envía `{"type":"ready"}`. Las notificaciones de tareas se restringen al propietario. Usa `wss://` en producción y abre otra conexión cuando venza el token.

SSE ofrece un flujo unidireccional, útil para progreso de operaciones, dashboards, notificaciones o respuestas de IA. Usa `GET /api/v1/tasks/events` con Authorization. Desde un navegador usa `fetch()` y consume el stream, ya que EventSource nativo no admite una cabecera Authorization personalizada. Usa un cliente con streaming como `curl -N`. Mantén el buffering del proxy desactivado y el timeout idle por encima del heartbeat de 15 segundos.

Ambos mecanismos comparten un límite de conexiones por proceso y buffers de 16 eventos por consumidor. Cuando un buffer se llena, el siguiente evento desplaza al más antiguo. Cada modificación se publica tras el commit. En una réplica el administrador usa memoria. Si hay varias réplicas, activa Redis en el backend HTTP y en procesos productores como gRPC. Redis Pub/Sub entrega best-effort y pierde eventos durante desconexiones. Consulta REST para recuperar el estado actual.

Usa polling cuando las actualizaciones sean esporádicas y reconectar resulte más sencillo. Usa gRPC streaming para clientes que necesiten un contrato binario, backpressure y HTTP/2.

Configura un `REDIS_CHANNEL` propio al compartir infraestructura con otro producto. Usa el mismo valor en todas las réplicas que deben compartir notificaciones.

Después de autenticarse, el cliente WebSocket recibe eventos y heartbeats. Los ping/pong de protocolo los maneja la implementación WebSocket. El ejemplo cierra la conexión si recibe otro mensaje de aplicación.

WebSocket exige un Origin permitido por defecto. Habilita `WEBSOCKET_ALLOW_ORIGINLESS=true` solo si necesitas clientes nativos sin Origin. La conexión sigue requiriendo token en el primer mensaje. WebSocket y SSE aplican `STREAM_LIMIT`, `STREAM_LIMIT_PER_IP`, `STREAM_LIMIT_PER_SUBJECT` y `STREAM_MAX_SECONDS`. La cuota por IP usa el peer directo. La vigencia del token acorta la sesión. Un productor de Redis puede dirigir un evento a un dueño, por lo que debes separar publicadores y suscriptores mediante ACL y canal por entorno. El tamaño del evento validado es de hasta 4096 bytes. Redis sigue siendo best-effort.
