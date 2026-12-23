## Preparación para Vercel Hobby

Conservar la fábrica local y añadir una entrada ASGI nativa configurada en pyproject.toml. Evitar rutas legacy y cambios de esquema. Mantener NullPool y el bloqueo transaccional, validar CA del sistema o PEM temporal y aislar Preview. Verificar contrato, Linux, permisos, concurrencia y reversión antes de publicar. La latencia, la cadena TLS del pooler y las cabeceras del proxy requieren pruebas posteriores. [Resultados](docs/VERCEL_READINESS.md) y [operación](docs/VERCEL_DEPLOYMENT.md).

## Migración autorizada a PostgreSQL

1. Separar `APP_PROFILE` del driver y preservar REST, OIDC para tareas y sesiones para Mis Cuentas. Compartir psycopg evita mantener dos drivers. La alternativa de adoptar tablas Laravel se descarta porque el destino está vacío.
2. Crear un esquema privado con Alembic, aislar roles y limitar el pool. Probar en un clúster temporal la migración repetida, las restricciones, los permisos y la suite. Comparar OpenAPI permitiendo únicamente el máximo de BIGINT.
3. Antes de importar, comprobar rango de IDs, fechas y saldos. Conservar la instalación anterior y sus respaldos. Para volver, detener escrituras y recuperar la versión y configuración anteriores. Conciliar cualquier alta posterior de PostgreSQL antes del cambio. [ADR 0004](docs/adr/0004-ledger-postgresql.md)

## Historial

# Planes de implementación

## Registro de encargos

Reutilizar el monolito modular, REST y el verificador OIDC del template. El perfil Mis Cuentas se activa con la conexión a MariaDB 11.8 y usa su propio historial de Alembic. Separar los perfiles conserva las migraciones y contratos PostgreSQL del ejemplo y evita acoplar el nuevo módulo a tareas. El costo adicional para el producto es el driver asyncmy y una instancia MariaDB. El rol administrativo vive en Keycloak, que la plantilla ya incluye.

1. Adoptar un esquema compatible de Laravel o crear las tres tablas en una base nueva. Verificar en bases aisladas que IDs, importes, relaciones y tablas auxiliares se conservan. El respaldo es el medio para revertir una adopción.
2. Registrar la API privada y comprobar login, autorización de servicio, límites y alcance de las consultas por recurso.
3. Probar en MariaDB alta, edición, borrado, saldo exacto y fallos de dependencia. Mantener la cobertura y las verificaciones del perfil original.

## Login local de Mis Cuentas

Sustituir Keycloak para el perfil MariaDB por una cuenta local provisionada mediante CLI y sesiones revocables en MariaDB. Agregar las tablas de autenticación en una revisión independiente. Validar login, expiración, revocación, respuestas ante fallos y privilegios de la cuenta SQL. Conservar la validación OIDC en el perfil PostgreSQL del template. [ADR 0003](docs/adr/0003-ledger-local-auth.md)

Para cambios transversales, registra objetivo, contexto, restricciones, decisiones, pasos, riesgos, validación, progreso y resultado. Añade un ADR si el cambio afecta contratos, persistencia, límites entre módulos o despliegue.

## Plantilla inicial

1. Resolver y bloquear el stack estable. Validar con el intérprete del proyecto.
2. Implementar configuración, persistencia, OIDC y REST con pruebas de propiedad de recursos.
3. Conectar GraphQL, gRPC, WebSocket y SSE al servicio de tareas.
4. Verificar migraciones, seguridad, pruebas, imágenes y reutilización. Registrar qué se ejecutó.

## Resultado de la implementación inicial

- Python 3.15.2 y uv 0.13.10 resuelven el lockfile. Ruff, formato, mypy y la regeneración de Protobuf pasaron.
- La suite completa pasó 25 pruebas con 91,83 % de cobertura en Windows, PostgreSQL 18.7 y Redis 8.12.0. pip-audit no encontró vulnerabilidades conocidas en los paquetes instalados.
- Se verificaron la instalación base, las migraciones en ambos sentidos y Compose con extras. El flujo autenticado combinó Keycloak, REST, GraphQL, gRPC y eventos Redis consumidos por WebSocket y SSE. El Collector recibió trazas y métricas.
- Un proyecto generado sin tareas pasó 16 pruebas con 88,30 % de cobertura. Se aplicó su migración base y se verificó readiness con PostgreSQL.
- Pendiente de validación fuera del entorno local. La ejecución del workflow en GitHub Actions, el despliegue cloud y un benchmark de carga representativo.

## Consolidación y estandarización

Objetivo: facilitar el inicio mínimo y la reutilización sin cambiar contratos de runtime. Auditoría: la suite rápida importaba extras; las imágenes de backend y migración compartían nombre, gRPC instalaba todos los extras y el bootstrap podía copiar archivos locales de subdirectorios. Separa imágenes, limita contexto y verifica instalación por extras. Consolida guías, prueba un derivado temporal con un módulo nuevo y registra evidencia y pendientes en [Validación](docs/VALIDATION.md).



## Endurecimiento de seguridad

Objetivo: impedir rutas privadas públicas por omisión y proteger el consumo de identidad, los límites de recursos y la cadena de suministro con cambios compatibles con la arquitectura modular.

1. P1. Exigir entorno explícito, separar configuración local y de despliegue, proteger rutas HTTP por defecto y acotar discovery/JWKS. Verificar compatibilidad con Keycloak y proyectos derivados.
2. P2. Aplicar límites por transporte, aclarar aislamiento y trazabilidad, probar permisos de PostgreSQL y endurecer contenedores.
3. P3. Agregar gates reproducibles, evidencias, inventario ASVS y modelo STRIDE. Los controles remotos y los riesgos de infraestructura se verifican en su entorno correspondiente.

Resultado del endurecimiento: 53 pruebas de plantilla, 17 en un derivado, escaneos locales y dos réplicas verificadas. Se aplicaron parches disponibles a las imágenes. El gate sigue bloqueando por 11 CVE altos distintos de Debian sin corrección reportada en el escaneo. [Informe](docs/security/SECURITY_REPORT.md)

## Evolución y actualizaciones controladas

Objetivo. Conservar la instalación reproducible y los límites del monolito al actualizar el stack.

La auditoría inicial encontró pines duplicados de Python, uv, PostgreSQL y Redis sin comprobación automatizada, inventario manual y un pipeline sin carril candidato. El servicio de tareas usa modelos de persistencia y esquemas tipados deliberadamente. Los adaptadores ya concentran los tipos de transporte. La cobertura existente sirve como línea base, con pruebas adicionales donde faltan garantías de contrato.

1. Derivar el inventario técnico de los manifiestos y comparar pines, intérprete y generación en el flujo de calidad.
2. Proteger los límites del negocio y los contratos que consumen clientes. Conservar los gates de seguridad.
3. Probar actualizaciones puntuales en un carril aislado. Registrar versiones, evidencia y recuperación. Validar la procedencia en proyectos derivados.
4. Documentar políticas de soporte, procedimientos y resultados comprobados, con verificación local y remota identificadas por separado.

Resultados locales en la [validación del piloto](docs/UPGRADE_VALIDATION.md). La evaluación comprobó perfiles mínimo y completo, proyectos derivados y recuperación de aplicación y datos. El gate de contenedores conserva el umbral alto/crítico y sigue bloqueando por 11 avisos de Debian.
