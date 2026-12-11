# Validación de evolución tecnológica

Evaluación local del 9 de diciembre de 2026. Windows x86-64, Docker Desktop con Linux amd64, CPython 3.15.2, uv 0.13.10, PostgreSQL 18.7 y Redis 8.12.0.

## Auditoría y decisiones

- La línea inicial tenía lock, perfiles y pruebas de integración. Faltaba un control de coherencia para pines repetidos, el inventario duplicaba versiones y las actualizaciones carecían de un workflow de ensayo.
- El servicio de tareas emplea Pydantic para contratos y SQLAlchemy para persistencia y transacciones. Conviene conservar este acoplamiento mientras esas bibliotecas cumplan su papel. La identidad de aplicación ahora reside en `app/core/principal.py`. El verificador conserva JWT y HTTPX. Los adaptadores siguen concentrando FastAPI, Starlette, Strawberry y gRPC. El bus de eventos y la telemetría conservan sus integraciones localizadas.
- El piloto usa el parche FastAPI 0.165.2 en una copia. El diff de versiones resueltas contiene únicamente ese paquete. El proyecto principal conserva FastAPI 0.165.0. Las notas del parche incluyen compatibilidad con OpenTelemetry 1.46, que constituye un ensayo distinto. [Notas oficiales](https://fastapi.tiangolo.com/release-notes/#01652-2026-12-05)
- Al sincronizar el perfil mínimo sobre un entorno que había tenido extras quedaron directorios de paquetes namespace. Se reprodujo en Windows. El workflow usa entornos independientes para mínimo y completo. Ruff excluye directorios de entornos virtuales con nombre `.venv-*`.
- El bootstrap usaba un nombre fijo al personalizar el canal Redis en Compose. Ahora toma el canal de la configuración y admite ejecutar el verificador de derivados desde el piloto.
- Una advertencia real de Keycloak señaló el valor por omisión de `Full Scope Allowed` en el realm de desarrollo. Se añadieron asignaciones explícitas de roles a cada cliente. La cuenta de servicio conservó la audiencia de la API y recibió únicamente task-writer. La advertencia dejó de aparecer al emitir ese token. [Guía de Keycloak](https://www.keycloak.org/docs/26.8.2/upgrading/)

## Resultados comprobados

| Verificación | Evidencia |
| --- | --- |
| Estable, perfil mínimo | 49 pruebas pasaron. Dos omisiones corresponden a extras ausentes y seis integraciones se excluyeron por el selector. |
| Estable, perfil completo | 57 pruebas pasaron, con 91,05 % de cobertura. Ruff, formato, mypy, lock y regeneración Protobuf pasaron. |
| Piloto, perfil completo | 57 pruebas en Windows, 91,05 % de cobertura, y 57 en Linux amd64. Ruff, mypy y regeneración Protobuf pasaron. |
| Piloto, perfil mínimo | 49 pruebas pasaron, con las mismas dos omisiones de extras y seis integraciones fuera del perfil. |
| Imágenes del piloto | Build mínimo y completo en Linux amd64, usuario 10001. La imagen mínima estable también se reconstruyó e inició con FastAPI 0.165.0. Readiness devolvió 200, REST privado devolvió 401 sin credenciales y 200 con token de Keycloak. También se verificó una consulta GraphQL con token. |
| PostgreSQL | Se aplicó el esquema del piloto, se ensayó downgrade y upgrade en la base descartable y `alembic check` devolvió cero operaciones nuevas. El ensayo de permisos pasó dentro de una transacción revertida. |
| Recuperación | Se instaló el lock de origen en otro entorno y arrancó la aplicación con FastAPI 0.165.0. Un dump de PostgreSQL se restauró en una base nueva y conservó la revisión Alembic 0001 y la fila de ensayo. |
| Proyectos derivados | 19 pruebas por derivado sin ejemplo, desde la plantilla estable y desde el piloto. Se comprobó lock, procedencia, arquitectura, configuración y seguridad. El derivado candidato migró una base nueva y respondió 200 en readiness. |
| Verificación de pines | Cambiar el pin de PostgreSQL solo en Compose en una copia hizo fallar el control. `actionlint` validó ambos workflows y Compose validó la configuración. |
| Seguridad | Gitleaks y el análisis de configuración del Dockerfile pasaron. `pip-audit --local` del candidato no encontró avisos conocidos. El escaneo de imágenes se detalla abajo. |

## Archivos y operación

- Configuración y builds en `.github/dependabot.yml`, `.github/workflows/ci.yml`, `.github/workflows/compatibility.yml`, `Dockerfile`, `pyproject.toml`, `uv.lock` y el realm de desarrollo.
- Inventario, validación y procedencia en `scripts/check_versions.py`, `scripts/check.py`, `scripts/bootstrap.py` y `scripts/check_derived.py`.
- Separación de identidad, adaptadores y pruebas en `app/core`, `app/modules/tasks`, `tests/architecture`, `tests/contracts`, `tests/integration` y `tests/e2e`.
- Política y procedimientos en `AGENTS.md`, `PLANS.md`, `CHANGELOG.md`, `contracts/README.md` y las guías de mantenimiento, dependencias, actualización, compatibilidad y bootstrap.

## Seguridad de las imágenes

Se actualizó la base de avisos de Trivy el 9 de diciembre y se escanearon los perfiles mínimo y completo. El primer escaneo reportó doce identificadores de severidad alta en Debian, uno de ellos corregible. El Dockerfile incorpora la actualización de `libc-bin` y `libc6` a `2.41-12+deb13u6`. El segundo escaneo confirmó la corrección. Cada perfil conserva 11 CVE distintos de Debian de severidad alta, distribuidos en 47 pares paquete/CVE. El escáner no reporta versión corregida para esos 11. Reportó cero críticos y cero hallazgos altos o críticos de Python. Ambos perfiles siguen bloqueados por el gate. [Aviso Debian](https://security-tracker.debian.org/tracker/CVE-2026-136270)

Los informes JSON de ambos perfiles están en `security-artifacts/evolution-min-vulnerabilities.json` y `security-artifacts/evolution-full-vulnerabilities.json`.

## Límites

El repositorio local carece de remoto. Queda pendiente ejecutar los workflows y confirmar que Dependabot genera un PR válido con el formato de lock actual. Staging, macOS, ARM64, un intérprete de otra serie, PostgreSQL 19 y pruebas cuantitativas de rendimiento quedan fuera del piloto. El proceso para ensayarlos está documentado. [Matriz](COMPATIBILITY.md) · [Guía](UPGRADING.md)
