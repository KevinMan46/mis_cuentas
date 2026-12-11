import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "app"


def imports(file: Path) -> set[str]:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    imported: set[str] = set()
    package = ("app", *file.parent.relative_to(ROOT).parts)
    for item in ast.walk(tree):
        if isinstance(item, ast.Import):
            imported.update(alias.name for alias in item.names)
        elif isinstance(item, ast.ImportFrom):
            relative = package[: len(package) - item.level + 1] if item.level else ()
            base = ".".join((*relative, item.module) if item.module else relative)
            imported.add(base)
            imported.update(f"{base}.{alias.name}" for alias in item.names)
    return imported


def test_core_and_business_import_boundaries() -> None:
    for file in (ROOT / "core").glob("*.py"):
        assert all(not name.startswith("app.modules.") for name in imports(file)), file
    for module in (ROOT / "modules").iterdir():
        if not module.is_dir() or module.name.startswith("_"):
            continue
        for file in module.glob("*.py"):
            assert all(
                not name.startswith("app.modules.") or name.split(".")[2] == module.name
                for name in imports(file)
            ), file
        for name in ("models", "schemas", "repository", "service"):
            file = module / f"{name}.py"
            if file.exists():
                forbidden = {
                    "fastapi",
                    "starlette",
                    "strawberry",
                    "graphql",
                    "grpc",
                    "google.protobuf",
                    "redis",
                    "jwt",
                    "cryptography",
                    "opentelemetry",
                    "httpx",
                    "app.core.security",
                    "app.generated",
                }
                violations = {
                    name
                    for name in imports(file)
                    if any(
                        name == prefix or name.startswith(prefix + ".")
                        for prefix in forbidden
                    )
                }
                assert not violations, (file, violations)


def test_internal_imports_are_acyclic() -> None:
    files = {
        ".".join(("app", *file.relative_to(ROOT).with_suffix("").parts)): file
        for file in ROOT.rglob("*.py")
        if "generated" not in file.parts and file.name != "__init__.py"
    }
    active: list[str] = []
    visited: set[str] = set()

    def visit(module: str) -> None:
        assert module not in active, " -> ".join([*active, module])
        if module in visited:
            return
        active.append(module)
        for dependency in imports(files[module]) & files.keys():
            visit(dependency)
        active.pop()
        visited.add(module)

    for module in files:
        visit(module)
