# Implementation Status

This file records what is present in the repository, not a claim that the controls are enabled in every adopting environment.

| Area | Repository status | Notes |
|---|---|---|
| Secret scanning | Implemented | Gitleaks and TruffleHog run in CI |
| Dependency review | Implemented | Runs for pull requests |
| Filesystem scanning | Implemented | Trivy scans source dependencies, secrets, and licenses |
| Package policy | Implemented | Checks declared packages in the sample manifests |
| Static analysis | Implemented | CodeQL analyzes JavaScript and Python |
| Container build and scan | Implemented | Python image is built and scanned after the security jobs pass |
| Image handoff | Implemented | The scanned image is exported as a short-lived workflow artifact; the publisher verifies the loaded image ID against the build job output |
| Image SBOM | Implemented | Generated from the built container image |
| Source SBOM | Implemented | Uploaded as a workflow artifact; attached to published releases |
| AWS OIDC | Configured as an example | Requires matching AWS identity provider, trust policy, role permissions, and ECR repository |
| ECR publishing | Implemented | A separate main-branch-only job obtains OIDC credentials and publishes the scanned commit-SHA-tagged image |
| Action pinning | Implemented | Workflow action references use full commit SHAs; pins still need periodic review |
| Runner egress enforcement | Not implemented | harden-runner is in audit mode, which does not block network traffic |
| Image signing | Not implemented | No image signature is produced |
| Image provenance verification | Not implemented | No deployment-side verification policy exists |
| Branch protection | Not configured in repository | Must be enabled in GitHub settings |
| CODEOWNERS enforcement | Not ready to rely on | `@security-team` is a placeholder and must be replaced |
| Application test coverage | Incomplete | Node.js test command is a placeholder; no meaningful service tests are defined |
| Reproducible dependency installs | Incomplete | Add and enforce lockfiles for the sample applications; Python `uv` migration is pending a generated and validated lockfile |
| Reproducible container base | Incomplete | The Dockerfile uses a floating `python:3.11-slim` tag and upgrades OS packages during the build; pin the base digest and define a controlled patching strategy |

## Definition of production readiness

Do not mark a control complete merely because a tool appears in YAML. A control is operational only when:

1. It has a defined threat and expected outcome.
2. It is configured for the target repository and environment.
3. It fails safely when its policy is violated.
4. Its findings can be understood and remediated.
5. Its operation has been validated in the actual CI environment.
6. Ownership and exceptions are documented.

This repository is a reference pipeline. It still requires environment-specific review and deployment controls before production use.
