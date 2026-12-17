# Operations

Use this page to respond to CI findings and diagnose common workflow failures. Inspect the failing job and exact scanner output before changing code or policy.

## Triage workflow failures

1. Open **Actions**, select the failed run, and open the failed job.
2. Identify the first failing step and read its complete error.
3. Determine whether it is a configuration error, a security finding, or an external service/network issue.
4. Fix the cause, rerun the workflow, and record relevant evidence in the pull request.

| Symptom | Check |
|---|---|
| \`AssumeRoleWithWebIdentity\` or OIDC denied | Confirm trusted ref; verify OIDC provider, \`aud\`, exact \`sub\`, role ARN, and account |
| \`RepositoryNotFoundException\` or ECR \`AccessDenied\` | Confirm ECR repository name, account, Region, and IAM scope |
| Image artifact missing | Confirm container job completed and artifact name matches publisher input |
| Image ID mismatch | Do not push; verify artifact and outputs came from the same container job |
| Docker cannot pull base image | Check image name, registry availability, and Dockerfile |
| Trivy reports HIGH/CRITICAL findings | Treat as a blocking finding; identify package and fixed version |
| SARIF upload permission error | Grant \`security-events: write\` to the caller job |
| Gitleaks/TruffleHog finding | Treat the credential as exposed until verified otherwise |

## Remediate findings

### Exposed credentials

1. Revoke or rotate the credential immediately.
2. Remove it from current source and use GitHub Secrets or a secret manager.
3. If it exists in Git history, follow the incident process for history cleanup after rotation.
4. Add a narrow scanner exception only for a confirmed false positive, with a documented reason.

Removing a secret from the latest commit does not make a previously committed credential safe.

### Vulnerable dependencies or image packages

1. Identify the package, installed version, vulnerability ID, and whether it is in the shipped image.
2. Upgrade to a fixed compatible version and update the lockfile.
3. Rebuild and rerun the scans.
4. If no fix exists, document the risk, owner, rationale, compensating controls, and review date. Do not suppress findings merely to make CI pass.

### Package-policy violation

Confirm the package is necessary and comes from an expected source. Prefer an approved alternative. If justified, update \`.github/security/policy.yaml\` in a reviewed pull request and explain the reason.

The checker evaluates declared package names; it is not a complete dependency, lockfile, or registry security control.

### License finding

Verify the package's actual license and obligations with the appropriate legal or compliance owner. Trivy inventory is not legal approval.

### Workflow or permission issue

Review action SHA pins, job-level \`GITHUB_TOKEN\` permissions, secret exposure, OIDC scope, and branch protection. Do not resolve permission failures by granting administrator access or broad cloud permissions.

## AWS publishing checks

- OIDC provider URL: \`https://token.actions.githubusercontent.com\`
- AWS audience: \`sts.amazonaws.com\`
- IAM trust policy: exact consumer repository and trusted ref/environment; avoid wildcard subjects.
- IAM permissions: only required ECR actions, scoped to the target repository where supported.
- \`ecr:GetAuthorizationToken\` requires \`Resource: "*"\`; keep that permission separate from repository-scoped upload actions.
- ECR account, Region, and repository must match the configured secrets and role policy.

See [AWS deployment](deployment.md) for initial setup.

## Known boundaries

- Runner hardening is in audit mode; outbound traffic is observed, not blocked.
- The publisher verifies image ID but does not sign the image or verify provenance.
- A PR run does not prove the AWS publishing path works.
- Source SBOM and image SBOM describe different inventories.
- ECR-native scan status is separate from the Trivy scan performed in GitHub Actions.
