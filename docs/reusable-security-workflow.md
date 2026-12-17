# Reusable security workflow

The framework exposes its source-security checks through
`.github/workflows/reusable-security.yml`. A consumer repository can call it
without adopting this repository's Docker build or AWS publishing jobs.

The reusable workflow runs three jobs:

1. **Secret scanning:** Gitleaks scans full Git history and TruffleHog checks
   for verified secrets.
2. **Dependency and package-policy scanning:** the framework's package-policy
   checker validates selected manifests, its unit tests run against the selected
   framework revision, optional uv lock validation can run, and Trivy scans the
   consumer repository filesystem. Trivy SARIF is uploaded to GitHub Code
   Security.
3. **SAST:** CodeQL analyzes the configured languages.

All third-party actions are pinned to full commit SHAs. The workflow does not
request cloud credentials or publish artifacts to a container registry.

## Consumer example

Create a workflow in the consumer repository, for example
`.github/workflows/security.yml`:

```yaml
name: Security

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  security:
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-security.yml@<PINNED_REF>
    with:
      # Pin this to the same reviewed release tag or commit SHA.
      framework-ref: <PINNED_REF>
      policy-file: .github/security/policy.yaml
      node-package: services/web/package.json
      python-project: services/api/pyproject.toml
      codeql-languages: javascript,python
      validate-python-lock: false
    permissions:
      contents: read
      security-events: write
    secrets:
      GITLEAKS_LICENSE_KEY: ${{ secrets.GITLEAKS_LICENSE_KEY }}
```

Replace both `<PINNED_REF>` values with a reviewed release tag or immutable
commit SHA. Do not use a floating branch for production consumers. The
`framework-ref` input controls which framework revision supplies the shared
package-policy checker and its tests.

If the consumer uses only one runtime, set the other manifest input to an empty
string. At least one manifest must be selected. For example, a Python-only
consumer should use:

```yaml
node-package: ""
python-project: services/api/pyproject.toml
```

The policy file must follow the schema used by
`.github/security/policy.yaml`, with `approved_packages.node`,
`approved_packages.python`, and `blocked_packages` lists as applicable.

## Inputs

| Input | Default | Purpose |
|---|---|---|
| `framework-ref` | `main` | Framework revision used to check out the policy script and tests. Pin this when consuming externally. |
| `policy-file` | `.github/security/policy.yaml` | Policy YAML path in the consumer repository. |
| `node-package` | `app/node/package.json` | Node.js manifest path; empty string skips Node.js checks. |
| `python-project` | `app/python/pyproject.toml` | Python project path; empty string skips Python checks. |
| `codeql-languages` | `javascript,python` | CodeQL language identifiers supported by CodeQL. |
| `validate-python-lock` | `false` | When true, runs `uv sync --locked`. |
| `python-working-directory` | `app/python` | Working directory used by optional uv validation. |

The optional `GITLEAKS_LICENSE_KEY` secret is passed only to the Gitleaks
step. `GITHUB_TOKEN` is provided by GitHub Actions and is not a long-lived
credential. No AWS secrets are accepted by this reusable workflow.

## Permissions and trust boundaries

- The caller must grant `contents: read` and `security-events: write` for
  the reusable security job. The called workflow cannot elevate permissions
  beyond those granted by the caller.
- Secret scanning checks the consumer repository's history, not the framework
  checkout used by the package-policy job.
- The package-policy script and tests are checked out into
  `.secure-cicd/`; they are not copied into the consumer's source tree.
- The workflow does not request `id-token: write`, AWS credentials, or
  registry permissions.
- Keep the consumer's policy file under review. An allowlist change should be
  reviewed like a security-sensitive code change.
- Runner egress hardening currently uses audit mode. It records network
  connections but does not block them.
- CodeQL language availability and build behavior depend on the languages and
  project layout selected by the consumer. Validate the configuration in a
  test consumer before relying on it.

## Adoption notes and limitations

The container build and scan, source SBOM generation, and ECR publisher are
available as separate reusable workflows. Consumers can adopt this security
workflow without granting cloud publishing permissions, then add the other
workflows as needed. Follow the [end-to-end consumer adoption guide](consumer-adoption-guide.md)
to validate the complete setup in a separate repository.

Runner egress hardening currently runs in audit mode, not enforcement mode.
CodeQL language availability and build behavior depend on the selected
languages and consumer project layout. Independent consumer execution is still
required before the framework's first stable release.
