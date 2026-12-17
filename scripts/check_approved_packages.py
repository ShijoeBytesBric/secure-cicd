#!/usr/bin/env python3
"""Validate declared Node.js and Python packages against an allow/deny policy."""

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML is required by the package policy checker.", file=sys.stderr)
    raise SystemExit(1)


DEFAULT_POLICY = Path(".github/security/policy.yaml")
DEFAULT_NODE_PACKAGE = Path("app/node/package.json")
DEFAULT_PYTHON_PROJECT = Path("app/python/pyproject.toml")


class PolicyError(ValueError):
    """Raised when the policy or a selected manifest is invalid."""


def normalize_package_name(name):
    """Normalize package names using Python packaging name conventions."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _string_list(value, field):
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise PolicyError(f"{field} must be a list of non-empty strings")
    return value


def load_policy(policy_path):
    if not policy_path.is_file():
        raise PolicyError(f"Policy file not found: {policy_path}")
    try:
        with policy_path.open(encoding="utf-8") as file:
            policy = yaml.safe_load(file)
    except (OSError, yaml.YAMLError) as error:
        raise PolicyError(f"Unable to read policy file {policy_path}: {error}") from error

    if not isinstance(policy, dict):
        raise PolicyError("Policy root must be a YAML mapping")
    approved = policy.get("approved_packages")
    if not isinstance(approved, dict):
        raise PolicyError("approved_packages must be a YAML mapping")

    unknown = set(approved) - {"node", "python"}
    if unknown:
        raise PolicyError(
            "Unsupported runtime(s) in approved_packages: "
            + ", ".join(sorted(map(str, unknown)))
        )

    approved_node = set(_string_list(approved.get("node", []), "approved_packages.node"))
    approved_python = {
        normalize_package_name(name)
        for name in _string_list(approved.get("python", []), "approved_packages.python")
    }
    blocked = {
        normalize_package_name(name)
        for name in _string_list(policy.get("blocked_packages", []), "blocked_packages")
    }
    return approved_node, approved_python, blocked


def node_package_names(package_path):
    if not package_path.is_file():
        raise PolicyError(f"Node.js package manifest not found: {package_path}")
    try:
        with package_path.open(encoding="utf-8") as file:
            package = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise PolicyError(f"Unable to read Node.js manifest {package_path}: {error}") from error
    if not isinstance(package, dict):
        raise PolicyError(f"Node.js manifest must contain a JSON object: {package_path}")

    names = set()
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        dependencies = package.get(section, {})
        if not isinstance(dependencies, dict):
            raise PolicyError(f"{section} must be a JSON object in {package_path}")
        for name in dependencies:
            if not isinstance(name, str) or not name.strip():
                raise PolicyError(f"Invalid dependency name in {section}: {name!r}")
            names.add(name)
    return names


def python_package_names(pyproject_path):
    if not pyproject_path.is_file():
        raise PolicyError(f"Python project file not found: {pyproject_path}")
    try:
        with pyproject_path.open("rb") as file:
            project = tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise PolicyError(f"Unable to read Python project {pyproject_path}: {error}") from error

    metadata = project.get("project", {})
    if not isinstance(metadata, dict):
        raise PolicyError("[project] must be a TOML table")
    dependencies = metadata.get("dependencies", [])
    if not isinstance(dependencies, list):
        raise PolicyError("project.dependencies must be a list")

    optional = metadata.get("optional-dependencies", {})
    if not isinstance(optional, dict):
        raise PolicyError("project.optional-dependencies must be a TOML table")
    for group, group_dependencies in optional.items():
        if not isinstance(group_dependencies, list):
            raise PolicyError(f"Optional dependency group {group!r} must be a list")
        dependencies.extend(group_dependencies)

    groups = project.get("dependency-groups", {})
    if not isinstance(groups, dict):
        raise PolicyError("dependency-groups must be a TOML table")
    for group, group_dependencies in groups.items():
        if not isinstance(group_dependencies, list):
            raise PolicyError(f"Dependency group {group!r} must be a list")
        dependencies.extend(group_dependencies)

    names = set()
    for dependency in dependencies:
        if not isinstance(dependency, str):
            raise PolicyError(f"Python dependency declarations must be strings: {dependency!r}")
        match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", dependency)
        if not match:
            raise PolicyError(f"Unable to parse Python dependency declaration: {dependency}")
        names.add(normalize_package_name(match.group(1)))
    return names


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Check Node.js and Python dependencies against an approved-package policy."
    )
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY,
                        help=f"Policy YAML path (default: {DEFAULT_POLICY})")
    parser.add_argument("--node-package", type=Path,
                        help="Path to package.json; omit to skip Node.js checks when selecting a custom manifest")
    parser.add_argument("--python-project", type=Path,
                        help="Path to pyproject.toml; omit to skip Python checks when selecting a custom manifest")
    args = parser.parse_args(argv)

    # Preserve the original no-argument invocation used by this repository's CI.
    if args.node_package is None and args.python_project is None:
        args.node_package = DEFAULT_NODE_PACKAGE
        args.python_project = DEFAULT_PYTHON_PROJECT
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        approved_node, approved_python, blocked = load_policy(args.policy)
        violations = []

        if args.node_package is not None:
            for name in sorted(node_package_names(args.node_package)):
                if normalize_package_name(name) in blocked:
                    violations.append(f"BLOCKED package (Node.js): {name} is on the deny-list")
                elif name not in approved_node:
                    violations.append(
                        f"UNAPPROVED package (Node.js): {name} is not in approved_packages.node"
                    )

        if args.python_project is not None:
            for name in sorted(python_package_names(args.python_project)):
                if name in blocked:
                    violations.append(f"BLOCKED package (Python): {name} is on the deny-list")
                elif name not in approved_python:
                    violations.append(
                        f"UNAPPROVED package (Python): {name} is not in approved_packages.python"
                    )
    except PolicyError as error:
        print(f"Package policy configuration error: {error}", file=sys.stderr)
        return 2

    if violations:
        print("Package policy violations:")
        for violation in violations:
            print(f"  - {violation}")
        print()
        print("To add a new approved package:")
        print("  1. Add it to the policy under approved_packages.<runtime>.")
        print("  2. Open a PR and request the appropriate security review.")
        return 1

    print("All declared packages are on the approved list.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
