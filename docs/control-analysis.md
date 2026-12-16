# Control Analysis — Why secure-cicd Has So Many Checks

First-principles review of every control in the secure-cicd pipeline, what threat each one closes, and whether any are unnecessary or redundant.

## 1. Objective from first principles

The project's README states three invariants:

1. **Workflow integrity** — only reviewed, pinned code runs in the pipeline
2. **Secret confinement** — secrets never live in code, are never exfiltrated, and are never over-privileged
3. **Artifact accountability** — every artifact has an SBOM, a vulnerability verdict, and a tamper-evident signature

First principles behind these invariants (from NIST SP 800-204D and OWASP CI/CD Security):

- **CI/CD is a privileged execution environment.** It reads your source, holds secrets that authenticate to clouds/registries/deploy targets, and produces artifacts that get deployed. If the pipeline is compromised, everything downstream is compromised. (NIST SP 800-204D: two security goals for CI/CD — actively defend the pipeline, and ensure integrity of upstream sources and artifacts.)
- **Supply chain attacks target multiple layers.** Attacks land on dependencies (dependency confusion, typosquatting, compromised maintainers), on CI/CD actions themselves (third-party workflow code), on secrets exfiltrated from job logs, and on build integrity (tampered artifacts). No single tool covers all of these. (OWASP CI/CD Security Cheat Sheet; OWASP Software Supply Chain Security Cheat Sheet.)
- **Defense in depth means layering controls that fail differently.** Two controls that catch the same bug with the same technique are redundant. Two controls that catch different attack stages, or the same stage with different detection engines, are complementary. The test for necessity is: *if you remove this control, is there an attack path that no remaining control closes?*

---

## 2. Control inventory — what each check closes

### A. Workflow integrity

| Control | Where | What it closes | First-principles justification |
|---------|-------|----------------|-------------------------------|
| Pinned `uses:` references (release tags, TODO: full SHAs) | All workflows | A compromised or maliciously updated third-party Action executing inside your pipeline with full job permissions. | OWASP CI/CD: third-party integrations and plugins are a supply-chain risk; pin to reviewed versions. |
| Least-privilege `permissions:` per job, no `secrets: inherit` | All workflows | A job reading/exfiltrating secrets it doesn't need; a compromised step gaining broader token scope than intended. | Principle of least privilege — every permission should be the minimum required. |
| CODEOWNERS | `.github/CODEOWNERS` | Unreviewed changes to security-critical files (workflows, policy.yaml) merging without security-team approval. | Separation of duties; change control for pipeline definitions (CSA advisory). |

### B. Secret confinement

| Control | Where | What it closes | First-principles justification |
|---------|-------|----------------|-------------------------------|
| gitleaks (git history + diff) | ci-secure.yml | Secrets committed in source, including historical commits (fetch-depth: 0). | Secret scanning detects accidental exposure in repositories (CSA advisory). |
| trufflehog (`--only-verified --fail`) | ci-secure.yml | Active, exploitable secrets (verified against the provider), not just regex-looking strings. | Different detection engine than gitleaks; verification reduces false positives and catches secrets gitleaks misses. |
| GitHub Secret Scanning + push protection | GitHub repo settings | Secrets blocked at push time, before they enter the repo. | Prevents secrets from ever landing in git history; push protection is a pre-receive control. |
| OIDC + `aws-actions/configure-aws-credentials` | ci-secure.yml | Long-lived `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` stored in GitHub Secrets — a bearer credential that leaks via logs, malicious Actions, or compromised maintainer accounts and works until revoked. | AWS/GitHub OIDC guidance: short-lived, per-run tokens tied to repo/ref/environment claims; nothing static to rotate or exfiltrate. |
| Secret masking (`GITHUB_TOKEN`, etc.) | GitHub Actions runtime | Accidental secret echo in job logs. | Standard GitHub behavior; defense against log-based exfiltration. |

### C. Dependency gating

| Control | Where | What it closes | First-principles justification |
|---------|-------|----------------|-------------------------------|
| Dependency Review (`fail-on-severity: CRITICAL,HIGH`) | dependency-review.yml (PRs) | New or vulnerable dependencies introduced in a PR before merge. | PR gate is the cheapest place to reject bad deps; SCA on pull requests (OWASP). |
| Trivy filesystem scan (`vuln,secret,license`) | ci-secure.yml | Existing vulnerabilities, secrets, and license violations across the whole repo, not just PR diffs. | Catches what Dependency Review misses (pre-existing issues, non-PR branches). |
| `check_approved_packages.py` allow-list gate | ci-secure.yml | Unapproved packages (not in `policy.yaml`) and explicitly blocked packages. | Allow-listing is stronger than deny-listing: unknown packages are rejected by default. Policy is version-controlled and reviewed. |
| `.trivyignore` (reviewed exceptions) | repo root | Documented, time-bound exceptions to Trivy findings (reason + owner + expiry). | Prevents alert fatigue from blocking legitimate exceptions while keeping them auditable. |

### D. Artifact accountability

| Control | Where | What it closes | First-principles justification |
|---------|-------|----------------|-------------------------------|
| SBOM (CycloneDX) generation | sbom.yml + ci-secure.yml | "What components and versions are inside this artifact?" — needed for vulnerability response (e.g., "am I affected by log4j?"). | OWASP DevSecOps guideline; SBOMs should be automated in CI/CD. |
| Image vulnerability scan (Trivy) | ci-secure.yml, sbom.yml | Known CRITICAL/HIGH vulnerabilities in the built container image. | SCA for container images; blocks deployment of images with known flaws. |
| Build provenance attestation (SLSA L1) | sbom.yml | "Which builder ran which build definition, from which source, to produce this digest?" — prevents attacker-built or laptop-built artifacts from being passed off as pipeline-built. | SLSA: SBOM says what's inside; provenance says how it was built; signature says evidence hasn't changed. They are complementary, not substitutes (Endor Labs analysis). |
| Weekly rescan of stored SBOMs | sbom.yml (cron) | Newly disclosed vulnerabilities in already-built artifacts that were clean at build time. | Vulnerability disclosure is continuous; a clean scan at build time does not mean clean forever. |
| Release attachment of SBOM | sbom.yml | Consumers get the ingredient list with the artifact, enabling downstream verification. | Artifact accountability extends to consumers, not just producers. |

### E. Pipeline behavior / runtime hardening

| Control | Where | What it closes | First-principles justification |
|---------|-------|----------------|-------------------------------|
| step-security/harden-runner (egress allowlist) | All workflows | Data exfiltration from a compromised job step (outbound connections to attacker C2 or external registries not on the allowlist). | If a dependency or Action is compromised, egress restriction limits what it can send out. |
| No cache in publish workflows | README / design | Cache poisoning — a previous malicious build persisting and influencing a subsequent trusted build. | SLSA isolation: build output must not depend on cache controlled by another build. |
| CodeQL SAST | ci-secure.yml | Vulnerabilities in first-party code (injection, insecure crypto, etc.). | Dependency scanning doesn't find bugs in your own code; SAST does. |
| Scorecards (mentioned in PLAN.md M6) | — | Supply-chain posture scoring across the repo (branches, permissions, dependencies). | Continuous posture measurement; helps detect drift over time. |

---

## 3. Redundancy audit — what overlaps, what's complementary

### Genuine redundancy (candidates for trimming)

| Overlap | Details | Verdict |
|---------|---------|---------|
| gitleaks + trufflehog + GitHub Secret Scanning + Trivy fs secret scan | Four tools scanning for secrets. gitleaks (git history), trufflehog (verified secrets), GitHub Secret Scanning (platform-native, push protection), Trivy fs (filesystem secrets). | **Complementary but heavy.** gitleaks + trufflehog differ in detection engine. GitHub Secret Scanning is platform-native and low-friction. Trivy fs secret scan overlaps significantly with gitleaks/trufflehog for filesystem secrets. If trimming one, Trivy's secret scanning is the most redundant given gitleaks + trufflehog already cover it. |
| Dependency Review + `check_approved_packages.py` | Both gate dependencies. Dependency Review is PR-scoped and CVE-focused; the Python script is allow-list-focused and applies to the whole repo. | **Complementary.** Different gate (PR vs main), different mechanism (CVE vs allow-list). Keep both. |
| Trivy fs scan + Trivy image scan | Same tool, different targets. | **Not redundant.** Filesystem scan vs container image scan are different surfaces. |
| SBOM + image scan + attestation | All run on the built artifact. | **Not redundant.** SBOM = contents, image scan = vulnerabilities, attestation = provenance. Per OWASP/Endor Labs, none substitutes for another. |

### Areas that are "done but optional"

| Control | Status | Notes |
|---------|--------|-------|
| Scorecards | PLAN.md M6 lists it, but no Scorecards workflow file exists in `.github/workflows/` | Not implemented yet. Adds continuous posture measurement; low effort via `ossf/scorecard-action`. Nice-to-have, not critical. |
| `GITLEAKS_LICENSE_KEY` | Optional in README | Only needed for gitleaks pro rules. Free rules in `.gitleaks.toml` work without it. |
| Push protection | Recommended in getting-started, requires GitHub Advanced Security | Platform feature, not a workflow file. High value for secret confinement. |

### What's missing relative to first principles

| Gap | Why it matters | Source |
|-----|----------------|--------|
| No `permissions: {}` at top level of workflows | Top-level permissions apply to all jobs; a more restrictive default reduces blast radius if a job forgets to declare its own. | AWS/GitHub OIDC guidance: grant each job only what it uses; some jobs need no `GITHUB_TOKEN` at all. |
| No separate test/prod OIDC roles | ci-secure.yml uses one role ARN for all builds. If test and prod share a role, a compromised test pipeline could assume the prod role. | AWS Builder Center: create separate roles per environment. |
| `uses:` pinned to release tags, not full commit SHAs | A tag can be retagged to a different commit. Full SHA pins are immutable. | PLAN.md notes this as a pre-production to-do; OWASP recommends pinning to reviewed versions. |
| No fork/PR isolation for OIDC | Pull requests from forks can't safely receive `id-token: write`; a malicious fork PR could exfiltrate the OIDC token if permissions are too broad. | GitHub docs / AWS guidance: never grant `id-token` to fork PRs. |

---

## 4. First-principles verdict

**Is the project over-checked?**

No — but it is *defense-in-depth heavy*, which is appropriate for the stated objective (CI/CD as a privileged execution environment). Each invariant maps to a distinct threat class:

- **Workflow integrity** → pinned actions + least privilege + CODEOWNERS
- **Secret confinement** → gitleaks + trufflehog + push protection + OIDC
- **Dependency gating** → Dependency Review + Trivy fs + allow-list script
- **Artifact accountability** → SBOM + image scan + attestation + weekly rescan
- **Pipeline behavior** → egress allowlist + no publish cache + CodeQL

**What can safely be trimmed or deferred:**

1. **Trivy filesystem secret scan** — most redundant given gitleaks + trufflehog + GitHub Secret Scanning already cover secrets. Remove `secret` from `scanners:` in ci-secure.yml if you want fewer duplicate findings.
2. **Scorecards** — not yet implemented; defer unless you want continuous supply-chain posture scoring.
3. **`GITLEAKS_LICENSE_KEY`** — optional; skip unless you have a pro license.

**What must be done before production (not optional):**

1. Replace placeholder AWS role ARN (`123456789012`) with your real role.
2. Pin all `uses:` actions to full commit SHAs.
3. Create separate OIDC roles per environment (test vs prod).
4. Enable GitHub Secret Scanning + push protection.
5. Review and approve `.gitleaks.toml` rules and `.trivyignore` exceptions.

## 5. Sources

- NIST SP 800-204D: Strategies for the Integration of Software Supply Chain Security in DevSecOps CI/CD Pipelines (Feb 2024)
- OWASP CI/CD Security Cheat Sheet — cheatsheetseries.owasp.org
- OWASP Software Supply Chain Security Cheat Sheet — cheatsheetseries.owasp.org
- OWASP DevSecOps Guideline — Artifact Signing and Provenance
- SLSA v1.2 Build Requirements and Provenance spec — slsa.dev
- SLSA: SBOM + SLSA — slsa.dev/blog/2022/05/slsa-sbom
- Endor Labs: Build provenance in a software factory (SBOM vs provenance vs signature)
- AWS Builder Center: Secretless CI/CD on AWS with GitHub Actions OIDC
- GitHub Docs: Configuring OpenID Connect in Amazon Web Services
- CSA Singapore: Advisory on Securing the Software Supply Chain and Development Workflows (AD-2026-003)
