import argparse
import re
import subprocess
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
DIGEST = r"@sha256:[a-f0-9]{64}"
IMAGE = r"(?P<version>[0-9]+(?:\.[0-9]+){1,2})[^\s@]*" + DIGEST


def image_references(file: Path, prefix: str, repository: str) -> dict[str, str]:
    source = file.read_text(encoding="utf-8")
    pattern = rf"^{prefix}(?P<reference>{re.escape(repository)}:{IMAGE})(?=\s|$)"
    return {
        match["reference"]: match["version"]
        for match in re.finditer(pattern, source, re.M)
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify the stack and show resolved versions"
    )
    parser.add_argument("--inventory", action="store_true")
    parser.add_argument(
        "--candidate-python",
        action="store_true",
        help="Allow the isolated Python trial to run ahead of the stable Docker image",
    )
    options = parser.parse_args()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    pinned = Version((ROOT / ".python-version").read_text(encoding="utf-8").strip())
    running = Version(
        ".".join(map(str, sys.version_info[:3]))
        + {
            "alpha": f"a{sys.version_info.serial}",
            "beta": f"b{sys.version_info.serial}",
            "candidate": f"rc{sys.version_info.serial}",
            "final": "",
        }[sys.version_info.releaselevel]
    )
    dockerfile = ROOT / "Dockerfile"
    compose = ROOT / "compose.yaml"
    ci = ROOT / ".github/workflows/ci.yml"
    docker = dockerfile.read_text(encoding="utf-8")
    python_images = image_references(dockerfile, "FROM +", "python")
    uv_images = image_references(dockerfile, "FROM +", "ghcr.io/astral-sh/uv")
    pins = {"Python": str(pinned)}
    issues: list[str] = []
    checks = (
        (running == pinned, f"Running Python {running}, expected {pinned}"),
        (
            pinned
            in SpecifierSet(project["project"]["requires-python"], prereleases=True),
            ".python-version must satisfy project.requires-python",
        ),
        (
            pinned in SpecifierSet(lock["requires-python"], prereleases=True),
            ".python-version must satisfy the lockfile Python range",
        ),
        (
            len(python_images) == 1
            and bool(
                re.search(
                    rf"^FROM +python:[^\n]+{DIGEST} AS python-base$",
                    docker,
                    re.M,
                )
            ),
            "Dockerfile must define one digest-pinned Python base",
        ),
        (
            options.candidate_python or set(python_images.values()) == {str(pinned)},
            "Stable Docker Python must match .python-version",
        ),
    )
    issues.extend(message for passed, message in checks if not passed)

    target = project["tool"]["ruff"]["target-version"]
    target_match = re.fullmatch(r"py(\d)(\d+)", target)
    stable_python = Version(next(iter(python_images.values()), str(pinned)))
    if (
        not target_match
        or tuple(map(int, target_match.groups())) > stable_python.release[:2]
    ):
        issues.append("Ruff cannot target a Python minor newer than the stable image")
    mypy_target = project["tool"]["mypy"].get("python_version")
    if (
        mypy_target is not None
        and Version(mypy_target).release[:2] > stable_python.release[:2]
    ):
        issues.append("mypy cannot target a Python minor newer than the stable image")

    if len(uv_images) != 1:
        issues.append("Dockerfile must define one digest-pinned uv image")
    else:
        uv = next(iter(uv_images.values()))
        pins["uv"] = uv
        installed_uv = subprocess.check_output(["uv", "--version"], text=True).split()[
            1
        ]
        if installed_uv != uv:
            issues.append(f"Running uv {installed_uv}, expected {uv}")
        workflow_sources = {
            file.name: file.read_text(encoding="utf-8")
            for file in ci.parent.glob("*.yml")
        }
        for workflow, source in workflow_sources.items():
            steps = re.findall(
                r"^([ ]*)- uses: astral-sh/setup-uv@[^\n]+\n((?:\1  [^\n]+\n)*)",
                source,
                re.M,
            )
            if any(
                not re.search(rf'^ +version: "?{re.escape(uv)}"?$', body, re.M)
                for _, body in steps
            ):
                issues.append(f"{workflow}: setup-uv must use {uv}")
            if "actions/setup-python@" in source and source.count(
                "actions/setup-python@"
            ) != len(
                re.findall(
                    r"^ +python-version-file: (?:candidate/)?\.python-version$",
                    source,
                    re.M,
                )
            ):
                issues.append(f"{workflow}: setup-python must read .python-version")

    for repository in (
        "postgres",
        "redis",
        "quay.io/keycloak/keycloak",
        "otel/opentelemetry-collector",
    ):
        images = image_references(compose, " +image: +", repository)
        if len(images) != 1:
            issues.append(f"Compose must define one pinned {repository} image")
            continue
        pins[repository] = next(iter(images.values()))
        ci_images = image_references(ci, " +image: +", repository)
        redis_ci = repository == "redis" and (ROOT / "app/modules/tasks").is_dir()
        if (ci_images or repository == "postgres" or redis_ci) and ci_images != images:
            issues.append(f"CI and Compose must pin the same {repository} image")

    if issues:
        raise SystemExit("\n".join(issues))
    subprocess.run(["uv", "lock", "--check"], cwd=ROOT, check=True)
    if not options.inventory:
        return

    resolved: defaultdict[str, set[str]] = defaultdict(set)
    for package in lock["package"]:
        resolved[package["name"]].add(package["version"])
    extras = project["project"]["optional-dependencies"]
    declarations = [
        ("runtime", project["project"]["dependencies"]),
        *((f"extra:{name}", values) for name, values in extras.items()),
        *(
            (f"group:{name}", values)
            for name, values in project["dependency-groups"].items()
        ),
    ]
    for name, version in pins.items():
        print(f"{name:35} {version}")
    direct = {project["project"]["name"]}
    for group, entries in declarations:
        for entry in entries:
            requirement = Requirement(entry)
            name = re.sub(r"[-_.]+", "-", requirement.name).lower()
            direct.add(name)
            print(
                f"{group:19} {name:35} {', '.join(sorted(resolved[name])):18} {entry}"
            )
    for name in sorted(resolved.keys() - direct):
        print(f"{'transitive':19} {name:35} {', '.join(sorted(resolved[name]))}")


if __name__ == "__main__":
    main()
