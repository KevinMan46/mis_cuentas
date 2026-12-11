# Informe de endurecimiento

Fecha de validación local: 5 de diciembre de 2026, Lima. Alcance: monolito modular, perfil mínimo, adaptadores opcionales, ejecución en contenedores y herencia de controles en un derivado. Git estaba inicializado, sin commits locales. El baseline rápido dio 19 pruebas aprobadas y 6 de integración excluidas por el filtro.

## Hallazgos de aplicación

| Prioridad | Hallazgo y exposición | Remediación y evidencia | Riesgo residual |
| --- | --- | --- | --- |
| Alta | Un endpoint FastAPI nuevo podía omitir autenticación al olvidar su dependencia. Exposición al añadir cualquier ruta. | Política por defecto, inventario público explícito, prueba con ruta nueva y JWT firmado, verificación repetida en derivado. | Montajes especiales y servicios externos requieren guardar su frontera. |
| Alta | El entorno implícitamente local permitía documentación y credenciales de ejemplo durante un despliegue mal configurado. | Arranque exige `APP_ENV`, producción/staging exige identidad HTTPS, DB con validación de host TLS y rol separado, configuración estricta de hosts y CORS. | El operador declara el entorno y entrega certificados y secretos reales. |
| Media-alta | Discovery controlaba destino JWKS sin restricción de origen. Documentos y número de claves sin límite explícito. | Mismo origen salvo override de confianza, TLS por entorno, sin redirect/proxy implícito, límites, tiempo de actualización y validación RSA, claims y duplicados. | Una identidad comprometida y el egress del despliegue necesitan controles propios. |
| Media | WebSocket podía aceptar clientes sin Origin por defecto. SSE podía conservar un recurso si fallaba una adquisición. gRPC anunciaba disponibilidad fija y Health Watch estaba expuesto. | Origin explícito, cuotas/expiración de streams y cleanup, readiness gRPC basado en PostgreSQL y único RPC de salud público `Check`. | Rate limiting distribuido, pruebas bajo carga y políticas en el gateway. |
| Media | Imagen sin digests ni escaneo, build local con credenciales de desarrollo y CI sin validación de un derivado. | Digests, runtime no root, restricciones Compose, Gitleaks/Trivy, SBOM y rutas protegidas probadas en derivado. | Revisar los hallazgos del sistema operativo y aplicar branch protection en remoto. |

Los riesgos anteriores son defectos de diseño o control observados al revisar la implementación. No se les asignó una puntuación CVSS sin evidencia de exposición y configuración del producto. Los resultados de software de terceros se registran por separado en los reportes de Trivy.

## Controles y pruebas

- **Plantilla.** 53 pruebas aprobadas y 91,02 % de cobertura sobre el umbral de 80 %. Ruff, formato, mypy, lockfile, Protobuf y migraciones pasaron. Un derivado sin tareas pasó 17 pruebas de política y arquitectura, con nueva ruta autenticada mediante JWKS de prueba. El perfil mínimo se instaló desde lock y arrancó sin extras.
- **Datos.** PostgreSQL real y Redis real. La prueba con rol SQL de runtime completó DML y rechazó DDL y acceso ajeno. El ejemplo conserva ownership y permisos en servicio y persistencia.
- **Transportes.** Keycloak real emitió un token aceptado por REST y gRPC. En dos réplicas Docker se comprobó que una mutación REST de la primera llegaba vía Redis a WebSocket y SSE autenticados de la segunda. GraphQL leyó el estado persistido. Los tests de gRPC cubren TLS/mTLS y denegación de Watch.
- **Proceso.** El workflow tiene gates independientes de calidad y seguridad, sin permisos de publicación. Se validó sintaxis con actionlint. El remoto aún requiere ejecutar el workflow y configurar los checks requeridos.

## Escaneos y bloqueo de publicación

`pip-audit` no reportó vulnerabilidades conocidas en el entorno Python mínimo ni en el completo. Gitleaks 8.30.1 revisó el árbol local y no reportó secretos. El historial se escanea en CI porque el checkout local carecía de commits. Trivy 0.77.0 revisó Dockerfile con severidad alta/crítica y pasó esa comprobación.

El primer escaneo de las imágenes detectó hallazgos corregibles en OpenSSL y Zstandard, además de dependencias vendorizadas por instaladores Python de la imagen base. Actualicé OpenSSL a `3.5.10-1~deb13u1` y `libzstd1` a `1.5.7+dfsg-1+deb13u1`, y retiré pip y ensurepip del runtime. Reconstruí y escaneé ambas imágenes. La imagen mínima parcheada volvió a pasar readiness y REST con Keycloak.

| Imagen | Debian | Paquetes Python a severidad alta/crítica | Inventario |
| --- | --- | --- | --- |
| Mínima | 47 registros altos, 11 CVE distintos, 0 críticos. Trivy no reportó versión corregida para estos hallazgos. | 0 | security-artifacts/min.cdx.json (CycloneDX 1.7, 119 componentes) · security-artifacts/min-vulnerabilities.json |
| Completa | Mismos 47 registros y 11 CVE, 0 críticos. | 0 | security-artifacts/full.cdx.json (CycloneDX 1.7, 141 componentes) · security-artifacts/full-vulnerabilities.json |

Los 11 CVE incluyen hallazgos en util-linux y sus bibliotecas, libacl, ncurses, SQLite, systemd/udev y perl-base. El conteo de 47 repite CVE por paquete. El gate emite código 1 para ambas imágenes y su bloqueo se conserva. Los artefactos enlazados son locales e ignorados por Git.

## Operación y mantenimiento

Una publicación requiere resolver o evaluar con aprobación humana los hallazgos altos/críticos y validar el manifiesto, el ingress, los secretos y la política de identidad del destino. Quedan a cargo del producto la separación multi-tenant, privacidad y retención, RPO/RTO, MFA y revocación operacional. El ejemplo no se considera certificado ASVS L2.

Archivos centrales de esta fase: `app/core/config.py`, `security.py`, `dependencies.py`, `middleware.py`, `database.py`, `app/main.py`, `app/__main__.py`, los adaptadores GraphQL, realtime y gRPC, `Dockerfile`, `compose.yaml`, `.github/workflows/ci.yml`, `.gitleaks.toml`, `scripts/bootstrap.py`, `scripts/check_derived.py`, tests de seguridad, `AGENTS.md` y documentación asociada. Se conservó el lockfile de Python. Las herramientas nuevas se ejecutan fuera del runtime.

[Comandos y puertas de seguridad](SUPPLY_CHAIN.md) · [Threat model](THREAT_MODEL.md) · [Matriz ASVS](ASVS_MATRIX.md) · [Validación del despliegue](../PRODUCTION_CHECKLIST.md)
