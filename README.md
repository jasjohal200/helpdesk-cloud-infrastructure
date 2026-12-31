# HelpDesk Cloud Infrastructure

> **Project contributors:** Jas Johal (@jasjohal200) and Earlier Contributor (@earlier-contributor). **Original repository:** [earlier-contributor/HelpDeskCloud-Infra](https://github.com/earlier-contributor/HelpDeskCloud-Infra).

Terraform for the Google Cloud foundation behind the HelpDesk ticketing
application: VPC networking, a GKE Autopilot cluster, private Cloud SQL
PostgreSQL, Artifact Registry, IAM and Workload Identity, Secret Manager
metadata, and the HTTPS certificate and IAP access layers.

The companion repository, helpdesk-ticketing-api, owns the application,
container, Helm charts, and Kubernetes delivery. This repository owns only
the cloud foundation. Keeping that boundary clean is a core design choice:
app releases never need infrastructure permissions, and infrastructure
changes never ride along with an app deploy.

## Architecture

```text
User
  -> DNS -> Google global HTTPS load balancer
  -> Certificate Manager map + TLS policy
  -> Identity-Aware Proxy (approved account only)
  -> GKE Gateway -> internal Service -> app pods
  -> Cloud SQL Auth Proxy sidecar -> private Cloud SQL PostgreSQL
```

Three Terraform roots, each with its own remote state prefix, keep unrelated
changes isolated:

| Root | Responsibility |
|---|---|
| `terraform/` | VPC, subnet, GKE, Cloud SQL, Artifact Registry, service accounts, Workload Identity, Secret Manager metadata |
| `terraform/https-foundation/` | Reserved HTTPS address, TLS policy, certificate map and certificates |
| `terraform/https-access/` | The single approved-user IAP grant on the backend |

Security posture worth noting:

- Cloud SQL has no public IP; it is reached over private services access.
- GKE nodes are private and pods use Workload Identity, not static keys.
- Secret values are external inputs. Terraform manages secret metadata and
  access, never the payloads.
- GitHub Actions authenticates to Google Cloud with OIDC short-lived
  credentials. No service-account keys are stored in the repo.

## Operations model

Six workflows separate read-only checks from changes:

| Workflow | Trigger | Effect |
|---|---|---|
| Terraform CI | Pull request | Offline format, validate, lint, policy, and guard checks; no cloud credentials |
| Terraform Dev Plan | Manual | Read-only plan for one selected root |
| Terraform Dev Apply | Manual, protected environment | Fresh guarded plan, approval, then changes |
| Terraform Drift Detection | Weekly and manual | Report-only drift summary; never auto-repairs |
| Terraform State Health | Manual | Bucket and state-object metadata audit; never downloads state |
| Terraform Dev Destroy | Manual, plan-only by default | Future teardown review with strong safeguards; live destroy disabled |

Guard scripts in `scripts/` validate plans before apply and reject unsafe
changes (for example unexpected IAM grants or deletion of protected
resources). They are covered by a large Python unit-test suite.

## Run checks locally

No cloud account is needed for the offline checks:

```bash
# Repository layout and safety check (added in this adaptation)
python3 scripts/repo_health_check.py

# Guard-script test suite (standard library only)
python3 -m unittest discover -s scripts -p 'test_*.py' -v
```

With Terraform installed, also run the same checks CI runs:

```bash
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform init -backend=false -input=false -lockfile=readonly
terraform -chdir=terraform validate -no-color
# repeat init/validate for terraform/https-foundation and terraform/https-access
```

Honest limits of this adaptation pass: the machine used here has Python 3.12
but no Terraform binary and no Google Cloud credentials. The Python test
suite (including the new health-check tests) was run here and passes.
`terraform validate`, TFLint, Checkov, and any live plan were not re-run in
this pass; they run in CI and in the manual plan workflow. Nothing in this
copy has been applied to a cloud account.

Do not run apply, destroy, or state-migration commands as cleanup.
Deployment identity in this copy is placeholder configuration
(`123456789012` for the cloud project number, `<GITHUB_OWNER_ID>` /
`<GITHUB_REPO_ID>` in Workload Identity subjects, `operator@example.com`
for the IAP user, and the adapted repository slug in workflow guards).
A fresh deployment needs its own project, bucket, variables, and identity
values configured before use.

## Skills demonstrated

Relevant to cloud support, IT operations, production support, and junior
DevOps roles:

- Infrastructure as code discipline: small isolated roots, remote state,
  lock files, plan-before-apply, and approval gates.
- Safe change management: drift detection that reports instead of repairing,
  state-health audits, and a destroy path that is disabled by default.
- Cloud networking and identity: private services, Workload Identity, OIDC
  federation from CI, least-privilege IAM grants.
- Defensive automation: Python guard scripts with unit tests that fail
  closed on unsafe plans, plus an offline repo health check for triage.
- Documentation for operators: architecture, deployment, operations, rebuild,
  and troubleshooting guides in `docs/`.

## Repository map

- `terraform/` - core root plus the network module.
- `terraform/https-foundation/`, `terraform/https-access/` - HTTPS and IAP roots.
- `scripts/` - plan guards, state-health checks, and their tests.
- `.github/workflows/` - the six operations workflows plus CI.
- `docs/` - [ARCHITECTURE](docs/ARCHITECTURE.md),
  [DEPLOYMENT](docs/DEPLOYMENT.md), [OPERATIONS](docs/OPERATIONS.md),
  [REBUILD](docs/REBUILD.md), [CODE-WALKTHROUGH](docs/CODE-WALKTHROUGH.md),
  and [TROUBLESHOOTING](docs/TROUBLESHOOTING.md).

## Troubleshooting

Common failures and first checks are in
[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Repository notes

This copy preserves earlier commit history untouched, including the
guard scripts and their tests. Changes in this portfolio copy, as
new commits on top:

- This README, rewritten for a cloud support and junior DevOps audience, with
  honest notes on what was verified locally.
- `scripts/repo_health_check.py` with unit tests: an offline check that
  the Terraform roots, workflows, and docs are present and that no state or
  credential files are committed.
- `docs/TROUBLESHOOTING.md` and a lightweight CI workflow for the
  Python checks.
- The `docs/history/` phase notes are removed. They remain available in the
  original repository and in this repo's earlier commits.

The deployed Dev infrastructure described in earlier versions of the
README and docs is not operated from this copy.
