# Historial

## Sin publicar

- Parches de glibc en la imagen y asignaciones explícitas de ámbito de roles en el realm de desarrollo.
- Inventario generado, coherencia de pines y pipeline aislado de compatibilidad.
- Pruebas de contratos y límites de negocio, procedencia del bootstrap y procedimientos de recuperación.

- Entorno explícito, autenticación privada por defecto y validación acotada de OIDC/JWKS.
- Cuotas de streams, readiness gRPC, límites SQL y aislamiento de contenedores.
- Gates de escaneo y SBOM, modelo STRIDE, matriz ASVS y prueba de seguridad del derivado.

- Se documenta el perfil mínimo, los extras, el uso con agentes y las comprobaciones previas a producción.
- La suite rápida admite la instalación sin extras. Docker permite elegir extras y mantiene una imagen base separada para migraciones.
- Bootstrap protege la copia frente a artefactos locales y ajusta CI y referencias al retirar el ejemplo.

## 0.1.0

Plantilla inicial con PostgreSQL, OIDC y un módulo reutilizable de tareas. Incluye perfiles opcionales, pruebas y automatización de calidad.
