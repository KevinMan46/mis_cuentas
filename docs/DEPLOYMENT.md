# Despliegue

La imagen usa un build de dos etapas, uv.lock y un usuario sin privilegios. Ejecuta el proceso de migración una vez por release. Configura secretos y TLS fuera de la imagen, usa readiness antes de enviar tráfico y concede tiempo de apagado a Uvicorn y gRPC. Compose se usa para desarrollo. Con `INSTALL_OPTIONAL=true` la imagen de desarrollo incluye todos los extras. Para un subconjunto usa, por ejemplo, `docker build --build-arg INSTALL_EXTRAS=graphql,realtime -t backend:0.1.0 .`. En Compose configura `INSTALL_EXTRAS` y los flags correspondientes. La migración usa una imagen base y tiene una etiqueta separada. Configura `APP_ENV=production` en el manifiesto de producción.

| Destino | Operación |
| --- | --- |
| VPS | Proxy TLS delante de Uvicorn. Aplica migración desde un job y configura backup externo |
| AWS ECS/Fargate | Task separada para migración y ALB con health checks. Configura grupos de destino gRPC cuando corresponda |
| Google Cloud Run | Usa un servicio por proceso. Habilita HTTP/2 extremo a extremo para gRPC y configura timeout de peticiones largas |
| Azure Container Apps | Usa Jobs para migraciones y configura ingress HTTP/2 para gRPC. Comprueba límites de conexiones persistentes |
| Kubernetes | Despliegues HTTP y gRPC separados, Job de migración, probes y un ingress que soporte HTTP/2 y WebSocket |

Para SSE y WebSocket considera timeout de conexiones, buffering, afinidad y backpressure. Si el proveedor escala a cero, diseña reconexión y mide el arranque en frío. Separa workers que deban trabajar sin una petición activa. Termina TLS en infraestructura administrada o con las credenciales del proceso gRPC.

Referencias de ingress y timeouts. Usa servicios separados para gRPC con HTTP/2 extremo a extremo y WebSocket en Cloud Run. [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html) · [Cloud Run WebSockets](https://docs.cloud.google.com/run/docs/triggering/websockets) · [Azure Container Apps ingress](https://learn.microsoft.com/en-us/azure/container-apps/ingress-overview)

Completa la [validación previa a producción](PRODUCTION_CHECKLIST.md) y consulta las combinaciones en el [catálogo](CAPABILITIES.md).
