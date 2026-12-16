#!/usr/bin/env python3
"""Check that all declared packages comply with the security policy.

Reads .github/security/policy.yaml and enforces two rules:

1. ALLOW-LIST (approved_packages): every declared dependency must be listed
   under the matching runtime (node or python). Packages not in the approved
   list fail CI — this is the "unapproved packages" gate.

2. DENY-LIST (blocked_packages): explicitly forbidden packages. A package on
   this list fails CI even if it is also in the approved list
   (belt-and-suspenders protection).

Exits non-zero on any violation so CI fails the PR before it can be merged.
"""
import json
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML is required. Install with: pip install pyyaml")
    sys.exit(1)

POLICY_PATH = Path(".github/security/policy.yaml")


def load_policy():
    if not POLICY_PATH.exists():
        print(f"POLICY FILE NOT FOUND: {POLICY_PATH}")
        sys.exit(1)
    with open(POLICY_PATH) as f:
        return yaml.safe_load(f)


def node_package_names(pkg_json_path):
    """Return declared dependency names from package.json."""
    names = set()
    if not pkg_json_path.exists():
        return names
    with open(pkg_json_path) as f:
        pkg = json.load(f)
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        names.update(pkg.get(section, {}).keys())
    return names


def python_package_names(req_txt_path):
    """Return declared package names from requirements.txt."""
    names = set()
    if not req_txt_path.exists():
        return names
    with open(req_txt_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue
            name = line.split("==")[0].split(">=")[0].split("<=")[0]
            name = name.split(">")[0].split("<")[0].split("!=")[0]
            name = name.split("[")[0].strip()
            if name:
                names.add(name)
    return names


def main():
    policy = load_policy()
    approved = policy.get("approved_packages", {})
    blocked = set(policy.get("blocked_packages", []))

    approved_node = set(approved.get("node", []))
    approved_python = set(approved.get("python", []))

    violations = []

    # --- Node.js check ---
    node_names = node_package_names(Path("app/node/package.json"))
    for name in sorted(node_names):
        if name in blocked:
            violations.append(f"BLOCKED package (Node.js): {name} is on the deny-list")
        elif name not in approved_node:
            violations.append(
                f"UNAPPROVED package (Node.js): {name} is not in approved_packages.node"
            )

    # --- Python check ---
    python_names = python_package_names(Path("app/python/requirements.txt"))
    for name in sorted(python_names):
        if name in blocked:
            violations.append(f"BLOCKED package (Python): {name} is on the deny-list")
        elif name not in approved_python:
            violations.append(
                f"UNAPPROVED package (Python): {name} is not in approved_packages.python"
            )

    if violations:
        print("Package policy violations:")
        for v in violations:
            print(f"  - {v}")
        print()
        print("To add a new approved package:")
        print("  1. Add it to .github/security/policy.yaml under approved_packages.<runtime>")
        print("  2. Open a PR and request security-team review (CODEOWNERS requires approval)")
        sys.exit(1)

    print("All declared packages are on the approved list.")
    sys.exit(0)


if __name__ == "__main__":
    main()