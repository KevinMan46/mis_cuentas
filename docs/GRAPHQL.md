# GraphQL

Instala `uv sync --locked --extra graphql` y configura `GRAPHQL_ENABLED=true` para habilitar POST `/graphql`. Adjunta `Authorization: Bearer <token>`. GraphiQL y la introspección se habilitan por separado en local y testing.

```graphql
query { tasks(limit: 10) { items { id title status } nextOffset } }

mutation { createTask(data: { title: "Revisar el contrato" }) { id title } }

mutation ChangeState($id: UUID!) {
  transitionTask(id: $id, status: IN_PROGRESS) { id status }
}
```

El endpoint admite una operación por petición, hasta ocho alias, 50 campos y profundidad máxima de cinco. Las expansiones de fragmentos con nombre están deshabilitadas. La paginación limita el costo de los listados. El listado usa una consulta sin carga por elemento. Usa DataLoader si incorporas relaciones que producen consultas repetidas.

Para componer el esquema, expón tipos de cada módulo, incorpóralos al esquema raíz y llama al servicio desde el contexto autenticado. Devuelve errores de negocio con `extensions.code`. Mantén los errores internos y los datos sensibles fuera de la respuesta.

POST requiere credenciales válidas antes de ejecutar GraphQL. Sin ellas responde HTTP 401. Strawberry conserva los errores de ejecución para operaciones autenticadas. Cada listado consume un coste conservador de 100 y el presupuesto total de selección es 250. El endpoint HTTP excluye el transporte WebSocket de Strawberry.
