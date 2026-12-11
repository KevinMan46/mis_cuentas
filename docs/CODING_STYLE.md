# Estilo

Usa nombres de código y contratos en inglés y documentación general en español. Aplica `snake_case` a funciones y módulos, `PascalCase` a clases y `UPPER_CASE` a constantes. Usa tipos concretos, dependencias explícitas y excepciones de negocio independientes del transporte.

Ejecuta `uv run ruff check .`, `uv run ruff format .` y `uv run --all-extras mypy app scripts migrations`. El código Protobuf se actualiza mediante el generador. Las pruebas deben ejercitar reglas, contratos o condiciones de fallo observables.
