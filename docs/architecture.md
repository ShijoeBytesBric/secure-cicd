# Architecture and Control Boundaries

This document describes what the repository currently implements, why each control exists, and what remains the responsibility of an adopting team.

## 1. Security model

A CI pipeline can read source code, access repository tokens, authenticate to external systems, and produce artifacts that may later run in production. Treat workflow changes and build credentials as privileged operations.

The controls in this repository support three objectives:

- **Protect the pipeline:** review workflow changes, pin third-party actions to commit SHAs, and limit each job's token permissions.
- **Protect credentials:** scan for secrets and use short-lived OIDC credentials rather than stored AWS access keys.
- **Account for build inputs and outputs:** scan dependencies and container images, generate SBOMs, and retain build outputs with their source revision.

These controls reduce risk; they do not by themselves prove that an artifact is safe or suitable for production.

## 2. Pull request and main-branch flow

### Pull request targeting `main`

1. `dependency-review.yml` evaluates dependency changes.
2. `ci-secure.yml` runs secret scanning, filesystem dependency scanning and package-policy checks, and CodeQL.
3. The container job runs only after those security jobs pass. It builds the Python image, scans it, and generates an image SBOM.
4. The scanned image is exported as a short-lived workflow artifact. Pull requests do not receive AWS credentials and do not publish to ECR.

### Push to `main`

1. The same security checks and image build/scan run.
2. The build job exports the image that passed scanning and exposes its Docker image ID as a job output. This job does not request an OIDC token.
3. A separate publisher job downloads and loads the image artifact, verifies that its image ID matches the build job output, then assumes the configured AWS role through GitHub OIDC.
4. The publisher tags and pushes that verified image to ECR using the source commit SHA as its tag.

This separation limits AWS publishing credentials to the job that needs them. The image ID comparison detects an altered or mismatched image during artifact handoff; it is not a cryptographic signature or independent build attestation.

### Source SBOM workflow

`sbom.yml` generates a CycloneDX SBOM from the checked-out source and uploads it as a workflow artifact. On a published release, it also attaches that source SBOM to the release. Its weekly schedule regenerates an SBOM from the current checkout; it does **not** run a vulnerability rescan against previously stored SBOM files or detect newly disclosed CVEs by itself.

## 3. Control inventory

| Area | Implemented control | Boundary / limitation |
|---|---|---|
| Workflow integrity | Actions are pinned to full commit SHAs; workflows set explicit token permissions | A SHA pin does not replace reviewing the action's code or updating pins |
| Secret detection | Gitleaks and TruffleHog run in the secret-scan job | Detection cannot guarantee that every secret format or historical exposure is found |
| Dependency risk | Trivy filesystem scan and Dependency Review | License metadata is collected, but no custom license allowlist is enforced; results depend on manifests, lockfiles, vulnerability data, and scanner configuration |
| Package policy | `check_approved_packages.py` checks declared dependencies against `policy.yaml` | This is a repository-specific package allowlist, not a full software-composition policy engine |
| Static analysis | CodeQL analyzes JavaScript and Python | Findings depend on supported languages, build mode, and query coverage |
| Container security | Trivy scans the built Python image and emits an image SBOM | The image scan does not attest or sign the image |
| Source inventory | Trivy generates a CycloneDX source SBOM | A source SBOM is not the same inventory as the final runtime image |
| Cloud authentication | A separate publisher job assumes the AWS role through GitHub OIDC on trusted pushes to `main` | IAM trust and permission policies must be configured correctly in AWS |
| Container publishing | Commit-SHA-tagged image pushed to ECR after image scanning and image-ID handoff verification | No deployment or production rollout is configured here |
| Runner network visibility | `harden-runner` is configured with `egress-policy: audit` | Audit mode observes connections; it does not block egress |
| Dependency maintenance | Dependabot opens weekly update PRs | Updates still require review and successful checks |

## 4. Important distinctions

- **SBOM:** an inventory of components detected in a source tree or image.
- **Vulnerability scan:** a point-in-time comparison against the scanner's vulnerability data and policy.
- **Build provenance:** a statement describing where and how an artifact was built.
- **Signature:** cryptographic evidence binding an identity to an artifact digest.
- **Verification:** a deployment-side policy that checks signatures, provenance, identity, and expected source before accepting an artifact.

This repository generates source and image SBOMs and scans the image. It currently does not sign the pushed ECR image or provide a verified image-provenance policy for deployment.

## 5. Operational security boundaries

### GitHub repository settings

The following cannot be guaranteed by workflow files alone:

- Secret scanning and push protection must be enabled in repository settings where available.
- `.github/CODEOWNERS` contains a placeholder team name. Replace it with an actual team or user that can review changes.
- The default branch must be protected with a ruleset or branch protection rule. Require reviews and the CI checks that matter to your merge policy.
- GitHub Actions repository and organization policies must allow only the actions and permissions you intend to use.

The current `main` branch is not reported as protected by GitHub. Until repository rules are configured, the workflow checks are not a complete merge gate.

### AWS

Only the publisher job requests `id-token: write` and assumes the AWS role. AWS must trust the exact OIDC audience and repository subject. Scope the IAM role to the one ECR repository and the actions needed to push; do not grant broad account access.

### Runner egress

The harden-runner steps currently use audit mode. This is useful for collecting the network destinations needed by a job, but it is not an enforced allowlist. Do not switch to block mode until the allowlist has been tested against every required download, registry, scanner, and AWS endpoint. Once validated, enable blocking as a separate, tested hardening change.

## 6. Recommended next controls

Prioritize these only when the deployment environment needs them:

1. Add a tested, enforced runner egress policy.
2. Produce provenance for the actual pushed image digest and verify it before deployment.
3. Sign the image digest and enforce signature identity at the deployment boundary.
4. Add lockfiles and reproducible dependency installation for both sample applications; pin the container base image by digest and define a controlled OS patching strategy.
5. Add real application tests; the Node.js `test` script is currently a placeholder.
6. Configure branch protection, CODEOWNERS, secret scanning, and push protection in GitHub settings.

Avoid adding controls merely to increase the number of tools in the pipeline. Each control should have an owner, an enforceable policy, and a clear failure/remediation path.
