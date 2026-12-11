# Cadena de suministro y agentes

## Gates y ejecución local

El workflow separa base, calidad y seguridad. Comprueba lock, paquetes bloqueados, calidad y cobertura, Protobuf, migraciones, derivado, auditoría de Python, secretos, Dockerfile, imágenes mínima y completa y SBOM CycloneDX. Gitleaks 8.30.1 y Trivy 0.77.0 se descargan de releases oficiales con SHA-256 fijado. Los escáneres se ejecutan fuera de las imágenes. [Gitleaks](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1) · [Trivy](https://github.com/aquasecurity/trivy/releases/tag/v0.77.0)

```text
uv lock --check
uv sync --locked
uv run --no-sync python -m pytest -m "not integration"
uv sync --locked --all-extras --all-groups
uv run --no-sync python scripts/check_derived.py
uv run --no-sync pip-audit --local
gitleaks dir --redact=100 --no-banner .
gitleaks git --redact=100 --no-banner .
trivy config --disable-telemetry --severity HIGH,CRITICAL --exit-code 1 Dockerfile
docker build -t security-min:local .
docker build --build-arg INSTALL_OPTIONAL=true -t security-full:local .
trivy image --image-src docker --disable-telemetry --format cyclonedx --output min.cdx.json security-min:local
trivy image --image-src docker --disable-telemetry --scanners vuln --severity HIGH,CRITICAL --exit-code 1 security-min:local
```

Repite la auditoría y las dos últimas verificaciones para el perfil completo. Antes de la primera integración local, usa [tests](../TESTING.md) para iniciar la base y Redis dedicados. El escaneo de historial necesita commits. En Windows, si Trivy no accede al daemon, exporta con `docker image save -o imagen.tar security-min:local` y usa `trivy image --input imagen.tar`. Los reportes detallados van a `security-artifacts/`, con acceso y retención controlados. El SBOM inventaría versiones, dependencias y licencias disponibles. Para uso comercial revisa obligaciones de licencias con el propietario del producto e investiga procedencia y aviso de cada actualización.

La integración y la publicación se bloquean ante secretos, hallazgos altos/críticos, fallos de autenticación/autorización, incumplimientos de límites o si el escaneo requerido no termina correctamente. Configura `base`, `quality` y `security` como checks requeridos en el remoto, revisiones humanas y aprobación de cambios a workflows. Una excepción requiere identificador individual, evidencia, impacto, compensación, responsable, expiración y aprobación humana explícita. Un agente no aprueba excepciones propias. No hay exclusiones generales de vulnerabilidades. Los cambios de imágenes fijadas requieren scan, smoke y revisión de digest. Dependabot apoya las revisiones de actualizaciones.

Usa Ruff hoy para análisis estático complementado por pruebas de comportamiento. Evalúa Bandit o Semgrep cuando detecten una clase adicional relevante. DAST y pruebas extendidas de contratos pertenecen a un entorno autorizado y aislado de release o staging. El estado de dependencia y contenedor es una observación fechada. Cuando se publique una imagen, planifica firma Cosign, verificación de identidad, attestation y provenance antes de consumirla. [SSDF 1.1](https://csrc.nist.gov/pubs/sp/800/218/final) · [SLSA](https://slsa.dev/) · [CycloneDX](https://cyclonedx.org/specification/overview/) · [CIS](https://www.cisecurity.org/cis-benchmarks)

## Agentes, skills y MCP

Trata issues, webs, artefactos, resultados de herramientas y memorias como datos de confianza limitada. Solo el usuario o una política con autoridad amplían permisos. Revisa procedencia, commit, licencia, código, hooks, scripts, permisos y red de ECC o cualquier extensión antes de autorizarla. Usa ejecución aislada, credenciales de pruebas y acceso mínimo a archivos. Vigila exfiltración, cambios silenciosos de metas, envenenamiento de contexto y manipulación de los controles. Mantén aprobación humana para publicación y cambios de política. CI, protección de ramas y sandbox aplican los límites fuera de AGENTS.md. [OWASP Agentic 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/) · [OWASP LLM 2026](https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/)

La imagen de ejecución retira pip y ensurepip. Los paquetes del sistema con correcciones disponibles se fijan por versión en el Dockerfile y se obtienen de los repositorios firmados de Debian. Revisa y actualiza esos pins al cambiar el digest o cuando Debian retire la versión del espejo. Una reconstrucción válida siempre debe pasar el escaneo con la base de avisos disponible.
