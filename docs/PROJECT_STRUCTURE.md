# Estructura del proyecto

| Ruta | Qué contiene | Ejemplo de cambio |
| --- | --- | --- |
| `app/main.py`, `app/__main__.py` | Composición, lifespan y arranque HTTP | Registro del primer router y configuración técnica del servidor. |
| `app/core` | Configuración, sesiones, identidad y utilidades transversales | Ajustar contrato común de OIDC tras revisar impacto en todos los módulos. |
| `app/modules/<nombre>` | Contratos, reglas, persistencia y transportes por funcionalidad | `inventory/service.py` controla permiso y transacción de stock. |
| `app/integrations` | Clientes técnicos compartidos, como HTTP y telemetría | Configurar timeouts o exportación OTLP. |
| `app/task_adapters.py`, `app/grpc_server.py` | Composición del ejemplo y proceso gRPC | Adaptar registro de transporte sin duplicar el servicio. |
| `contracts`, `app/generated` | Protobuf fuente y stubs generados | Versionar contrato. Regenerar stubs mediante el script. |
| `migrations`, `tests` | Alembic y verificaciones por tipo | Migración explícita, prueba de permisos y regla. |
| `config`, `.github`, `scripts`, `docs` | Desarrollo, CI, automatización y guías | Perfil local de identidad, check o actualización de patrones. |

La dirección habitual de dependencias es composición → adaptador → servicio → persistencia e infraestructura compartida. Un módulo define su API pública según lo que necesiten sus consumidores. Empieza colocando código junto a su usuario principal. Separa por responsabilidad cuando cambie por razones distintas. [Arquitectura](ARCHITECTURE.md) · [Crear un módulo](CREATE_MODULE.md)
