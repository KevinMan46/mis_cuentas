# Mis Cuentas

El administrador registra personas en `clients`, sus cuentas en `accounts` y cada entrada o salida en `inputs`. Cada cuenta pertenece a un cliente y cada movimiento a una cuenta. Se usa una sola moneda para todo el registro, con dos decimales. Al guardar un encargo de 100 registra `"-100.00"`. Si devuelves 25, registra `"25.00"`. Con un monto inicial de cero, el saldo queda en `"-75.00"` y todavía le debes 75 a esa persona. Si el saldo resulta positivo, la persona te debe el importe mostrado.

## Preparar MariaDB 11.8

1. Para empezar vacío, crea la base con `CREATE DATABASE mis_cuentas CHARACTER SET utf8mb4;`. Para reutilizar Laravel, trabaja primero en una copia de la base existente y selecciona el nombre de esa base en `DATABASE_URL`.
2. Copia [el ejemplo de configuración](../.env.mis-cuentas.example) a `.env` y completa la conexión. Codifica caracteres reservados de la contraseña en la URL. Instala el extra del driver con `uv sync --locked --extra mariadb`.
3. Corre `uv run --no-sync alembic --name ledger upgrade head` con la conexión del usuario de migraciones. La revisión valida los tipos de las columnas y las claves foráneas de las tablas existentes. Conserva los IDs, movimientos y tablas auxiliares de Laravel. MariaDB puede confirmar DDL por separado, así que para revertir la adopción se usa el respaldo previo.
4. Si prefieres instalar la base vacía desde un cliente SQL, ejecuta [schema.sql](../config/mariadb/schema.sql) una vez en la base seleccionada. Incluye el registro de la revisión de Alembic. Para bases existentes usa la migración en línea para validar el esquema antes de adoptarlo.
5. Configura la conexión de la API con un usuario dedicado. En el ejemplo, sustituye la contraseña y ajusta el host a la interfaz desde la que conecta la API.

```sql
CREATE USER 'mis_cuentas_app'@'127.0.0.1' IDENTIFIED BY '<contraseña propia>';
GRANT SELECT, INSERT, UPDATE, DELETE ON mis_cuentas.clients TO 'mis_cuentas_app'@'127.0.0.1';
GRANT SELECT, INSERT, UPDATE, DELETE ON mis_cuentas.accounts TO 'mis_cuentas_app'@'127.0.0.1';
GRANT SELECT, INSERT, UPDATE, DELETE ON mis_cuentas.inputs TO 'mis_cuentas_app'@'127.0.0.1';
GRANT SELECT ON mis_cuentas.ledger_admin TO 'mis_cuentas_app'@'127.0.0.1';
GRANT SELECT, INSERT, DELETE ON mis_cuentas.ledger_sessions TO 'mis_cuentas_app'@'127.0.0.1';
```

Fuera de local y pruebas, publica la API por HTTPS, configura la CA de MariaDB en `DATABASE_TLS_CA` y usa `REQUIRE SSL` en la cuenta de la aplicación.

## Iniciar sesión como administrador

1. Después de aplicar la migración, ejecuta `uv run --no-sync python -m app.modules.ledger.admin admin` con la conexión del usuario de migraciones. Puedes sustituir `admin` por el usuario que quieras. El comando pide la contraseña dos veces sin mostrarla y requiere entre 12 y 128 caracteres. Si necesitas cambiarla, ejecuta el comando con el mismo usuario seguido de `--reset`. Eso revoca las sesiones existentes.
2. Inicia la API con `uv run --no-sync python -m app` y abre [Swagger](http://localhost:8000/docs).
3. En `POST /api/v1/auth/login`, pulsa **Try it out** y envía un cuerpo JSON con los campos `username` y `password`. Copia el valor de `access_token` y pégalo en **Authorize**. Llama a `GET /api/v1/auth/me` para verificar que estás autenticado.

Para otro cliente HTTP, envía el `access_token` en `Authorization: Bearer <token>`. Las sesiones vencen tras una hora. `POST /api/v1/auth/logout` revoca la sesión que hiciste llegar con esa cabecera. El administrador tiene acceso a todos los registros de clientes. El login admite hasta diez solicitudes por minuto por IP y proceso.

## Endpoints

Importa la [colección de Postman](postman/Mis-Cuentas.postman_collection.json). En **Variables** completa `username` y `password` y ajusta `base_url` si usas otro puerto. Ejecuta **Iniciar sesión** para que Postman guarde el token.

Para consultar un cliente existente, copia su `id` desde **Listar clientes** a **Params → Path Variables → client_id** en **Consultar cliente por ID**. Usa el mismo campo `client_id`, `account_id` o `input_id` que aparece en la URL de cada petición individual. Los campos empiezan vacíos. Las peticiones de borrado usan el ID que completes.

Para probar el flujo completo con datos de ejemplo, selecciona solo **Flujo automático de prueba** en Collection Runner. Esa carpeta guarda los IDs de los registros que crea y los elimina al terminar.

Las rutas de negocio usan el prefijo `/api/v1` y requieren una sesión del administrador local.

| Método | Ruta | Operación |
| --- | --- | --- |
| POST | `/auth/login` | Recibe usuario y contraseña y abre una sesión. |
| GET | `/auth/me` | Verifica la sesión y devuelve el identificador del administrador y el vencimiento del token. |
| POST | `/auth/logout` | Cierra la sesión actual. |
| GET, POST | `/clients` | Lista o crea clientes. |
| GET, PATCH, DELETE | `/clients/{client_id}` | Consulta, edita o elimina un cliente. |
| GET | `/clients/{client_id}/balance` | Suma los saldos de todas las cuentas del cliente. |
| GET, POST | `/clients/{client_id}/accounts` | Lista las cuentas del cliente o crea una. |
| GET | `/accounts` | Lista todas las cuentas con su saldo. |
| GET, PATCH, DELETE | `/accounts/{account_id}` | Consulta con saldo, edita o elimina una cuenta. |
| GET | `/clients/{client_id}/inputs` | Lista los movimientos de todas las cuentas del cliente. |
| GET, POST | `/accounts/{account_id}/inputs` | Lista los movimientos de una cuenta o crea uno. |
| GET, PATCH, DELETE | `/inputs/{input_id}` | Consulta, edita o elimina un movimiento. |

Los listados devuelven `items` y `next_before_id`. Empieza con `limit` entre 1 y 100 (por defecto 50). Si `next_before_id` trae un valor, envíalo como `before_id` para la siguiente página. El orden es por ID descendente. Los movimientos exponen `created_at` y `updated_at` en UTC. Las filas importadas pueden tener fechas nulas.

| Acción | Ejemplo de cuerpo JSON |
| --- | --- |
| Crear cliente | `{"first_name":"Ana","last_name":"Pérez","phone":"+51 555 0100"}` |
| Crear cuenta | `{"initial_amount":"0.00","account_desc":"Encargos de Ana"}` |
| Registrar un encargo | `{"input_amount":"-100.00","input_desc":"Dinero recibido"}` |
| Registrar una devolución | `{"input_amount":"25.00","input_desc":"Devolución parcial"}` |
| Corregir un movimiento | `{"input_amount":"20.00"}` |

El saldo de una cuenta es `initial_amount + SUM(input_amount)`. El monto inicial se puede omitir y vale cero por defecto. Se puede corregir por `PATCH` y aparece por separado en la cuenta. Los movimientos deben tener un importe distinto de cero. Usa cadenas para enviar importes con precisión decimal. La API devuelve importes como cadenas con dos decimales. Los campos opcionales `phone`, `account_desc` e `input_desc` se pueden limpiar con `null`.

Un `DELETE` de movimiento lo borra definitivamente y el saldo se recalcula. El borrado de clientes con cuentas o de cuentas con movimientos devuelve `409`. Si la respuesta de un `POST` se pierde, revisa el listado antes de reenviarlo, ya que cada `POST` exitoso crea un registro nuevo.

## Verificación local

En una base temporal, aplica la migración y establece `TEST_LEDGER_DATABASE_URL` con la URL de esa base. Ejecuta `uv run --no-sync python -m pytest tests/integration/test_ledger.py`. Las pruebas crean y borran filas de ejemplo.
