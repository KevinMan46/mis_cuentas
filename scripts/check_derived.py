import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    if not (ROOT / "app/modules/tasks").is_dir():
        return
    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("uv is required on PATH for the derived project check")
    environment = os.environ.copy()
    environment.pop("VIRTUAL_ENV", None)
    environment.pop("UV_PROJECT_ENVIRONMENT", None)
    with TemporaryDirectory(prefix="backend-derived-check-") as directory:
        destination = Path(directory) / "product"
        subprocess.run(
            [
                sys.executable,
                "scripts/bootstrap.py",
                str(destination),
                "--name",
                "derived-security-check",
                "--product",
                "Derived Security Check",
                "--description",
                "Isolated security check",
                "--without-example",
            ],
            cwd=ROOT,
            env=environment,
            check=True,
        )
        for name in (
            ".gitleaks.toml",
            ".github/workflows/ci.yml",
            "docs/security/THREAT_MODEL.md",
            "AGENTS.md",
            ".github/workflows/compatibility.yml",
            "scripts/check_versions.py",
        ):
            if not (destination / name).is_file():
                raise SystemExit(f"Derived security control missing: {name}")
        provenance = json.loads(
            (destination / "template-origin.json").read_text(encoding="utf-8")
        )
        if provenance["task_example"] or provenance["initial_enabled_extras"]:
            raise SystemExit("Unexpected capabilities in the derived project origin")
        digest = hashlib.sha256((destination / "uv.lock").read_bytes()).hexdigest()
        if provenance["initial_lock_sha256"] != digest:
            raise SystemExit(
                "Derived project origin points to a different initial lock"
            )
        subprocess.run(
            [uv, "sync", "--locked"], cwd=destination, env=environment, check=True
        )
        subprocess.run(
            [uv, "run", "--no-sync", "python", "scripts/check_versions.py"],
            cwd=destination,
            env=environment,
            check=True,
        )
        subprocess.run(
            [
                uv,
                "run",
                "--no-sync",
                "python",
                "-m",
                "pytest",
                "-q",
                "tests/security/test_policy.py",
                "tests/architecture",
                "tests/contracts",
            ],
            cwd=destination,
            env=environment,
            check=True,
        )


if __name__ == "__main__":
    main()
