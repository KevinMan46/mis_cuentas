# Informe de preparación de Mis Cuentas

## Diagnóstico y cambios

La fábrica de FastAPI ya gestionaba lifespan, Argon2, Bearer, transacciones y cierre del motor. El perfil ledger evitaba crear Redis y el cliente OIDC. Faltaba exponer una instancia ASGI al constructor y se importaban adaptadores de tareas al arrancar ledger. La comprobación de base tenía tres segundos frente a cinco para conectar. CORS omitía X-Request-ID y permitía PUT innecesariamente. La cuota usaba siempre la dirección del peer. Al simular una excepción descubrimos que el middleware intentaba reprogramar un timeout ya cerrado, lo que interrumpía la respuesta 500.

- La nueva entrada ASGI lee exclusivamente variables del proceso y usa la fábrica existente. No hay nuevo protocolo, servicio, migración ni estado financiero en memoria. Los adaptadores tasks se importan solo en su perfil. El comando local y Docker conservan su arranque. Se mantiene el cierre por lifespan, aunque las conexiones de producción se cierran al terminar cada operación sin depender del shutdown.
- La configuración Vercel comprueba perfil, entorno, rol, puerto 6543, modo transaction, TLS y exclusión de credenciales administrativas. Preview exige staging. El operador debe garantizar que las credenciales de Preview y Production pertenezcan a bases diferentes. El modo production o staging de ledger requiere el rol ledger_runtime, también fuera de Vercel.
- Se mantiene el cálculo de saldos agregado en SQL, sin introducir consultas por cada fila. Se mantienen la paginación, los bloqueos, las sesiones independientes, el rollback y la precisión decimal. No hay caché financiera ni reintentos automáticos. El principal coste pendiente de medir es abrir conexiones TLS consecutivas para autenticar y ejecutar la operación. El login mantiene el bloqueo durante Argon2 para preservar la exclusión con el reset.
- La CA por defecto del ejemplo es system. El certificado del pooler real no fue inspeccionado. Se ofrece una CA pública PEM temporal y se mantiene la ruta local. Readiness espera hasta siete segundos con la configuración inicial. El límite interno es doce segundos. Los fallos operativos se devuelven sin DSN ni SQL.
- Se conservan las cabeceras de seguridad, se valida el proxy de plataforma para cuotas, se evita la redirección www del middleware y se restringen métodos CORS en ledger. Los logs incluyen método y plantilla del router sin valores de ruta. La respuesta genérica 500 funciona aun cuando la excepción sale del contexto de timeout.
- No se añadieron, actualizaron ni retiraron dependencias del proyecto. Se mantuvieron Python 3.15.2, uv.lock, Dockerfile e historiales. El ejemplo de Supabase estaba versionado, aunque el patrón .env.* también lo cubría. Se añadieron excepciones para los dos ejemplos y exclusiones de archivos sensibles. No se tocó .env personal.
- Se conservaron los workflows. Ya ejecutan pytest, preparan el rol de integración y ejecutan scripts/check.py. Ese script ahora incluye asgi.py en mypy. El generador de proyectos derivados también conserva los nuevos archivos de entrada.

## Evidencia de ejecución

| Prueba | Resultado |
| --- | --- |
| Antes del cambio | 73 pruebas completas aprobadas en Windows. Una ejecución preliminar con instalación mínima y sin filtro intentó probar servicios opcionales y falló. Se sincronizaron los extras y grupos antes de repetir. |
| Después del cambio | 97 aprobadas, sin omisiones, cobertura 92,54 % en Windows. PostgreSQL 17.6 en clúster temporal y Redis temporal para las pruebas de la plantilla. |
| Linux x86-64 en WSL | uv sync --locked y selección mínima de CI con 77 aprobadas, 2 omitidas por falta de gRPC y OpenTelemetry SDK, 18 excluidas por el filtro. Se corrigió una prueba que suponía que OpenSSL precargaba las raíces del sistema. |
| Calidad | Ruff, formato, mypy estricto en 52 archivos, Protobuf, verificación de versiones y lock aprobados con uv 0.13.10 aislado. Proyecto derivado con 19 pruebas aprobadas. |
| SQL y sesiones | Alembic check sin diferencias y scripts de privilegios correctos en las dos bases desechables. Dos instancias compartieron sesiones, las conexiones abiertas y cerradas coincidieron y la revocación fue efectiva. |
| TLS de laboratorio | libpq 18.4 en Windows. CA sintética confiada mediante SSL_CERT_FILE con system, archivo directo y PEM devolvieron 200 en ready. Host incorrecto devolvió 503. Login, CRUD y saldos con el rol restringido pasaron bajo TLS. |
| Contrato | Comparación completa del JSON OpenAPI de ledger, idéntico antes y después en las 14 rutas, incluidas las de salud. Angular no se ejecutó ni se modificó. |
| ASGI | Arranque de Uvicorn en Windows con selector y base inaccesible. Live 200, ready 503. Pruebas de dos ciclos de lifespan, concurrencia, cabeceras, CORS, límites, errores y secretos. |
| Constructor oficial local | @vercel/python 45.0.0 y @vercel/build-utils 15.17.0 en copia aislada Linux, FastAPI, Python 3.15, uv 0.13.10 y UV_NO_DEFAULT_GROUPS=1. Una función y 3896 archivos, unos 125 MiB de disco. Se importó el artefacto con Python -S y su directorio _vendor. Lifespan y live 200 correctos. Sin pytest, mypy, Ruff, Redis, Strawberry ni gRPC. |
| Binarios | Instalación Linux de producción sin compilar paquetes desde fuentes. Funcionaron psycopg binary con libpq 18.6, SQLAlchemy 2.1.9, greenlet 3.5.6, pydantic-core 2.50.5 y Argon2. cryptography se instaló desde wheel. |
| Seguridad | pip-audit sin vulnerabilidades conocidas. Gitleaks sin hallazgos en historial y árbol. Trivy no encontró configuración alta o crítica en Dockerfile con reglas integradas. La descarga de reglas externas falló por el gestor de credenciales de Docker. |

Se evaluó la CLI 69.8.0 y se usó su búsqueda documental. El comando build de la CLI puede solicitar el enlace o la descarga de configuración del proyecto. Se invocó directamente el constructor oficial, sin cuenta ni proyecto remoto, con una copia filtrada mediante patrones de exclusión. No se comprobó el proceso remoto de carga por Git o CLI. Las herramientas de laboratorio se instalaron fuera del repositorio.

## Publicación posterior

Consulta [la guía de despliegue](VERCEL_DEPLOYMENT.md) para los valores exactos de Production, Preview y Development, el dashboard, comandos de PowerShell, pasos de migración y el procedimiento de recuperación. Para Git, solo cuando decidas publicar, revisa primero los archivos locales y elige únicamente los de este informe. El push puede activar la integración nativa si ya existe.

```powershell
git status --short
git diff --check
git diff
git add -- .env.vercel.example .vercelignore asgi.py docs/VERCEL_DEPLOYMENT.md docs/VERCEL_READINESS.md tests/unit/test_vercel.py
git add -p
git diff --cached
git commit -m "Prepare FastAPI ledger for Vercel Hobby"
git push -u origin feature/vercel-deployment
```

## Inventario

### Creados

- `.env.vercel.example`
- `.vercelignore`
- `asgi.py`
- `docs/VERCEL_DEPLOYMENT.md`
- `docs/VERCEL_READINESS.md`
- `tests/unit/test_vercel.py`

### Modificados

- `.gitignore`
- `PLANS.md`
- `README.md`
- `app/core/config.py`
- `app/core/database.py`
- `app/core/dependencies.py`
- `app/core/middleware.py`
- `app/core/runtime.py`
- `app/main.py`
- `app/modules/health/router.py`
- `docs/SUPABASE_SETUP.md`
- `docs/TESTING.md`
- `docs/security/ASVS_MATRIX.md`
- `docs/security/THREAT_MODEL.md`
- `pyproject.toml`
- `scripts/bootstrap.py`
- `scripts/check.py`
- `tests/integration/test_ledger.py`

No se eliminaron archivos.

## Estado de preparación para Vercel

| Componente | Estado | Alcance |
| --- | --- | --- |
| ASGI, lifespan, validadores, FastAPI, SQL y autenticación | Verificado localmente | Pruebas automatizadas Windows y selección mínima Linux |
| Builder Python y binarios | Verificado localmente | Artefacto Linux de laboratorio, sin despliegue |
| Supabase Transaction Pooler y TLS | Implementado y pendiente de validación en Vercel | Comprobar emisor real, DNS, rol y concurrencia |
| Cabeceras, IP, CORS, rewrite y cuota por proceso | Implementado y pendiente de validación en Vercel | Verificar proxy y dominio real desde Angular |
| Región iad1, importación, secretos, firewall, rendimiento y rollback | Pendiente | Decisión y pruebas del propietario después de publicar |
| Imágenes Docker, SBOM y escaneo de imágenes | Bloqueado | Docker Desktop sin motor disponible en esta sesión |
