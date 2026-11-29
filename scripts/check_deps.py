#!/usr/bin/env python3
"""Dependency Alignment Checker for CHAKRA-DPI.

Ensures that requirements.txt and pyproject.toml define the exact same pinned dependencies.
Fails with exit code 1 if any package or version disagrees.
"""

from __future__ import annotations
import re
import sys
from pathlib import Path
from typing import Dict


def parse_requirements_txt(path: Path) -> Dict[str, str]:
    deps = {}
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}")
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = re.split(r"==|>=|<=|~=", line, maxsplit=1)
        name = parts[0].strip().lower()
        spec = line[len(parts[0]):].strip()
        deps[name] = spec
    return deps


def parse_pyproject_toml(path: Path) -> Dict[str, str]:
    deps = {}
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}")
    content = path.read_text(encoding="utf-8")
    
    # Extract dependencies list inside [project]
    in_deps = False
    for line in content.splitlines():
        line = line.strip()
        if line.startswith("dependencies = ["):
            in_deps = True
            continue
        if in_deps:
            if line.startswith("]"):
                break
            # e.g. "numpy==2.2.3",
            line = line.strip('",\' ')
            if not line:
                continue
            parts = re.split(r"==|>=|<=|~=", line, maxsplit=1)
            name = parts[0].strip().lower()
            spec = line[len(parts[0]):].strip()
            deps[name] = spec
    return deps


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    req_path = repo_root / "requirements.txt"
    toml_path = repo_root / "pyproject.toml"

    req_deps = parse_requirements_txt(req_path)
    toml_deps = parse_pyproject_toml(toml_path)

    errors = []

    all_pkgs = sorted(set(req_deps.keys()) | set(toml_deps.keys()))
    for pkg in all_pkgs:
        in_req = pkg in req_deps
        in_toml = pkg in toml_deps

        if in_req and not in_toml:
            errors.append(f"Package '{pkg}' is in requirements.txt ({req_deps[pkg]}) but missing from pyproject.toml")
        elif in_toml and not in_req:
            errors.append(f"Package '{pkg}' is in pyproject.toml ({toml_deps[pkg]}) but missing from requirements.txt")
        elif req_deps[pkg] != toml_deps[pkg]:
            errors.append(
                f"Version mismatch for '{pkg}': requirements.txt has '{req_deps[pkg]}', "
                f"pyproject.toml has '{toml_deps[pkg]}'"
            )

    if errors:
        print("[FAILED] Dependency alignment failure:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"[PASSED] All {len(req_deps)} pinned dependencies in requirements.txt and pyproject.toml match exactly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
