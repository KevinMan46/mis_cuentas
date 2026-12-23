import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-python", action="store_true")
    candidate_python = parser.parse_args().candidate_python
    versions: tuple[str, ...] = ("scripts/check_versions.py",)
    if candidate_python:
        versions += ("--candidate-python",)
    commands = [
        versions,
        ("ruff", "check", "."),
        ("ruff", "format", "--check", "."),
        ("mypy", "asgi.py", "app", "scripts", "migrations"),
    ]
    if (ROOT / "scripts/generate_proto.py").is_file():
        commands.append(("scripts/generate_proto.py", "--check"))
    commands.append(
        ("-m", "pytest", "--cov=app", "--cov-report=term", "--cov-report=xml")
    )
    for command in commands:
        args = command if command[0].startswith(("-", "scripts/")) else ("-m", *command)
        subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
