import argparse
import asyncio
import os
from pathlib import Path

import grpc

from app.generated.protobuf import tasks_pb2, tasks_pb2_grpc


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("task_id")
    parser.add_argument("--target", default="127.0.0.1:50051")
    parser.add_argument("--ca", type=Path)
    parser.add_argument("--insecure-local", action="store_true")
    args = parser.parse_args()
    if args.insecure_local:
        if args.target.rsplit(":", 1)[0] not in {"127.0.0.1", "localhost", "[::1]"}:
            parser.error("Cleartext gRPC is limited to loopback")
        channel = grpc.aio.insecure_channel(args.target)
    else:
        channel = grpc.aio.secure_channel(
            args.target,
            grpc.ssl_channel_credentials(args.ca.read_bytes() if args.ca else None),
        )
    async with channel:
        result = await tasks_pb2_grpc.TaskServiceStub(channel).GetTask(
            tasks_pb2.GetTaskRequest(id=args.task_id),
            metadata=(("authorization", f"Bearer {os.environ['ACCESS_TOKEN']}"),),
            timeout=5,
        )
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
