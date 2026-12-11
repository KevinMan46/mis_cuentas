# Crear un módulo

1. Crea `app/modules/products/` con `__init__.py`. Decide rutas, reglas, permisos y estructura mínima.
2. Define contratos Pydantic y modelos SQLAlchemy cuando haya persistencia. Registra los modelos en `migrations/env.py`.
3. Coloca reglas y límites de transacción en el servicio. Mantén consultas simples allí y extrae un repositorio cuando facilite reutilizar filtros o mantener consultas complejas.
4. Registra el router con su prefijo y usa el principal autenticado. Aplica permisos del producto y propiedad en el servicio. Empieza por REST.
5. Genera la revisión con `uv run --no-sync alembic revision --autogenerate -m "create products"`. Revisa restricciones y downgrade. Aplica la revisión y ejecuta `alembic check` en la base de pruebas.
6. Prueba contratos, permisos, persistencia y reglas de dominio. Ejecuta Ruff, mypy sobre el módulo con los paquetes que importa y las pruebas enfocadas. Repite la [suite de la plantilla](TESTING.md) si el cambio cruza límites o adaptadores.

Por ejemplo, un endpoint de inventario pasa producto, cantidad y principal al servicio. El servicio verifica `inventory:write`, bloquea la fila, comprueba stock y guarda movimiento y cantidad en la misma transacción. El router convierte la respuesta a su contrato público. Si más adelante aparece gRPC, invoca ese mismo servicio. [Arquitectura](ARCHITECTURE.md) · [Desarrollo](DEVELOPMENT.md)
