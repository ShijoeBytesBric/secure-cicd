# Architecture & Design Reference

This document explains how the secure-cicd project works, why each control exists,
and how it fits together. It is written for learning: read it to understand the
mechanisms, then use `docs/remediation-guide.md` to fix findings in your own repos.

---

## 1. Design Principles (first principles)

CI/CD is a **privileged execution environment**. It reads your source code, holds
secrets that authenticate to clouds, registries, and deploy targets, and produces
artifacts that run in production. If the pipeline is compromised, everything
downstream is compromised.

The project enforces three invariants. Every control below maps to one of them:

| Invariant | Meaning |
|-----------|---------|
| **Workflow integrity** | Only reviewed, pinned code runs in the pipeline. No supply-chain surprises in the workflow itself. |
| **Secret confinement** | Secrets never live in code, are never exfiltrated out of the runner, and are never over-privileged. |
| **Artifact accountability** | Every artifact has an SBOM, a vulnerability verdict, and a tamper-evident signature so you know exactly what you are deploying. |

---

## 2. Repository Layout

```
secure-cicd/
├── .github/
│   ├── CODEOWNERS              # security-team approval on workflow/policy changes
│   ├── dependabot.yml          # weekly dependency updates for actions and app deps
│   ├── security/
│   │   └── policy.yaml         # version-controlled security policy (allow/block lists)
│   └── workflows/
│       ├── ci-secure.yml       # main pipeline: secret scan, dep scan, SAST, build
│       ├── sbom.yml            # SBOM generation, image scan, attestation, weekly rescan
│       └── dependency-review.yml   # PR gate: new/vulnerable dependencies
├── .gitleaks.toml              # custom gitleaks rules for secrets in code
├── .trivyignore                # reviewed Trivy exceptions (reason + owner + expiry)
├── scripts/
│   └── check_approved_packages.py  # policy gate: fails CI on unapproved packages
├── app/                        # sample application (Node.js + Python + Dockerfile)
├── docs/
│   ├── architecture.md         # this file
│   └── remediation-guide.md    # how to fix each finding class
├── PLAN.md                     # milestone status table
└── README.md                   # project overview and quick start
```

---

## 3. Control Architecture (layer by layer)

Each layer defends a different part of the threat model. Layers overlap on purpose
— if one control is bypassed, the next should still catch the issue.

### Layer 1 — Workflow integrity

**Goal:** Ensure only reviewed, pinned code executes in the pipeline.

| Control | Where | How it works |
|---------|-------|--------------|
| Least-privilege `permissions:` | All workflows (`ci-secure.yml`, `sbom.yml`, `dependency-review.yml`) | Each job declares only the permissions it needs (e.g. `contents: read`, `id-token: write` for OIDC, `security-events: write` for SARIF uploads). Nothing more. |
| Pinned action references | All `uses:` in workflows | Actions are pinned to specific release tags (e.g. `actions/checkout@v4`) with a comment to resolve to a full commit SHA before production. Tags and branches (`@main`, `@master`) are mutable and should never be used in security-critical pipelines. |
| No `secrets: inherit` | Reusable workflows (pattern shown) | Secrets are passed explicitly, one by one, so a called workflow cannot access secrets it does not need. |
| `CODEOWNERS` | `.github/CODEOWNERS` | Requires security-team approval on any change to `.github/workflows/`, `.github/security/`, or repo root. |
| No cache in publish workflows | `ci-secure.yml` build job | Release/publish jobs do not use `actions/cache`, preventing reuse of potentially compromised cached artifacts. |

**Why:** If an attacker can insert a malicious step into your workflow, they can read every secret the pipeline has access to. Pinned actions and least-privilege permissions shrink the blast radius.

---

### Layer 2 — Secret control

**Goal:** Detect secrets before they enter the repo, block pushes that contain them,
and authenticate to clouds without long-lived keys.

| Control | Tool | Where | How it works |
|---------|------|-------|--------------|
| Secret scanning (git history + PR diffs) | gitleaks | `ci-secure.yml` `secret-scan` job | Runs on every push to `main` and every PR. `fetch-depth: 0` gives full git history so gitleaks can find secrets in old commits. Custom rules in `.gitleaks.toml` detect API keys, private keys, AWS keys, GitHub/Slack tokens, and passwords. |
| Verified secret scanning | trufflehog | `ci-secure.yml` `secret-scan` job | Runs `--only-verified` so it contacts the provider (e.g. GitHub, Slack) to confirm the secret is active. Reduces false noise and prioritizes real leaks. |
| GitHub native secret scanning + push protection | GitHub repo setting | Repo-level (not in workflow) | Blocks pushes at the edge if a secret matches a known pattern. Push protection is the strongest preventive control — it stops the secret before it is committed. |
| Secret masking | `::add-mask::` | Any step that generates a secret value | If a workflow generates a sensitive value (e.g. a temporary token), register it with `::add-mask::{value}` so GitHub redacts it from logs if it ever appears. |
| OIDC authentication (AWS example) | `aws-actions/configure-aws-credentials` | `ci-secure.yml` `build` job | Uses `role-to-assume` + `oidc-federation` instead of `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`. No static cloud keys are stored in repository secrets. |
| Egress restrictions | `step-security/harden-runner` | All jobs | `egress-policy: block` with an `allowed-endpoints` allowlist (GitHub API, npm, PyPI, ECR, OIDC token endpoint). Prevents a compromised job from exfiltrating secrets to an attacker-controlled host. |

**Why:** Hardcoded secrets are the most common way CI/CD is compromised. Static cloud keys are especially dangerous because they never expire. OIDC issues short-lived tokens per job run.

---

### Layer 3 — Dependency & package gating

**Goal:** Prevent vulnerable, malicious, or unapproved packages from entering the
build.

| Control | Tool | Where | How it works |
|---------|------|-------|--------------|
| Dependency Review | `actions/dependency-review-action` | `dependency-review.yml` | Runs on every PR. Compares the dependency manifest before and after the PR. Fails if the PR adds a new dependency with a CRITICAL/HIGH vulnerability, or removes an approved one. |
| Filesystem vulnerability scan | Trivy (`scanners: vuln,secret,license`) | `ci-secure.yml` `dependency-scan` job | Scans the repo filesystem for vulnerable dependencies, exposed secrets, and disallowed licenses. Fails the build on CRITICAL/HIGH findings. |
| Approved-package policy gate | `scripts/check_approved_packages.py` | `ci-secure.yml` `dependency-scan` job | Reads `.github/security/policy.yaml` `blocked_packages` and compares against `package.json` (Node.js) and `requirements.txt` (Python). Exits non-zero if any declared package is on the block list. |
| License policy | Trivy `license` scanner + `policy.yaml` | `ci-secure.yml` | Flags packages under licenses not in `allowed_licenses` (MIT, Apache-2.0, BSD-3-Clause, ISC). |
| Exception management | `.trivyignore` | N/A (data file) | Reviewed exceptions for specific CVEs. Each entry requires `VulnerabilityID`, `PkgName`, `Title`, `Reason`, `Owner`, and `ExpiryDate`. Expired exceptions stop working automatically. |
| Automated dependency updates | Dependabot | `.github/dependabot.yml` | Weekly PRs to update GitHub Actions, npm, and pip dependencies. Keeps the dependency tree current without manual effort. |

**Why:** Dependency confusion, malicious packages, and vulnerable transitive dependencies are real supply-chain risks. The policy gate means "unapproved" is a policy decision, not just a CVE score — you can block a package even if it has no known vulnerability.

---

### Layer 4 — Artifact accountability

**Goal:** Every deployed artifact has an SBOM, a vulnerability verdict, and proof of origin.

| Control | Tool | Where | How it works |
|---------|------|-------|--------------|
| Source SBOM (CycloneDX) | Trivy | `sbom.yml` `sbom` job | Generates `sbom.cyclonedx.json` from the filesystem. Uploaded as a workflow artifact (90-day retention) and attached to GitHub Releases. |
| Image SBOM | Trivy | `ci-secure.yml` `build` job | Scans the built Docker image and emits `sbom-image.cyclonedx.json` — the exact package inventory inside the runtime image, not just what `package.json` declares. |
| Image vulnerability scan | Trivy | `ci-secure.yml` `build` job + `sbom.yml` `image-scan` job | Scans the built image for CRITICAL/HIGH vulnerabilities. Fails the build if found. Results uploaded to GitHub Security tab as SARIF. |
| Build provenance / attestation | GitHub Attestations | `sbom.yml` `image-scan` job | `actions/attest-build-provenance` produces an SLSA L1 attestation proving the artifact was built by this pipeline, not a tampered fork. |
| Weekly SBOM rescan | `sbom.yml` `schedule` | `sbom.yml` | Every Sunday at 02:00, re-scans stored SBOMs against the updated vulnerability database. New CVEs disclosed after the original build surface automatically. |

**Why:** You cannot secure what you cannot inventory. An SBOM lets you answer "are we affected by this new CVE?" in minutes instead of days. Attestation prevents an attacker who compromises your source repo from substituting a malicious build artifact.

---

### Layer 5 — Pipeline behavior & runner security

**Goal:** Even if a job is compromised, limit what the attacker can do.

| Control | Tool | Where | How it works |
|---------|------|-------|--------------|
| Egress allowlist | `step-security/harden-runner` | Every job in every workflow | Blocks all outbound network except an explicit allowlist. If a malicious dependency tries to phone home or exfiltrate a secret, the connection is dropped. |
| No `secrets: inherit` | Workflow design | All workflows | Explicit secret pass-through only. A downstream job cannot accidentally receive every secret in the repo. |
| Scheduled CodeQL | `github/codeql-action` | `ci-secure.yml` `sast` job | Runs on push, PR, and schedule. Detects vulnerable code patterns (e.g. SQL injection, hardcoded secrets) in JavaScript and Python. |
| OSSF Scorecards | `ossf/scorecard` (planned) | Not yet in workflows | Scores supply-chain hygiene (pinned deps, branch protection, token permissions, etc.) and alerts on risky practices. |

---

## 4. Threat Model Mapping

| Threat | Consequence | Control(s) that mitigate |
|--------|-------------|--------------------------|
| Malicious/unpinned action in workflow | Full pipeline compromise | Pinned action SHAs, least-privilege `permissions`, `CODEOWNERS`, no `secrets: inherit` |
| Hardcoded secret committed to repo | Credential theft, lateral movement | gitleaks, trufflehog, GitHub push protection, `::add-mask::` |
| Secret exfiltration via outbound network | Credentials leaked to attacker | `harden-runner` egress allowlist |
| Vulnerable/malicious dependency in PR | Supply chain compromise | Dependency Review, Trivy fs scan, policy gate, `.trivyignore` |
| Long-lived cloud key in CI | Persistent cloud access if leaked | OIDC federation (AWS example), no static keys in repo secrets |
| Unknown artifact contents at deploy time | Can't verify what runs in prod | SBOM (CycloneDX), image scan, SLSA attestation |
| New CVE disclosed after merge | Vulnerable code already deployed | Weekly SBOM rescan, Dependabot |
| Unapproved license in dependency | Compliance/legal risk | Trivy `license` scanner, `policy.yaml` |

---

## 5. How a PR Flows Through the Pipeline

1. **Developer opens PR** against `main`.
2. **`dependency-review.yml`** runs immediately: compares dependency manifests, blocks if new/vulnerable packages introduced.
3. **`ci-secure.yml`** starts on the PR:
   - `secret-scan`: gitleaks scans full history + diff; trufflehog checks verified secrets.
   - `dependency-scan`: Trivy scans filesystem for vulns/secrets/licenses; policy gate checks `blocked_packages`.
   - `sast`: CodeQL analyzes JavaScript and Python for vulnerable patterns.
4. **All three jobs must pass** before the PR can be merged (branch protection requires status checks).
5. **On merge to `main`**: `ci-secure.yml` `build` job builds the Docker image, scans it, generates an image SBOM, and uploads artifacts.
6. **`sbom.yml`** generates a source SBOM and (on release) attaches it to the GitHub Release + produces a provenance attestation.
7. **Weekly**: scheduled rescan of stored SBOMs against updated vulnerability DB.

---

## 6. Capability Matrix

| Capability | Implemented | Tool | Notes |
|------------|-------------|------|-------|
| Secret scanning (git history) | Yes | gitleaks | Custom rules in `.gitleaks.toml` |
| Verified secret scanning | Yes | trufflehog | `--only-verified` |
| GitHub push protection | Partial | GitHub repo setting | Must be enabled in repo settings (not code) |
| Dependency Review (PR gate) | Yes | `dependency-review-action` | Blocks CRITICAL/HIGH new deps |
| Vulnerability scanning (fs) | Yes | Trivy | `vuln,secret,license` scanners |
| Vulnerability scanning (image) | Yes | Trivy | On built Docker image |
| Policy-based package blocking | Yes | `check_approved_packages.py` | Reads `policy.yaml` |
| SBOM generation (source) | Yes | Trivy | CycloneDX, artifact + release |
| SBOM generation (image) | Yes | Trivy | CycloneDX, exact runtime inventory |
| Image vulnerability scan | Yes | Trivy | Fails build on CRITICAL/HIGH |
| Build attestation (SLSA L1) | Yes | GitHub Attestations | Provenance for Docker image |
| Weekly SBOM rescan | Yes | `sbom.yml` schedule | Cron `0 2 * * 0` |
| SAST (CodeQL) | Yes | CodeQL | JavaScript + Python |
| OIDC cloud auth (AWS) | Yes | `configure-aws-credentials` | No static keys; role ARN is placeholder |
| Egress restrictions | Yes | harden-runner | Allowlist in each job |
| Least-privilege permissions | Yes | `permissions:` key | Per-job in all workflows |
| Pinned action references | Partial | All `uses:` | Version tags used; resolve to commit SHAs before prod |
| OSSF Scorecards | No | `ossf/scorecard` | Not yet wired in |
| SAST schedule | Yes | CodeQL | Runs on push/PR/schedule |
| Dependabot | Yes | `.github/dependabot.yml` | Weekly for actions, npm, pip |

---

## 7. Improvement Roadmap

Short-term (do before production use):

1. **Resolve all action references to full commit SHAs.** Tags like `@v4` are mutable. Replace `actions/checkout@v4` with `actions/checkout@<sha> # v4` after reviewing the release.
2. **Replace the placeholder AWS account ID and role ARN** in `ci-secure.yml` with your own OIDC identity provider and role.
3. **Enable GitHub Secret Scanning + push protection** in repository settings (Settings → Security → Code security and analysis).
4. **Add real blocked packages** to `.github/security/policy.yaml` `blocked_packages` based on your organization's standards.
5. **Configure branch protection** to require the status checks from `dependency-review.yml`, `ci-secure.yml`, and `sbom.yml` before merging.

Medium-term:

6. **Wire in OSSF Scorecards** on a schedule to continuously score supply-chain hygiene.
7. **Add SLSA L3 provenance** (requires a trusted build service, not just GitHub Actions).
8. **Integrate SBOM into Dependency-Track or similar** for continuous vulnerability monitoring of stored SBOMs.
9. **Add a pre-commit hook** running gitleaks locally so secrets are caught before the developer even pushes.
10. **Implement reusable workflows** so multiple repos share the same security pipeline definition (with explicit secret pass-through, no `secrets: inherit`).

Long-term:

11. **Admission control at deploy time** — verify SBOM + attestation before deploying to production (e.g. via ArgoCD policy or Kyverno).
12. **Confidential computing / signed builds** — cosign signing of container images with a key stored in a KMS/HSM.
13. **Dynamic scanning (DAST)** — run OWASP ZAP or similar against deployed preview environments.

---

## 8. Quick Reference: Files to Edit When Adopting This Project

| File | What to change |
|------|---------------|
| `.github/security/policy.yaml` | Set `blocked_packages`, `allowed_licenses`, `egress_allowlist` for your org |
| `.gitleaks.toml` | Add/remove custom secret rules; adjust allowlist paths |
| `.trivyignore` | Add reviewed CVE exceptions with reason, owner, expiry |
| `.github/workflows/ci-secure.yml` | Replace AWS role ARN; add your registries to egress allowlist |
| `.github/workflows/sbom.yml` | Adjust SBOM retention, release attachment behavior |
| `.github/CODEOWNERS` | Add your security team |
| `scripts/check_approved_packages.py` | Extend to scan lockfiles (`package-lock.json`, `poetry.lock`) if you use them |
| `app/Dockerfile` | Replace base image digest with your own pinned, vetted base image |

---

**Next step after reading:** Push this repo to GitHub, enable Secret Scanning with push protection, and open a test PR to watch Dependency Review, gitleaks, and Trivy fire in real time. Then consult `docs/remediation-guide.md` to fix each finding.