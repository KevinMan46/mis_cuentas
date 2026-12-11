# Evolución de productos

Un monolito modular puede durar toda la vida del producto si cumple objetivos. Mide latencia p95/p99, errores, consumo, saturación del pool y necesidades de los equipos. Trabaja primero sobre el cuello medido.

1. **Capacidad base.** Optimiza SQL, índices y algoritmos. Corrige I/O bloqueante, ajusta pools y limita concurrencia. Un cache medido o réplicas pueden solucionar el problema manteniendo el despliegue y el modelo de datos.
2. **Trabajo fuera del request.** Mueve cargas prolongadas, intensivas o con reintentos a un worker si los límites de HTTP ya afectan al negocio. Para entrega durable usa cola y un diseño idempotente con reintentos, backoff, DLQ y observabilidad. Usa Transactional Outbox si la escritura y su evento forman parte de la misma decisión.
3. **Evaluar extracción.** Define frontera y propietario de datos, mapea acoplamientos, transacciones y clientes. Demuestra qué objetivo requiere escalamiento independiente, aislamiento de fallos o autonomía de un equipo. Compara costo y observabilidad con la operación del monolito. Revisa contratos y consistencia eventual.
4. **Servicio especializado.** Antes de incorporar Go evalúa SQL, índices, algoritmos, async, pools, caché, workers, procesamiento nativo y escalado horizontal. Si un prototipo medido justifica el cambio, extrae solo la responsabilidad afectada con un contrato REST o Protobuf versionado, contract tests y autonomía de datos. Usa transición gradual, verifica resultados y conserva rollback hasta completar el corte. Evalúa otros lenguajes bajo el mismo criterio.

Para cada paso registra señales, beneficio esperado, costos, fallo esperado y cómo se revierte. [Decisiones técnicas](TECHNOLOGY_DECISIONS.md) · [Validación de producción](PRODUCTION_CHECKLIST.md)

Los cambios tecnológicos siguen el mismo criterio. Mueve un adaptador a la vez, conserva pruebas observables y acuerda una ventana donde puedan convivir ambas versiones. Consulta la [matriz de compatibilidad](COMPATIBILITY.md) y el [procedimiento de migración](UPGRADING.md).
