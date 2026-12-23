import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = {
    ".dockerignore",
    ".editorconfig",
    ".env.example",
    ".env.mis-cuentas.example",
    ".env.mis-cuentas.supabase.example",
    ".env.vercel.example",
    ".vercelignore",
    "asgi.py",
    ".gitattributes",
    ".gitignore",
    ".gitleaks.toml",
    ".python-version",
    "AGENTS.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "Dockerfile",
    "Makefile",
    "PLANS.md",
    "README.md",
    "SECURITY.md",
    "alembic.ini",
    "compose.yaml",
    "pyproject.toml",
    "uv.lock",
}
ROOT_DIRS = {
    ".github",
    "app",
    "config",
    "contracts",
    "docs",
    "migrations",
    "scripts",
    "tests",
}
EXAMPLE_PATHS = {
    "app/modules/tasks",
    "app/task_adapters.py",
    "app/generated",
    "app/grpc_server.py",
    "contracts/protobuf/tasks",
    "scripts/generate_proto.py",
    "scripts/grpc_client.py",
    "tests/integration/test_grpc.py",
    "tests/integration/test_grpc_tls.py",
    "tests/integration/test_transports.py",
    "tests/performance",
    "tests/e2e/test_sse.py",
    "tests/unit/test_tasks.py",
    "tests/contracts/test_tasks_contract.py",
    "tests/security/postgres_privileges.sql",
    "config/postgres/runtime-privileges.sql",
}


def replace(file: Path, pattern: str, replacement: str) -> None:
    source = file.read_text(encoding="utf-8")
    revised, count = re.subn(
        pattern, lambda _: replacement, source, count=1, flags=re.M
    )
    if count != 1:
        raise ValueError(
            f"Cannot update {file.name}: expected template section was not found"
        )
    file.write_text(revised, encoding="utf-8")


def without_example(root: Path, settings: argparse.Namespace) -> None:
    replace(root / ".env.example", "^APP_PROFILE=tasks$", "APP_PROFILE=ledger")
    replace(
        root / "app/main.py",
        r"^            if not settings.is_ledger:\n(?:                [^\n]*\n|\n)+",
        "",
    )
    replace(
        root / "app/main.py",
        r"^    else:\n        from app.task_adapters import register_tasks\n\n        register_tasks\(app, settings\)\n",
        "",
    )
    replace(
        root / "migrations/env.py",
        r"^from app.modules.tasks.models import Task\n\nassert Task.metadata is Base.metadata.+\n",
        "\n",
    )
    for name in ("API", "ARCHITECTURE", "CAPABILITIES", "GRAPHQL", "GRPC", "REALTIME"):
        guide = root / "docs" / f"{name}.md"
        if guide.is_file():
            original = guide.read_text(encoding="utf-8")
            guide.write_text(
                "> Referencia de la plantilla original. El ejemplo de tareas y sus "
                "transportes se retiraron de este producto.\n\n" + original,
                encoding="utf-8",
            )
    version = root / "migrations/versions/0001_baseline.py"
    version.parent.mkdir(parents=True, exist_ok=True)
    version.write_text(
        '"""Empty product baseline."""\n\n'
        'revision = "0001"\ndown_revision = None\nbranch_labels = None\ndepends_on = None\n\n\n'
        "def upgrade() -> None:\n    pass\n\n\ndef downgrade() -> None:\n    pass\n",
        encoding="utf-8",
    )
    replace(root / "compose.yaml", r"^  grpc:\n[\s\S]*?(?=^  redis:)", "")
    replace(root / "Makefile", r"^proto:\n\tuv run [^\n]+\n?", "")
    replace(root / "Makefile", r"migrate proto", "migrate")
    replace(
        root / "Makefile",
        "uv run --all-extras --group codegen",
        "uv run --extra observability",
    )
    workflow = root / ".github/workflows/ci.yml"
    replace(workflow, r"^      redis:\n(?:        [^\n]*\n)+", "")
    replace(workflow, r"^      TEST_REDIS_URL: [^\n]+\n", "")
    replace(
        workflow,
        "uv sync --locked --all-extras --all-groups",
        "uv sync --locked --extra observability",
    )
    replace(workflow, "docker build --build-arg INSTALL_OPTIONAL=true", "docker build")
    replace(
        root / "README.md",
        r"\A[\s\S]*\Z",
        f"# {settings.product}\n\n{settings.description}\n\n"
        "Configura `APP_ENV=local` en `.env`. Inicia PostgreSQL con `docker compose up -d db`, instala con `uv sync --locked` "
        "y aplica `uv run alembic --name ledger upgrade head`. Ejecuta `uv run python -m app` y consulta "
        "`/health/ready`. Usa [la guía de módulos](docs/CREATE_MODULE.md) para añadir funcionalidades.\n",
    )
    replace(
        root / "docs/PROJECT_STRUCTURE.md",
        r"\A[\s\S]*\Z",
        "# Organización\n\n`app/core` contiene infraestructura compartida. "
        "`app/modules` agrupa funcionalidades. `migrations` conserva la revisión inicial. "
        "Agrega nuevas funcionalidades siguiendo [la guía de módulos](CREATE_MODULE.md).\n",
    )


def write_provenance(work: Path, without_example: bool, uv: str) -> None:
    source = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    commit = None
    dirty = None
    git = shutil.which("git")
    if git and (ROOT / ".git").exists():
        revision = subprocess.run(
            [git, "rev-parse", "--verify", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if revision.returncode == 0:
            commit = revision.stdout.strip()
            status = subprocess.run(
                [git, "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True
            )
            if status.returncode == 0:
                dirty = bool(status.stdout)
    record = {
        "template": source["project"]["name"],
        "template_version": source["project"]["version"],
        "source_commit": commit,
        "source_dirty": dirty,
        "task_example": not without_example,
        "initial_capabilities": ["rest", "postgresql", "oidc"],
        "initial_enabled_extras": [],
        "python": (work / ".python-version").read_text(encoding="utf-8").strip(),
        "uv": subprocess.check_output([uv, "--version"], text=True).split()[1],
        "initial_lock_sha256": hashlib.sha256(
            (work / "uv.lock").read_bytes()
        ).hexdigest(),
    }
    (work / "template-origin.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a new product in an unused directory"
    )
    parser.add_argument("destination", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--product", required=True)
    parser.add_argument("--description", required=True)
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--without-example", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", args.name):
        parser.error("--name must be a lowercase kebab-case slug")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", args.version):
        parser.error("--version must use MAJOR.MINOR.PATCH")
    for value in (args.product, args.description):
        if not value.strip() or not value.isprintable():
            parser.error("Product and description must each fit on a single line")
    destination = args.destination.parent.resolve() / args.destination.name
    if destination == ROOT or ROOT in destination.parents:
        parser.error("Choose a destination outside the source repository")
    if (
        destination.exists()
        or destination.is_symlink()
        or not destination.parent.is_dir()
    ):
        parser.error("Destination must be unused and its parent directory must exist")
    print(
        f"{'Would create' if args.dry_run else 'Creating'} {destination} ({args.name} {args.version})"
    )
    print(f"Task example: {'removed' if args.without_example else 'included'}")
    if args.dry_run:
        return
    uv = shutil.which("uv")
    if not uv:
        parser.error("uv must be on PATH to regenerate the dependency lockfile")
    with TemporaryDirectory(
        prefix=".backend-bootstrap-", dir=destination.parent
    ) as stage:
        work = Path(stage) / "project"
        work.mkdir()
        files = [
            ROOT / name
            for name in ROOT_FILES
            if (ROOT / name).is_file() and not (ROOT / name).is_symlink()
        ]
        for name in ROOT_DIRS:
            folder = ROOT / name
            if not folder.is_dir() or folder.is_symlink() or folder.is_junction():
                continue
            for directory, subdirectories, names in folder.walk():
                subdirectories[:] = [
                    entry
                    for entry in subdirectories
                    if not entry.startswith(".")
                    and entry not in {"__pycache__", "htmlcov"}
                    and not (directory / entry).is_junction()
                ]
                for entry in names:
                    path = directory / entry
                    if (
                        not entry.startswith(".")
                        and entry != "coverage.xml"
                        and path.suffix
                        not in {
                            ".pyc",
                            ".pyo",
                            ".pem",
                            ".key",
                            ".p12",
                            ".pfx",
                            ".dump",
                            ".bak",
                            ".sqlite",
                            ".sqlite3",
                            ".zip",
                            ".tar",
                            ".gz",
                            ".tgz",
                            ".db",
                        }
                        and path.is_file()
                        and not path.is_symlink()
                    ):
                        files.append(path)
        excluded = (
            {*EXAMPLE_PATHS, "migrations/versions/0001_create_tasks.py"}
            if args.without_example
            else set()
        )
        for file in files:
            relative = file.relative_to(ROOT)
            if any(relative.is_relative_to(entry) for entry in excluded):
                continue
            target = work / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)
        for key, value in (
            ("name", args.name),
            ("description", args.description),
            ("version", args.version),
        ):
            replace(
                work / "pyproject.toml",
                rf'^{key} = ".*"$',
                f"{key} = {json.dumps(value, ensure_ascii=False)}",
            )
        replace(
            work / "app/core/config.py",
            r"^    app_name: str = .+$",
            f"    app_name: str = {json.dumps(args.product, ensure_ascii=False)}",
        )
        replace(
            work / "app/core/config.py",
            r"^    app_version: str = .+$",
            f"    app_version: str = {json.dumps(args.version)}",
        )
        replace(
            work / ".env.example",
            r"^APP_NAME=.+$",
            f"APP_NAME={json.dumps(args.product, ensure_ascii=False)}",
        )
        replace(
            work / ".env.example", r"^APP_VERSION=.+$", f"APP_VERSION={args.version}"
        )
        replace(
            work / "app/core/config.py",
            r"^    redis_channel: str = .+$",
            f"    redis_channel: str = {json.dumps(args.name + ':tasks:v1')}",
        )
        replace(
            work / "compose.yaml",
            r"^  REDIS_CHANNEL: \$\{REDIS_CHANNEL:-[^}\n]+\}$",
            f"  REDIS_CHANNEL: ${{REDIS_CHANNEL:-{args.name}:tasks:v1}}",
        )
        replace(
            work / ".env.example",
            r"^REDIS_CHANNEL=.+$",
            f"REDIS_CHANNEL={args.name}:tasks:v1",
        )
        replace(
            work / "compose.yaml",
            r"^  migrate:\n    image: .+$",
            f"  migrate:\n    image: {args.name}-migrate:{args.version}",
        )
        replace(
            work / "compose.yaml",
            r"^  backend:\n    image: .+$",
            f"  backend:\n    image: {args.name}:{args.version}",
        )
        if args.without_example:
            without_example(work, args)
        else:
            replace(work / "README.md", r"^# .+$", f"# {args.product}")
            replace(
                work / "compose.yaml",
                r"^  grpc:\n    profiles: \[\x22grpc\x22\]\n    image: .+$",
                f'  grpc:\n    profiles: ["grpc"]\n    image: {args.name}-grpc:{args.version}',
            )
        subprocess.run([uv, "lock"], cwd=work, check=True)
        subprocess.run([uv, "lock", "--check"], cwd=work, check=True)
        write_provenance(work, args.without_example, uv)
        if destination.exists() or destination.is_symlink():
            parser.error("Destination was created while generating the project")
        try:
            shutil.copytree(work, destination)
        except FileExistsError:
            parser.error("Destination was created while generating the project")


if __name__ == "__main__":
    main()
