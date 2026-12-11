import argparse
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "app/generated/protobuf"
CONTRACT = Path("contracts/protobuf/tasks/v1")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    with TemporaryDirectory() as temporary:
        target = Path(temporary)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "grpc_tools.protoc",
                "-Iapp/generated/protobuf=" + CONTRACT.as_posix(),
                f"--python_out={target}",
                f"--pyi_out={target}",
                f"--grpc_python_out={target}",
                (CONTRACT / "tasks.proto").as_posix(),
            ],
            cwd=ROOT,
            check=True,
        )
        for generated in sorted((target / "app/generated/protobuf").iterdir()):
            destination = OUTPUT / generated.name
            if check:
                if (
                    not destination.exists()
                    or destination.read_bytes() != generated.read_bytes()
                ):
                    raise SystemExit(f"Regenerate {destination.relative_to(ROOT)}")
            else:
                destination.write_bytes(generated.read_bytes())


if __name__ == "__main__":
    main()
