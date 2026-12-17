# Implementation Status

This file records what is present in the repository. It does not imply that repository-level settings or controls are enabled in every adopting environment.

| Area | Repository status | Notes |
|---|---|---|
| Secret scanning | Implemented | Gitleaks and TruffleHog run in CI |
| Dependency review | Implemented | Runs for pull requests |
| Filesystem scanning | Implemented | Trivy scans source dependencies, secrets, and license metadata |
| Python dependency policy | Implemented | Checks declared Python packages against the repository policy |
| Python dependency locking | Implemented | Dependencies are declared in `app/python/pyproject.toml`; committed `uv.lock` is enforced with `uv sync --locked` in CI and Docker |
| Node.js dependency locking | Incomplete | No committed Node.js lockfile is currently part of the sample app |
| Static analysis | Implemented | CodeQL analyzes JavaScript and Python |
| Container build and scan | Implemented | Python image is built and scanned after the security jobs pass |
| Image handoff | Implemented | Scanned image is exported as a short-lived workflow artifact; publisher verifies the loaded image ID against the build job output |
| Image SBOM | Implemented | Generated from the built container image |
| Source SBOM | Implemented | Uploaded as a workflow artifact; attached to published releases |
| AWS OIDC | Configured as an example | Reusable publisher requires a matching AWS identity provider, repository/ref-scoped trust policy, role permissions, and ECR repository |
| ECR publishing | Implemented | Reusable opt-in publisher obtains OIDC credentials in an isolated job and publishes the verified scanned image artifact; consumer must supply a narrowly scoped AWS role and ECR repository |
| Consumer examples | Added; external validation pending | Copyable Python, Node.js, and container-only fixtures call reusable workflows at an immutable commit SHA; independent-repository execution remains to be verified |
| Workflow versioning | Policy documented; first stable release pending | Semantic versioning, immutable SHA pinning, release checklist, and major-tag rules are documented; do not advertise `v1` until independent consumer validation passes |
| Action pinning | Implemented | Workflow action references use full commit SHAs; pins still need periodic review |
| Runner egress enforcement | Not implemented | harden-runner is in audit mode and does not block network traffic |
| Image signing | Not implemented | No image signature is produced |
| Image provenance verification | Not implemented | No deployment-side verification policy exists; image-ID handoff verification is not provenance verification |
| Branch protection | Not verified/configured in repository | Must be enabled and verified in GitHub settings |
| CODEOWNERS enforcement | Not ready to rely on | `@security-team` is a placeholder and must be replaced |
| Application test coverage | Incomplete | Node.js test command is a placeholder; meaningful service tests are not defined |
| Reproducible container base | Incomplete | Dockerfile uses floating `python:3.11-slim` and upgrades OS packages during build; pin the base digest and define a controlled patching strategy |

## Definition of production readiness

Do not mark a control complete merely because a tool appears in YAML. A control is operational only when:

1. It has a defined threat and expected outcome.
2. It is configured for the target repository and environment.
3. It fails safely when its policy is violated.
4. Its findings can be understood and remediated.
5. Its operation has been validated in the actual CI environment.
6. Ownership and exceptions are documented.

This repository is a reference pipeline. It still requires environment-specific review and deployment controls before production use.
