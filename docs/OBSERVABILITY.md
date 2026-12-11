# Observabilidad

El backend emite JSON con fecha, nivel, servicio, entorno, request ID, correlation ID, estado y duración. La correlación es un UUID propagable. Con el extra `observability` y `OTEL_ENABLED=true` exporta spans HTTP y un histograma de duración por ruta y estado mediante OTLP/HTTP. Configura `OTEL_EXPORTER_OTLP_ENDPOINT`. El perfil Compose de observabilidad registra en consola lo recibido para desarrollo.

Usa un Collector con un exporter Prometheus o un destino compatible. Mide throughput, p50/p95/p99, errores, saturación del pool y conexiones activas. Correlaciona latencia del servicio con uso de CPU y PostgreSQL antes de decidir escalar. La instrumentación de consultas SQL, métricas de WebSocket y dashboards del Collector se añaden según los requisitos de cada despliegue. Evita dimensiones de alta cardinalidad como usuario o UUID de tarea.
