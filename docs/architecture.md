# Architecture and Control Boundaries

This document describes the repository's current CI/CD design, what each control provides, and what remains the responsibility of an adopting team.

## 1. Security model

A CI pipeline can read source code, access repository tokens, authenticate to external systems, and produce artifacts that may later run in production. Treat workflow changes and build credentials as privileged operations.

The controls support three objectives:

- **Protect the pipeline:** pin actions to full commit SHAs, review workflow changes, and limit each job's token permissions.
- **Protect credentials:** scan for secrets and use short-lived OIDC credentials instead of stored AWS access keys.
- **Account for inputs and outputs:** lock Python dependencies, scan dependencies and container images, generate SBOMs, and retain build outputs with their source revision.

These controls reduce risk; they do not prove that an artifact is safe or production-ready.

## 2. Pull request and main-branch flow

### Pull request targeting `main`

1. `dependency-review.yml` evaluates dependency changes.
2. `ci-secure.yml` runs secret scanning, filesystem dependency scanning and package-policy checks, and CodeQL.
3. The container job runs only after those security jobs pass. It builds the Python image, scans it, and generates an image SBOM.
4. The scanned image is exported as a short-lived workflow artifact. Pull requests do not receive AWS credentials and do not publish to ECR.

### Push to `main`

1. The same security checks and image build/scan run.
2. The build job exports the image that passed scanning and exposes its Docker image ID as a job output. The build job does not request an OIDC token.
3. A separate publisher job downloads and loads the image artifact, verifies that its image ID matches the build job output, then assumes the configured AWS role through GitHub OIDC.
4. The publisher tags and pushes that verified image to ECR using the source commit SHA as its tag.

This separation limits AWS publishing credentials to the job that needs them. The image-ID comparison detects an altered or mismatched image during artifact handoff; it is not a cryptographic signature or independent build attestation.

### Source SBOM workflow

`sbom.yml` generates a CycloneDX SBOM from the checked-out source and uploads it as a workflow artifact. On a published release, it also attaches that source SBOM to the release. Its weekly schedule regenerates an SBOM from the current checkout; it does **not** rescan previously stored SBOMs against newly disclosed vulnerabilities.

## 3. Control inventory

| Area | Implemented control | Boundary / limitation |
|---|---|---|
| Workflow integrity | Actions pinned to full commit SHAs; explicit token permissions | Pins still require code review and periodic updates |
| Secret detection | Gitleaks and TruffleHog | Cannot guarantee detection of every secret format or exposure |
| Dependency risk | Trivy filesystem scan and Dependency Review | Results depend on manifests, lockfiles, vulnerability data, and scanner configuration |
| Python dependency management | `pyproject.toml` plus committed `uv.lock`; CI and Docker use `uv sync --locked` | Lockfile reproducibility does not pin the OS or Docker base image |
| Package policy | `check_approved_packages.py` checks declared Node.js and Python dependencies against `policy.yaml` | Repository-specific allowlist, not a full composition policy engine |
| Static analysis | CodeQL analyzes JavaScript and Python | Findings depend on supported languages, build mode, and query coverage |
| Container security | Trivy scans the built Python image and emits an image SBOM | Does not sign or attest the image |
| Source inventory | Trivy generates a CycloneDX source SBOM | Source SBOM differs from final runtime image inventory |
| Cloud authentication | Separate publisher job assumes AWS role through GitHub OIDC on trusted pushes to `main` | AWS trust and permission policies must be configured correctly |
| Container publishing | Commit-SHA-tagged image pushed to ECR after scanning and image-ID handoff verification | No deployment or production rollout is configured |
| Runner network visibility | `harden-runner` uses `egress-policy: audit` | Observes connections; does not block egress |
| Dependency maintenance | Dependabot opens update PRs | Updates still require review and passing checks |

## 4. Important distinctions

- **SBOM:** inventory of components detected in source or an image.
- **Vulnerability scan:** point-in-time comparison against scanner vulnerability data and policy.
- **Build provenance:** statement describing where and how an artifact was built.
- **Signature:** cryptographic evidence binding an identity to an artifact digest.
- **Verification:** deployment-side policy that checks signatures, provenance, identity, and expected source before accepting an artifact.

This repository generates source and image SBOMs and scans the image. It currently does not sign the pushed ECR image or provide a verified image-provenance policy for deployment.

## 5. Operational security boundaries

### GitHub repository settings

The following cannot be guaranteed by workflow files alone:

- Enable secret scanning and push protection in repository settings where available.
- Replace the `@security-team` placeholder in `.github/CODEOWNERS` with a real team or user that can review changes.
- Protect `main` with a ruleset or branch protection rule. Require reviews and the CI checks relevant to the merge policy.
- Review GitHub Actions repository and organization policies.

Until repository rules are configured and verified, workflow checks alone are not a complete merge gate.

### AWS

Only the publisher job requests `id-token: write` and assumes the AWS role. AWS must trust the exact OIDC audience and repository subject. Scope the IAM role to the one ECR repository and the actions needed to push.

### Runner egress

The harden-runner steps currently use audit mode. This collects network destinations but is not an enforced allowlist. Do not switch to block mode until the allowlist has been tested against every required download, registry, scanner, and AWS endpoint.

## 6. Recommended next controls

Prioritize these based on the deployment threat model:

1. Add and test an enforced runner egress policy.
2. Produce provenance for the pushed image digest and verify it before deployment.
3. Sign the image digest and enforce signature identity at the deployment boundary.
4. Add a committed Node.js dependency lockfile; pin the Docker base image by digest and define a controlled OS patching strategy. Python dependency locking is already implemented with uv.
5. Add meaningful automated tests for both sample applications.
6. Configure and verify branch protection, CODEOWNERS, secret scanning, and push protection in GitHub settings.

Each control should have an owner, an enforceable policy, and a clear failure/remediation path.
