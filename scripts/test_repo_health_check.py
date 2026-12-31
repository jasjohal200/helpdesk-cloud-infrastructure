"""Unit tests for scripts/repo_health_check.py using a temp fixture tree."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import repo_health_check as health  # noqa: E402


def build_fixture(root: Path) -> None:
    for tf_root in health.TERRAFORM_ROOTS:
        (root / tf_root).mkdir(parents=True)
        (root / tf_root / "versions.tf").write_text("# fixture\n")
        (root / tf_root / ".terraform.lock.hcl").write_text("# fixture\n")
    env_dir = root / "terraform" / "environments"
    env_dir.mkdir()
    for env in health.ENVIRONMENTS:
        (env_dir / f"{env}.tfvars").write_text("# fixture\n")
    workflows = root / ".github" / "workflows"
    workflows.mkdir(parents=True)
    for name in health.WORKFLOWS:
        (workflows / name).write_text("# fixture\n")
    for doc in health.DOCS:
        path = root / doc
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# fixture\n")
    (root / ".gitignore").write_text("*.tfstate\ngha-creds-*.json\n")


class RepoHealthCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_fixture(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_complete_layout_passes(self):
        results = health.run_checks(self.root)
        self.assertTrue(all(r.ok for r in results), results)
        self.assertEqual(health.main(["--root", str(self.root)]), 0)

    def test_missing_workflow_is_reported(self):
        (self.root / ".github" / "workflows" / "terraform-ci.yml").unlink()
        failed = [r for r in health.run_checks(self.root) if not r.ok]
        self.assertEqual(len(failed), 1)
        self.assertIn("terraform-ci.yml", failed[0].name)
        self.assertEqual(health.main(["--root", str(self.root)]), 1)

    def test_committed_state_file_is_flagged(self):
        (self.root / "terraform" / "terraform.tfstate").write_text("{}")
        failed = [r for r in health.run_checks(self.root) if not r.ok]
        self.assertEqual(len(failed), 1)
        self.assertIn("terraform.tfstate", failed[0].detail)

    def test_credential_file_is_flagged(self):
        (self.root / "gha-creds-abc123.json").write_text("{}")
        failed = [r for r in health.run_checks(self.root) if not r.ok]
        self.assertEqual(len(failed), 1)

    def test_gitignore_gap_is_reported(self):
        (self.root / ".gitignore").write_text("*.log\n")
        failed = [r for r in health.run_checks(self.root) if not r.ok]
        self.assertEqual(len(failed), len(health.GITIGNORE_REQUIRED))


if __name__ == "__main__":
    unittest.main()
