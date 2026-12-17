# Remediation Guide

Use this guide when a CI check reports a finding. Confirm the affected file, package, image digest, and scanner output before changing policy or suppressing an alert.

## 1. Exposed credentials

**Detected by:** Gitleaks and TruffleHog.

1. Remove the credential from the current source.
2. Rotate or revoke it immediately. Assume a committed credential is compromised, even if the commit is later reverted.
3. Read credentials from the runtime environment or a secret manager; do not hardcode them or commit local `.env` files.
4. If the credential was committed in Git history, follow your incident process for history cleanup after rotation. Rewriting history does not replace rotation.
5. Add a narrow scanner allowlist only for a confirmed false positive, with a reason and review.

## 2. Vulnerable dependencies or container packages

**Detected by:** Trivy filesystem/image scans and Dependency Review.

1. Identify the exact package, installed version, vulnerability ID, and whether the package is present in the shipped image.
2. Upgrade to a fixed compatible version and update the lockfile where applicable.
3. Rebuild and rerun the relevant scan.
4. If no safe update is available, assess exploitability and compensating controls. Record the accepted risk in a tracked issue with an owner and review date; do not suppress the finding merely to make CI pass.
5. Do not suppress a finding solely to make CI pass.

## 3. Package-policy violations

**Detected by:** `scripts/check_approved_packages.py`.

1. Confirm that the dependency is needed and comes from an expected registry.
2. Prefer an approved alternative if one meets the requirement.
3. If the dependency is justified, update `.github/security/policy.yaml` in the same pull request and explain the use case.
4. Have the policy change reviewed by the maintainers responsible for dependency risk.

The script checks declared names in the sample Node.js and Python manifests. It is not a substitute for lockfile analysis, registry controls, or vulnerability scanning.

## 4. License inventory findings

**Reported by:** Trivy's license scanner.

1. Identify the package and the license expression reported by the scanner.
2. Check the package's actual license and applicable transitive-dependency obligations.
3. Ask the appropriate legal or compliance owner to assess obligations.
4. Document the decision in the pull request.

The current pipeline collects license information but does not enforce a custom license allowlist. Do not treat a successful CI run as legal approval.

## 5. Workflow or permission findings

**Detected by:** code review, GitHub security features, or workflow policy checks.

1. Pin third-party actions to a reviewed full commit SHA.
2. Set the minimum `GITHUB_TOKEN` permissions at workflow and job level.
3. Keep cloud credentials out of pull-request jobs, especially jobs that execute untrusted contribution code.
4. Review changes to workflows, policy files, and CODEOWNERS.
5. Require protected-branch reviews and successful status checks in repository settings.

## 6. AWS OIDC or ECR failures

1. Confirm that the workflow is running on a trusted push to the expected branch.
2. Confirm that the AWS OIDC provider uses `https://token.actions.githubusercontent.com` and audience `sts.amazonaws.com`.
3. Confirm that the IAM role trust policy matches the exact repository subject; avoid wildcard subjects.
4. Confirm that the role allows the required ECR actions on the intended repository and `ecr:GetAuthorizationToken` on `*`.
5. Confirm the ECR repository name, AWS account, and region match the workflow configuration.

Do not solve an authorization failure by granting administrator access or broad ECR permissions.

## 7. Image and SBOM findings

1. Use the image scan output for the exact image built by the workflow.
2. Treat the source SBOM and image SBOM as different inventories; use the image SBOM to understand the runtime image.
3. Retain the SBOM with the build or release it describes.
4. Before production deployment, add a separate, verified process for image signing/provenance and enforce it at the deployment boundary. This repository does not currently provide that verification.

## 8. Runner egress findings

The current harden-runner configuration is in audit mode. Review observed destinations and remove unexpected network access where possible. Do not claim that egress is blocked until the workflow is deliberately changed to block mode and the required endpoints have been validated in successful runs.
