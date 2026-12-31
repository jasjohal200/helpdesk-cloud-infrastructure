# Troubleshooting

First checks for common infrastructure-repo failures. Nothing here needs
cloud credentials, and nothing here changes cloud resources. Apply and
destroy stay behind their protected manual workflows.

Start with the offline layout check added in this adaptation:

```bash
python3 scripts/repo_health_check.py
python3 -m unittest discover -s scripts -p 'test_*.py' -v
```

## Terraform CI fails on formatting

Run `terraform fmt -recursive` locally, review the diff, and commit it.
Do not hand-edit alignment to match; the formatter is the source of truth.

## `terraform validate` fails locally but CI passes (or the reverse)

- Confirm the Terraform version matches the one CI pins. Provider and
  language behavior changes between releases.
- Re-run backend-free init so providers match the committed lock file:
  `terraform -chdir=terraform init -backend=false -input=false -lockfile=readonly`
- If the lock file changed, that change belongs in its own reviewed commit,
  not mixed into a feature change.

## Plan shows changes nobody made (drift)

Do not apply to "fix" it blindly. Read the drift workflow summary first,
identify which resource changed and why, and check whether someone changed
it in the console. The drift workflow is report-only by design; repair is a
reviewed plan and apply through the normal route.

## Plan fails with a state lock or backend error

- Another run may hold the state lock. Check for a running workflow before
  retrying; never force-unlock state to make a run pass.
- Confirm you selected the intended root (core, https-foundation, or
  https-access). Each root has its own state prefix; planning the wrong
  root looks like mass drift.

## Workflow cannot authenticate to Google Cloud

Authentication is OIDC based; there are no service-account keys to rotate.
Check that the workflow identity is still trusted by the Workload Identity
Federation provider and that the branch or environment matches the trust
conditions. A renamed workflow file or branch can break the match.

## A state file or credential file got committed

Treat it as an incident, not a cleanup:

1. Stop and tell the repo owner. State can contain sensitive values.
2. Remove the file from the repo and confirm `.gitignore` covers it
   (`repo_health_check.py` flags this).
3. Rotate anything the file exposed. Deleting the file does not un-leak it.

## HTTPS or IAP access broke after an apply

Check in order: DNS record, certificate map entry status, gateway route,
IAP backend grant. The https-foundation and https-access roots are separate
for exactly this reason; plan the narrow root that owns the broken piece
instead of re-applying everything.
