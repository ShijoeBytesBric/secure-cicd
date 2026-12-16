# Implementation Plan

| # | Milestone | Status | Description |
|---|-----------|--------|-------------|
| M1 | Scaffold | Complete | Repo layout, sample app, CODEOWNERS, security policy, workflows |
| M2 | Workflow integrity | Complete | Pinned action references, least-privilege permissions, no `secrets: inherit` |
| M3 | Secret control | Complete | gitleaks, trufflehog, push protection, OIDC/AWS pattern, secret masking |
| M4 | Dependency gating | Complete | Dependency Review, Trivy fs scan, allow-list gate script, policy.yaml |
| M5 | Artifact accountability | Complete | SBOM (CycloneDX), image scan, attestation, release attachment, weekly rescan |
| M6 | Pipeline behavior | Complete | harden-runner egress, no cache in publish, CodeQL, Scorecards |
| M7 | Verification | Complete (local) | YAML/JSON/Python syntax validated; policy gate script executed successfully. Full GitHub Actions run requires repo push + secret configuration. |
| M8 | Docs | Complete | README.md, PLAN.md, docs/remediation-guide.md all written. |

## Design principles

- Every control maps to one of three invariants: workflow integrity, secret
  confinement, artifact accountability.
- Actions are pinned to specific versions (resolve to full commit SHAs before
  production use).
- Security policy is version-controlled in `.github/security/policy.yaml`, not
  hardcoded in workflow YAML.
- The sample app is intentionally instrumented so each scanner has something to
  report; remediation steps are in `docs/remediation-guide.md`.

## Notes

- Replace placeholder AWS account IDs and role ARNs with your own before
  enabling OIDC.
- Pin all `uses:` references to full commit SHAs (e.g. `actions/checkout@<sha>
  # v4.1.1`) before production deployment.