# Remediation Guide

This document explains each finding class the secure-cicd pipeline detects
and how to remediate it.

## 1. Hardcoded secrets (gitleaks / trufflehog)

**Finding:** A password, API key, token, or private key committed to source.

**Remediation:**
1. Remove the secret from the file.
2. Replace with an environment variable reference:
   ```python
   api_key = os.environ.get("API_KEY")
   ```
3. Rotate the exposed secret immediately — assume it is compromised.
4. Add the secret to GitHub repository secrets (Settings → Secrets), never to code.

## 2. Vulnerable dependencies (Trivy / Dependency Review / CodeQL)

**Finding:** A package with a known CVE at CRITICAL or HIGH severity.

**Remediation:**
1. Upgrade the package to a patched version.
2. If no patch exists, add a `.trivyignore` entry with reason, owner, and expiry.
3. For Dependency Review failures, remove or downgrade the new dependency in the PR.

## 3. Unapproved packages (policy gate)

**Finding:** A package listed in `blocked_packages` in `.github/security/policy.yaml`.

**Remediation:**
1. Replace with an approved alternative.
2. If the package is genuinely needed, update `policy.yaml` and request
   security-team review via PR (CODEOWNERS requires approval).

## 4. Disallowed licenses (Trivy license scanner)

**Finding:** A package under a license not in `allowed_licenses`.

**Remediation:**
1. Replace with a library under an allowed license (MIT, Apache-2.0, BSD-3-Clause, ISC).
2. Or add the license to `policy.yaml` with security-team approval.

## 5. Workflow integrity

**Finding:** Unpinned action reference (`@master`, `@main`), `secrets: inherit`,
or over-privileged `permissions`.

**Remediation:**
1. Pin every `uses:` to a full commit SHA (e.g. `actions/checkout@<sha> # v4.1.1`).
2. Replace `secrets: inherit` with explicit secret pass-through.
3. Set `permissions:` to the minimum required per job.

## 6. OIDC vs static credentials

**Finding:** `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` stored as repository secrets.

**Remediation:**
1. Configure an OIDC identity provider in AWS.
2. Use `aws-actions/configure-aws-credentials` with `role-to-assume` and
   `oidc-federation` instead of static keys.
3. Delete the static key secrets from the repository.

## 7. Artifact accountability

**Finding:** No SBOM, no image scan, or no attestation for a release artifact.

**Remediation:**
1. Ensure `sbom.yml` runs on every push to main and on release.
2. Attach the CycloneDX SBOM to the GitHub Release.
3. Verify the SLSA provenance attestation before deploying.

## 8. Egress exfiltration

**Finding:** A compromised job could exfiltrate secrets via outbound network.

**Remediation:**
1. `step-security/harden-runner` with `egress-policy: block` and an
   `allowed-endpoints` allowlist.
2. Review and update the allowlist when adding new external dependencies.