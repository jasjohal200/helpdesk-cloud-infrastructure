#!/usr/bin/env python3
"""Offline health check for this infrastructure repository layout.

Verifies, without any cloud credentials, that the three Terraform roots,
their lock files, the six operations workflows, and the core docs are
present, and that no state files or credential files have been committed
by accident. Run it before opening a pull request or as a first triage
step when a workflow fails in a confusing way.

Usage:
    python3 scripts/repo_health_check.py [--root PATH]

Exit code is 0 when every check passes and 1 otherwise.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

TERRAFORM_ROOTS = ("terraform", "terraform/https-foundation", "terraform/https-access")
WORKFLOWS = (
    "terraform-ci.yml",
    "terraform-dev-plan.yml",
    "terraform-dev-apply.yml",
    "terraform-drift.yml",
    "terraform-state-health.yml",
    "terraform-dev-destroy.yml",
)
DOCS = ("README.md", "docs/ARCHITECTURE.md", "docs/OPERATIONS.md", "docs/TROUBLESHOOTING.md")
ENVIRONMENTS = ("dev", "stage", "prod")
# Files that must never be committed: state holds sensitive values and
# credential files are short-lived secrets minted by CI.
FORBIDDEN_SUFFIXES = (".tfstate", ".tfstate.backup")
FORBIDDEN_NAMES = (".env",)
FORBIDDEN_PREFIXES = ("gha-creds-",)
GITIGNORE_REQUIRED = ("*.tfstate", "gha-creds-")


@dataclass(frozen=True)
class Result:
    name: str
    ok: bool
    detail: str


def _exists(root: Path, relative: str) -> Result:
    path = root / relative
    return Result(relative, path.is_file(), "present" if path.is_file() else "missing")


def check_terraform_roots(root: Path) -> list[Result]:
    results = []
    for tf_root in TERRAFORM_ROOTS:
        for filename in ("versions.tf", ".terraform.lock.hcl"):
            results.append(_exists(root, f"{tf_root}/{filename}"))
    for env in ENVIRONMENTS:
        results.append(_exists(root, f"terraform/environments/{env}.tfvars"))
    return results


def check_workflows_and_docs(root: Path) -> list[Result]:
    results = [_exists(root, f".github/workflows/{name}") for name in WORKFLOWS]
    results.extend(_exists(root, doc) for doc in DOCS)
    return results


def check_no_forbidden_files(root: Path) -> list[Result]:
    offenders = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        parts = path.relative_to(root).parts
        if ".git" in parts or ".terraform" in parts:
            continue
        name = path.name
        if (
            name.endswith(FORBIDDEN_SUFFIXES)
            or name in FORBIDDEN_NAMES
            or name.startswith(FORBIDDEN_PREFIXES)
        ):
            offenders.append(str(path.relative_to(root)))
    if offenders:
        return [Result("no committed state/credential files", False,
                       "found: " + ", ".join(sorted(offenders)))]
    return [Result("no committed state/credential files", True, "clean")]


def check_gitignore(root: Path) -> list[Result]:
    gitignore = root / ".gitignore"
    if not gitignore.is_file():
        return [Result(".gitignore", False, "missing")]
    text = gitignore.read_text(encoding="utf-8", errors="replace")
    return [
        Result(f".gitignore covers {pattern}", pattern in text,
               "present" if pattern in text else "missing pattern")
        for pattern in GITIGNORE_REQUIRED
    ]


def run_checks(root: Path) -> list[Result]:
    return [
        *check_terraform_roots(root),
        *check_workflows_and_docs(root),
        *check_no_forbidden_files(root),
        *check_gitignore(root),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root to check (default: parent of scripts/)",
    )
    args = parser.parse_args(argv)
    results = run_checks(args.root)
    for result in results:
        label = "PASS" if result.ok else "FAIL"
        print(f"{label}  {result.name}  ({result.detail})")
    failed = [r for r in results if not r.ok]
    if failed:
        print(f"\n{len(failed)} of {len(results)} checks failed.")
        return 1
    print(f"\nAll {len(results)} checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
