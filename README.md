# Secure CI/CD Reference Project

A GitHub Actions-based CI/CD project demonstrating defense-in-depth pipeline security:
secret scanning, dependency gating, unapproved-package blocking, SBOM generation, SAST,
least-privilege workflows, OIDC authentication, and supply-chain scoring.

## Objective

CI/CD is a privileged execution environment: it reads your source, holds secrets that
authenticate to clouds/registries/deploy targets, and produces artifacts that get deployed.
If the pipeline is compromised, everything downstream is compromised. This project enforces
three invariants:

1. **Workflow integrity** — only reviewed, pinned code runs in the pipeline
2. **Secret confinement** — secrets never live in code, are never exfiltrated, and are never
   over-privileged
3. **Artifact accountability** — every artifact has an SBOM, a vulnerability verdict, and a
   tamper-evident signature

## Architecture

Read `docs/architecture.md` for the full design reference — threat model, layer-by-layer
controls, PR flow, capability matrix, and improvement roadmap.

| Layer | Control | Tool |
|-------|---------|------|
| Workflow integrity | Pinned action references, least-privilege `permissions`, no `secrets: inherit` | GitHub Actions |
| Secret control | Secret scanning on PR+push, push protection, OIDC instead of static keys | gitleaks, trufflehog, GitHub Secret Scanning |
| Dependency gating | Unapproved package block, CVE scanning, license policy | Dependency Review, Trivy, `policy.yaml` |
| Artifact accountability | SBOM (CycloneDX), image scan, build attestation | Trivy, GitHub Attestations |
| Pipeline behavior | Egress restrictions, no cache in publish workflows | step-security/harden-runner |

## Repository layout

```
secure-cicd/
├── .github/
│   ├── CODEOWNERS
│   ├── dependabot.yml
│   ├── security/
│   │   └── policy.yaml          # version-controlled security policy
│   └── workflows/
│       ├── ci-secure.yml        # main pipeline: secret scan, dep scan, SAST, build
│       ├── sbom.yml             # SBOM generation, image scan, attestation, weekly rescan
│       └── dependency-review.yml # PR gate: new/vulnerable dependencies
├── .gitleaks.toml               # gitleaks custom rules
├── .trivyignore                 # reviewed Trivy exceptions (reason + owner + expiry)
├── scripts/
│   └── check_approved_packages.py # policy gate: blocks unapproved packages
├── app/                         # sample application (Node.js + Python)
│   ├── node/
│   │   ├── package.json
│   │   └── src/
│   │       └── index.js
│   ├── python/
│   │   ├── requirements.txt
│   │   └── src/
│   │       └── app.py
│   └── Dockerfile
├── docs/
│   ├── architecture.md          # full design reference (start here to learn how it works)
│   └── remediation-guide.md     # how to fix each finding class
└── PLAN.md                      # milestone status
```

## Getting started

1. Enable **GitHub Secret Scanning** with **push protection** on this repository
   (Settings → Security → Code security and analysis).
2. Add repository secrets:
   - `GITLEAKS_LICENSE_KEY` (optional, for gitleaks pro rules)
   - AWS OIDC is used instead of static `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`
3. Create a GitHub App or use the built-in `GITHUB_TOKEN` for the workflows.
4. Open a PR — Dependency Review, gitleaks, trufflehog, Trivy, and CodeQL will run
   automatically on every change.

## Milestones

See `PLAN.md` for the implementation status table and per-milestone notes.

## License

MIT