# REST

El prefijo de negocio es `/api/v1`. Las rutas de tareas requieren un access token válido y los permisos indicados. Un recurso que pertenece a otra identidad responde 404.

| Método y ruta | Permiso | Resultado |
| --- | --- | --- |
| POST `/api/v1/tasks` | tasks:write | 201 con la tarea |
| GET `/api/v1/tasks` | tasks:read | Página por propietario |
| GET `/api/v1/tasks/{task_id}` | tasks:read | Tarea individual |
| PATCH `/api/v1/tasks/{task_id}` | tasks:write | Modifica título o descripción |
| PUT `/api/v1/tasks/{task_id}/status` | tasks:write | Aplica una transición |
| DELETE `/api/v1/tasks/{task_id}` | tasks:write | 204 |

El listado admite `status`, `sort` (created_at, -created_at, title, -title), `limit` (1–100) y `offset` (0–10 000). Usa `next_offset` para avanzar. El título se recorta y acepta hasta 200 caracteres. `description: null` la elimina. Una tarea empieza como `pending`, puede pasar a `in_progress`, volver a `pending` o completar como `done`. Repetir el mismo estado conserva el resultado.

Los errores devuelven Problem Details con `code` y `request_id`. El cliente puede enviar un UUID en `X-Correlation-ID`. Consulta Swagger y ReDoc cuando `DOCS_ENABLED=true`.
