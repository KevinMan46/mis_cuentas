# gRPC

Instala `uv sync --locked --extra grpc`, configura `GRPC_ENABLED=true` y ejecuta `uv run --extra grpc python -m app.grpc_server`. En Compose usa el perfil `grpc`. El proceso escucha en 50051 por defecto y ofrece los RPC unarios `GetTask`, `CreateTask` y el protocolo estándar de salud. En desarrollo local, usa `uv run --extra grpc python -m scripts.grpc_client UUID --insecure-local` con `ACCESS_TOKEN` configurado.

Los clientes deben propagar un deadline. El ejemplo usa cinco segundos. El servidor rechaza mensajes de más de 16 KiB y comprueba firma, roles y propiedad. Configura `GRPC_CERT` y `GRPC_KEY` para TLS. Configura también `GRPC_CLIENT_CA` para mTLS. El cliente admite `--ca` para una CA propia.

Genera el código Python con `uv run --group codegen python scripts/generate_proto.py`. Para Go instala `protoc-gen-go` y `protoc-gen-go-grpc`, configura el mapeo `Mtasks.proto` de ambos plugins para el paquete consumidor y usa `--go_out` y `--go-grpc_out`. Para Java instala el plugin grpc-java y configura la generación `java` y `grpc-java` en Maven o Gradle. En ambos casos usa `contracts/protobuf/tasks/v1` como raíz y conserva el paquete del contrato.

Para cambios compatibles agrega campos opcionales y reserva número y nombre de campos eliminados. Para un cambio incompatible publica otro paquete, por ejemplo `tasks.v2`, y mantiene ambos durante la migración. Cuando incorpores streaming define límites, backpressure, cancelación y semántica de reintentos antes de exponer el contrato.

El único RPC público de infraestructura es `grpc.health.v1.Health/Check`. Un servicio vacío comprueba liveness. El nombre `tasks.v1.TaskService` comprueba PostgreSQL y devuelve el estado de readiness. `Watch` y streaming no implementado se rechazan. Limita conexiones y aplica cuotas distribuidas en el balanceador. La rotación de certificados exige recrear o reiniciar el servidor con material válido.
