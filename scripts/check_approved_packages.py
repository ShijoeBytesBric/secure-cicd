#!/usr/bin/env python3
"""Check that declared Node.js and Python packages comply with security policy."""
import json
import re
import sys
import tomllib
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML is required by the package policy checker.")
    sys.exit(1)

POLICY_PATH = Path(".github/security/policy.yaml")


def normalize_package_name(name):
    """Normalize package names according to Python packaging name rules."""
    return re.sub(r"[-_.]+", "-", name).lower()


def load_policy():
    if not POLICY_PATH.exists():
        print(f"POLICY FILE NOT FOUND: {POLICY_PATH}")
        sys.exit(1)
    with POLICY_PATH.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def node_package_names(pkg_json_path):
    """Return declared dependency names from package.json."""
    names = set()
    if not pkg_json_path.exists():
        return names
    with pkg_json_path.open(encoding="utf-8") as file:
        pkg = json.load(file)
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        names.update(pkg.get(section, {}).keys())
    return names


def python_package_names(pyproject_path):
    """Return declared PEP 508 dependency names from pyproject.toml."""
    if not pyproject_path.exists():
        print(f"PYTHON PROJECT FILE NOT FOUND: {pyproject_path}")
        sys.exit(1)

    with pyproject_path.open("rb") as file:
        project = tomllib.load(file)

    project_metadata = project.get("project", {})
    dependencies = list(project_metadata.get("dependencies", []))
    for optional_group in project_metadata.get("optional-dependencies", {}).values():
        dependencies.extend(optional_group)
    for dependency_group in project.get("dependency-groups", {}).values():
        dependencies.extend(dependency_group)

    names = set()
    for dependency in dependencies:
        match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", dependency)
        if not match:
            print(f"Unable to parse Python dependency declaration: {dependency}")
            sys.exit(1)
        names.add(normalize_package_name(match.group(1)))
    return names


def main():
    policy = load_policy()
    approved = policy.get("approved_packages", {})
    blocked = {normalize_package_name(name) for name in policy.get("blocked_packages", [])}

    approved_node = set(approved.get("node", []))
    approved_python = {normalize_package_name(name) for name in approved.get("python", [])}
    violations = []

    node_names = node_package_names(Path("app/node/package.json"))
    for name in sorted(node_names):
        if normalize_package_name(name) in blocked:
            violations.append(f"BLOCKED package (Node.js): {name} is on the deny-list")
        elif name not in approved_node:
            violations.append(
                f"UNAPPROVED package (Node.js): {name} is not in approved_packages.node"
            )

    python_names = python_package_names(Path("app/python/pyproject.toml"))
    for name in sorted(python_names):
        if name in blocked:
            violations.append(f"BLOCKED package (Python): {name} is on the deny-list")
        elif name not in approved_python:
            violations.append(
                f"UNAPPROVED package (Python): {name} is not in approved_packages.python"
            )

    if violations:
        print("Package policy violations:")
        for violation in violations:
            print(f"  - {violation}")
        print()
        print("To add a new approved package:")
        print("  1. Add it to .github/security/policy.yaml under approved_packages.<runtime>")
        print("  2. Open a PR and request security-team review.")
        sys.exit(1)

    print("All declared packages are on the approved list.")
    sys.exit(0)


if __name__ == "__main__":
    main()
