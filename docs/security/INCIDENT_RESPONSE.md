# Vulnerabilidades e incidentes

Recibe reportes por el canal privado indicado en [SECURITY.md](../../SECURITY.md). Confirma alcance y exposición, reproduce de forma defensiva en un entorno aislado y asigna responsable y prioridad. Preserva artefactos y logs con acceso limitado. Evita llevar tokens, volcados o datos personales a issues y chats públicos.

1. Contén el incidente. Aísla credenciales, integraciones y artefactos afectados. Rota secretos y claves según el alcance. Para tokens autocontenidos, coordina cambio de claves, caducidad de cachés y cierre de conexiones cuando se necesite revocación rápida.
2. Corrige con revisión independiente. Comprueba dependencias, migrations, configuración y escenarios negativos. Genera un release identificado con SBOM y evidencia de pruebas.
3. Recupera. Verifica imágenes, actualiza productos derivados afectados y confirma recuperación en el entorno. Comunica impacto al canal designado.
4. Registra cronología, causa, indicadores, controles compensatorios y mejoras. Si hay datos regulados, eleva obligaciones de notificación, retención y acceso al equipo responsable.

Cada producto define SLA de respuesta, inventario de activos, responsables, privacidad y requisitos sectoriales. Evalúa controles adicionales de ASVS L3 para operaciones sensibles según su amenaza y obligaciones.
