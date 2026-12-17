import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_approved_packages import (
    PolicyError,
    load_policy,
    node_package_names,
    normalize_package_name,
    python_package_names,
)


class PackagePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_policy_loads_and_normalizes_python_names(self):
        path = self.write(
            "policy.yaml",
            "approved_packages:\n  node: [express]\n  python: [python_dotenv]\n"
            "blocked_packages: [bad_pkg]\n",
        )
        node, python, blocked = load_policy(path)
        self.assertEqual(node, {"express"})
        self.assertEqual(python, {"python-dotenv"})
        self.assertEqual(blocked, {"bad-pkg"})

    def test_policy_rejects_invalid_schema(self):
        path = self.write("policy.yaml", "approved_packages: []\n")
        with self.assertRaises(PolicyError):
            load_policy(path)

    def test_node_manifest_reads_supported_dependency_sections(self):
        path = self.write(
            "nested/package.json",
            json.dumps({
                "dependencies": {"express": "^5"},
                "devDependencies": {"jest": "^1"},
                "optionalDependencies": {"optional-lib": "^2"},
            }),
        )
        self.assertEqual(
            node_package_names(path), {"express", "jest", "optional-lib"}
        )

    def test_python_manifest_reads_project_and_dependency_groups(self):
        path = self.write(
            "service/pyproject.toml",
            '[project]\ndependencies = ["Flask>=3", "python_dotenv"]\n'
            '[project.optional-dependencies]\ntest = ["pytest>=8"]\n'
            '[dependency-groups]\ndev = ["ruff>=1"]\n',
        )
        self.assertEqual(
            python_package_names(path),
            {"flask", "python-dotenv", "pytest", "ruff"},
        )

    def test_package_name_normalization(self):
        self.assertEqual(normalize_package_name("Jaraco.Context"), "jaraco-context")


if __name__ == "__main__":
    unittest.main()
