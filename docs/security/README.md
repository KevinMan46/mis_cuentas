# Seguridad del proyecto

- [Modelo STRIDE](THREAT_MODEL.md) y [matriz ASVS](ASVS_MATRIX.md) para revisar límites y evidencias.
- [Identidad y configuración](../SECURITY.md) y [validación del despliegue](../PRODUCTION_CHECKLIST.md).
- [DevSecOps y agentes](SUPPLY_CHAIN.md) para escaneos, excepciones y actualizaciones.
- [Respuesta a incidentes](INCIDENT_RESPONSE.md) y [resultado del endurecimiento](SECURITY_REPORT.md).

Estándares consultados el 5 de diciembre de 2026. ASVS 5.0.0 estable, objetivo L2. Úsalos junto con [OWASP Top 10 2025](https://top10.owasp.org/2025/), [API Security Top 10 2023](https://api-security.owasp.org/editions/2023/en/0x00-header/), [Cheat Sheets](https://cheatsheetseries.owasp.org/), [WSTG](https://owasp.org/www-project-web-security-testing-guide/stable/) y [SAMM](https://owaspsamm.org/). Para identidad consulta [OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html), [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html), [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068.html) y [TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html). El contrato de token actual exige un claim específico del proveedor en el payload. [Descargas ASVS](https://asvs.owasp.org/downloads/)
