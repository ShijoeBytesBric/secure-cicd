# Deployment Guide — secure-cicd

End-to-end steps to deploy this repository to GitHub and enable the CI/CD pipeline. All commands run from `/home/shijoe/Projects/secure-cicd` unless noted.

> **AWS documentation review:** AWS IAM and GitHub Actions OIDC guidance checked on 16 December 2026. AWS console labels can change; use the linked official documentation if the console differs.

## Prerequisites

- Git installed locally
- A GitHub account with repository creation rights
- An AWS account with permission to create IAM OIDC identity providers, roles, and policies
- The sample app compiles locally (verified in `PLAN.md` milestone M7)
- The AWS Region and AWS resources required by the workflow are known (for example, the ECR repository and its Region)

## Security design principles (why this deployment uses OIDC)

1. **Long-lived credentials are the root risk.** Static `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` values are bearer credentials: anyone who obtains them has standing access until they are rotated or deleted. They leak through logs, malicious Actions, or compromised maintainer accounts.
2. **OIDC replaces static keys with short-lived, per-run tokens.** GitHub mints a fresh OIDC token for every job run, bound to claims that describe *which repository, branch, or environment is running*. AWS STS exchanges that token for temporary credentials that expire when the session ends. Nothing static is stored in GitHub, so there is nothing to rotate or exfiltrate.
3. **The IAM trust policy is the gatekeeper.** It determines *who* can assume the role. AWS now enforces identity-provider controls for GitHub's shared OIDC provider: the trust policy must evaluate `token.actions.githubusercontent.com:sub` (or `job_workflow_ref`), otherwise role creation or modification fails with `MalformedPolicyDocument`. The trust policy is the first and most important control.
4. **The IAM permissions policy determines *what*.** It determines which AWS API actions the assumed role can call, on which resources. Grant only what the workflow actually needs. The `build` job currently assumes the role but calls no AWS service API after assume-role, so no ECR or other service permissions are required today.
5. **Defense in depth.** Multiple independent layers reduce blast radius: trust policy scoping, least-privilege permissions policy, `id-token: write` limited to the AWS-authenticating job, pinned action references, egress restrictions, and no `secrets: inherit`.

## Phase 1 — Local preparation

### 1. Initialize git and commit

```bash
cd /home/shijoe/Projects/secure-cicd
git init
git add .
git commit -m "Initial commit: secure-cicd reference pipeline"
```

### 2. Prepare the AWS role ARN placeholder

In `.github/workflows/ci-secure.yml`, find the `aws-actions/configure-aws-credentials` step and its `role-to-assume` value.

Keep a placeholder until the role has been created in Phase 3:

```yaml
role-to-assume: arn:aws:iam::YOUR_ACCOUNT_ID:role/github-actions-role
```

Do not commit AWS access keys or other long-lived credentials. This deployment uses GitHub OIDC and temporary AWS credentials.

**Why:** Long-lived keys are bearer credentials — anyone who obtains them has standing access until they are rotated. OIDC mints a fresh, short-lived token for every job run, bound to claims that describe *which repository, branch, or environment is running*, so there is nothing static to steal or rotate.

### 3. Pin GitHub Actions to full commit SHAs

Before production use, pin every third-party and first-party action to a verified full-length commit SHA. A release tag can move; a full SHA is immutable. Keep a comment with the corresponding release version so updates remain understandable.

Review all `uses:` references in at least:

- `.github/workflows/ci-secure.yml`
- `.github/workflows/sbom.yml`
- `.github/workflows/dependency-review.yml`

To resolve an action to its full commit SHA, check the action's official repository (releases page or commit history) or query the GitHub API. Do not copy an unverified SHA from an example. The versions recorded in an earlier draft of this guide are not a reliable current-version list — resolve each action's currently maintained release deliberately.

## Phase 2 — Create the GitHub repository

### 4. Create an empty repository on GitHub

1. Go to [https://github.com/new](https://github.com/new).
2. Repository name: `secure-cicd` (or your preferred name).
3. Description: optional.
4. Visibility: Public or Private, according to your project requirements.
5. Do not select **Add a README file**, **Add .gitignore**, or **Choose a license** if those files already exist locally.
6. Select **Create repository**.
7. Copy the repository's HTTPS or SSH URL.

### 5. Connect and push

```bash
cd /home/shijoe/Projects/secure-cicd
git remote add origin https://github.com/YOUR-USERNAME/secure-cicd.git
git branch -M main
git push -u origin main
```

This push should trigger `ci-secure.yml` if its `on.push` configuration includes `main`. The first run may fail until the AWS role and any required repository settings are configured.

## Phase 3 — AWS OIDC setup (no static keys)

This project uses GitHub's OIDC identity token to obtain short-lived AWS credentials. Do **not** create or store `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` repository secrets for this workflow.

### First principles: what the three pieces do, and why they are separate

Before running the steps, understand the split. AWS OIDC for GitHub Actions answers three distinct questions, and each question maps to a separate component:

| Question | Component | File in this repo | What it controls |
|----------|-----------|-------------------|------------------|
| **Who is allowed to talk to AWS?** | OIDC identity provider | — (created once per AWS account) | Whether AWS trusts tokens issued by `https://token.actions.githubusercontent.com` at all. |
| **Which GitHub workflows may assume this role?** | Trust policy | `.github/security/ecr-push-trust-policy.json` | Which repository, branch, and audience can call `sts:AssumeRoleWithWebIdentity` on this role. |
| **What can the assumed role do in AWS?** | Permissions policy | `.github/security/ecr-push-policy.json` | Which ECR API actions the role may call, and on which repository ARN. |

**Why separate trust from permissions:** Trust is identity ("who are you?"); permissions are authorization ("what may you do?"). If you combine them, you cannot update one without touching the other, and you risk over-privileging a principal just to broaden its identity scope, or vice versa. Keeping them separate lets you rotate the trust policy (e.g., add a new branch) without re-reviewing the permissions policy, and vice versa.

**Why the ECR repository must exist before the IAM policy:** IAM does not validate that a resource ARN exists when you create or attach a policy. The policy will attach cleanly even if the repository is missing, but every ECR call will fail at runtime with `RepositoryNotFoundException`. Provision the repository first.

**Why `StringEquals` on `sub`, not `StringLike`:** `StringLike` with wildcards trusts a broader surface than you explicitly name. `StringEquals` admits only the exact repository and branch you list. This is the least-privilege default.

**Why `id-token: write` is required:** The workflow job must have permission to request an OIDC token from GitHub. Without it, no token is minted, AWS STS has nothing to exchange, and role assumption fails. `id-token: write` does **not** grant AWS access by itself; AWS access is governed entirely by the role's trust policy and attached permissions policy.

---

### 6. Check whether the GitHub OIDC provider already exists

**Why:** The OIDC provider is AWS's trust anchor for GitHub tokens. It is created once per AWS account and reused by every role that needs GitHub OIDC access. Creating a duplicate is harmless but unnecessary.

1. Sign in to the AWS Management Console.
2. Open **IAM**: [https://console.aws.amazon.com/iam/](https://console.aws.amazon.com/iam/).
3. In the navigation pane, open **Identity providers**.
4. Look for the provider URL `https://token.actions.githubusercontent.com`.
5. If it already exists in this AWS account, reuse it; do not create a duplicate.
6. If it does not exist, choose **Add provider**:
   - Provider type: **OpenID Connect**
   - Provider URL: `https://token.actions.githubusercontent.com`
   - Audience: `sts.amazonaws.com`
   - Choose **Add provider**.

AWS normally validates the provider's TLS certificate using its trusted CA library. A thumbprint is a fallback mechanism in specified circumstances; do not blindly copy an old thumbprint from an unrelated guide. Follow AWS's thumbprint guidance only if AWS requires you to configure or update one.

---

### 7. Create the ECR repository (prerequisite for the IAM policy)

**Why:** The IAM permissions policy references a specific repository ARN (`arn:aws:ecr:us-east-1:ACCOUNT:repository/secure-cicd`). The repository must exist before you attach the policy, because runtime ECR calls will fail otherwise. Do not give the CI role `ecr:CreateRepository` — provision the repo separately as infrastructure, then scope the role to `ecr:*` actions on the existing repo only.

Create the repository in the same Region you will use in the workflow (`us-east-1` by default):

```bash
# From the repo root
cd /home/shijoe/Projects/secure-cicd

# 1. Create the private ECR repository (replace region and name as needed)
aws ecr create-repository \
  --repository-name secure-cicd \
  --region us-east-1 \
  --image-scanning-configuration scanOnPush=true \
  --image-tag-mutability MUTABLE

# 2. Record the repository ARN from the output. It will look like:
#    arn:aws:ecr:us-east-1:123456789012:repository/secure-cicd
#
# 3. Confirm that ARN matches the Resource value in
#    .github/security/ecr-push-policy.json before attaching the policy.
```

**Create the repository (Console):**

1. Sign in to the [AWS Management Console](https://console.aws.amazon.com/).
2. Open **Amazon ECR** (use the service search bar at the top if you don't see it in the sidebar).
3. In the left navigation pane, choose **Repositories**.
4. Choose **Create repository**.
5. **Visibility settings:** choose **Private**.
6. **Repository name:** enter `secure-cicd`. This must match the repository name in `.github/security/ecr-push-policy.json` exactly.
7. **Tag mutability:** choose **Mutable** (allows retagging; choose Immutable if you want to prevent overwriting existing image tags).
8. **Scan on push:** choose **Enable** (recommended — scans images for vulnerabilities when they are pushed).
9. **Encryption:** leave **Default encryption** (AES-256) unless your organization requires AWS KMS.
10. Choose **Create repository**.
11. After creation, the repository details page opens. Copy the **Repository ARN** from the top of the page. It looks like:
    ```
    arn:aws:ecr:us-east-1:123456789012:repository/secure-cicd
    ```
12. Open `.github/security/ecr-push-policy.json` and confirm that the `Resource` value in every statement matches this ARN exactly (same account ID, region, and repository name). Replace `123456789012` and `us-east-1` if needed.

> **Important:** Do **not** add `ecr:CreateRepository` to the CI role's permissions policy just to cover this step. Provision the repository separately (infrastructure), then scope the CI role's policy to `ecr:*` actions on the existing repository only. The role should push to and pull from an existing repo, not create one.

After the repository exists and the policy ARNs match, proceed to Step 8 to create the IAM permissions policy.

---

### 8. Create a dedicated IAM permissions policy for the workflow

**Why:** The permissions policy is the *authorization* layer. It answers: once AWS trusts that this request came from `ShijoeBytesBric/secure-cicd` on `main`, what AWS APIs may the caller invoke, and on which resources? Scoping this to one ECR repository limits blast radius if the role is ever compromised.

**What the policy contains (and why):**

| Statement | Action scope | Resource | Reason |
|-----------|-------------|----------|--------|
| `AllowECRAuthorizationToken` | `ecr:GetAuthorizationToken` | `*` | Registry-level action — authenticates to the whole ECR registry, not a single repository. `Resource: *` is required by this action. Repository access is still controlled by the scoped statements below. |
| `AllowECRRepositoryPushOperations` | `ecr:BatchCheckLayerAvailability`, `ecr:InitiateLayerUpload`, `ecr:UploadLayerPart`, `ecr:CompleteLayerUpload`, `ecr:PutImage` | `arn:aws:ecr:us-east-1:ACCOUNT:repository/secure-cicd` | Image-push actions scoped to one repository. |
| `AllowECRRepositoryReadOperations` | `ecr:BatchGetImage`, `ecr:GetDownloadUrlForLayer`, `ecr:BatchCheckLayerAvailability`, `ecr:DescribeImages`, `ecr:ListImages` | `arn:aws:ecr:us-east-1:ACCOUNT:repository/secure-cicd` | Pull/verify and metadata — needed for multi-stage builds, cache-from, and debugging push failures. |

**Create the policy (AWS CLI):**

```bash
# From the repo root
cd /home/shijoe/Projects/secure-cicd

# 1. Edit the placeholder values in .github/security/ecr-push-policy.json first:
#    - Replace 123456789012 with your AWS account ID
#    - Replace us-east-1 with your ECR region if different
#    - Replace secure-cicd with your exact ECR repository name

# 2. Create the customer-managed policy
aws iam create-policy \
  --policy-name github-actions-ecr-push \
  --policy-document file://.github/security/ecr-push-policy.json \
  --description "Least-privilege ECR push/pull policy for secure-cicd GitHub Actions OIDC role"

# 3. Record the policy ARN from the output. It will look like:
#    arn:aws:iam::123456789012:policy/github-actions-ecr-push
```

**Create the policy (Console):**

1. Open **IAM → Policies → Create policy**.
2. Choose the **JSON** tab and paste the contents of `.github/security/ecr-push-policy.json` (after replacing placeholder values).
3. Choose **Next**, name the policy `github-actions-ecr-push`, add a description, and create it.

> **Inspection finding:** The `build` job in `.github/workflows/ci-secure.yml` currently assumes the role via OIDC and then only runs `docker build` + Trivy scans locally — it does **not** yet push to ECR or call any AWS service API after assume-role. No service permissions are required today. The policy above is ready for when you add an ECR push step (`aws ecr get-login-password` + `docker push`). Until then, the role's trust policy (Step 9) is the control that matters.

Do not attach `AmazonEC2ContainerRegistryPowerUser` automatically just because it is convenient. Prefer a reviewed custom policy scoped to the resources and actions used by the pipeline. If the workflow deploys to other AWS services, add only the corresponding required actions and resource scopes.

**Important:** The exact policy cannot be finalized from this deployment guide alone. Inspect the actual workflow commands and deployment targets before writing the policy. Validate the result with IAM policy validation / IAM Access Analyzer and a test run.

**Validate before attaching:**

```bash
# Check the policy with IAM Access Analyzer (recommended before attaching)
aws accessanalyzer validate-policy \
  --policy-document file://.github/security/ecr-push-policy.json \
  --policy-type IDENTITY_POLICY
```

---

### 9. Create the IAM role and configure its trust relationship

**Why:** The role is the identity that GitHub Actions assumes. Its trust relationship answers: *which external identities may call `sts:AssumeRoleWithWebIdentity` on this role?* Without a restrictive `sub` condition, any GitHub repository in the world could assume this role because every GitHub OIDC token is issued by the same provider (`token.actions.githubusercontent.com`). The trust policy is the first and most important security control.

The trust policy file is version-controlled at `.github/security/ecr-push-trust-policy.json`. Before creating the role, replace the placeholder account ID (`123456789012`) and the GitHub subject (`YOUR-ORG/secure-cicd`) with your real values.

**What the trust policy contains (and why):**

| Element | Value | Reason |
|---------|-------|--------|
| `Principal.Federated` | `arn:aws:iam::ACCOUNT:oidc-provider/token.actions.githubusercontent.com` | Identifies GitHub's shared OIDC provider in your AWS account. Without this, AWS does not know to trust GitHub's tokens. |
| `Action` | `sts:AssumeRoleWithWebIdentity` | The OIDC federation action. This is the only action the trust policy needs. |
| `Condition.StringEquals.aud` | `sts.amazonaws.com` | AWS audience for GitHub Actions OIDC. This claim is single-valued — use `StringEquals` only, no qualifiers or wildcards. |
| `Condition.StringEquals.sub` | `repo:YOUR-ORG/secure-cicd:ref:refs/heads/main` | Restricts assumption to the `main` branch of one repository. `StringEquals` admits nothing the condition does not explicitly name. |

**Create the role (AWS CLI):**

```bash
# From the repo root
cd /home/shijoe/Projects/secure-cicd

# 1. Edit the placeholder values in .github/security/ecr-push-trust-policy.json first:
#    - Replace 123456789012 with your AWS account ID
#    - Replace YOUR-ORG with your GitHub organization or username
#    - For repositories created after July 15, 2026 (or that opted in to immutable subject claims),
#      the sub claim uses the ID-based format:
#      repo:YOUR-ORG@ORG_ID/secure-cicd@REPO_ID:ref:refs/heads/main
#      Check your repository's emitted sub claim and match the trust policy to it exactly.
#      A trust policy written for the name-only form will not match an ID-based subject claim.

# 2. Create the role with the trust policy
aws iam create-role \
  --role-name github-actions-role \
  --assume-role-policy-document file://.github/security/ecr-push-trust-policy.json \
  --description "GitHub Actions OIDC role for secure-cicd CI/CD pipeline"

# 3. Attach the permissions policy created in Step 8
aws iam attach-role-policy \
  --role-name github-actions-role \
  --policy-arn arn:aws:iam::123456789012:policy/github-actions-ecr-push
```

**Create the role (Console):**

1. In IAM, open **Roles** and choose **Create role**.
2. For trusted entity type, choose **Web identity**.
3. Select the identity provider `token.actions.githubusercontent.com`.
4. Select audience `sts.amazonaws.com`.
5. Choose **Next**.
6. On the permissions page, attach the customer-managed policy created in Step 8 (`github-actions-ecr-push`).
7. Set the role name to `github-actions-role`.
8. Review and create the role.

**After role creation: verify the trust relationship**

1. Open the `github-actions-role` role in IAM.
2. Choose the **Trust relationships** tab.
3. Choose **Edit trust policy** and confirm the JSON matches `.github/security/ecr-push-trust-policy.json` with your real values substituted.
4. The `sub` condition must use `StringEquals` (not `StringLike`) and must reference your exact repository and branch, not a wildcard.

**Trust-policy security notes:**

- Keep the `aud` condition equal to `sts.amazonaws.com`.
- Use `StringEquals` (not `StringLike`) for the `sub` claim whenever you can name the exact repository and branch. `StringLike` with wildcards trusts a broader surface than necessary.
- Restrict `sub` to the exact repository and branch that should assume this role. Avoid broad patterns such as `repo:YOUR-ORG/secure-cicd:*` unless you have deliberately assessed and accepted the additional trust scope.
- **Immutable subject claims:** For repositories created after July 15, 2026 (or that have opted in to immutable subject claims), the `sub` claim includes immutable owner and repository IDs, for example `repo:YOUR-ORG@123456/secure-cicd@456789:ref:refs/heads/main`. Check which format your repository emits and match the trust policy to it exactly. A trust policy written for the name-based format will not match an ID-based subject claim.
- For a pull-request workflow, GitHub can issue a different subject, such as `repo:ORG/REPO:pull_request`. Do not add that subject automatically. Decide whether pull-request jobs genuinely need AWS access; normally, untrusted pull-request code should not receive deployment credentials.
- If the workflow uses a GitHub Environment, the `sub` claim format is environment-based (for example, `repo:YOUR-ORG/secure-cicd:environment:production`) rather than branch-based. In that case, use the exact subject format emitted by GitHub and protect the environment with required reviewers and deployment-branch restrictions.
- AWS now applies **identity-provider controls** to recognized shared OIDC providers, including GitHub Actions. For GitHub, the trust policy must evaluate the required `token.actions.githubusercontent.com:sub` claim or the supported `token.actions.githubusercontent.com:job_workflow_ref` claim. A policy that omits the required claim can fail with `MalformedPolicyDocument`. Identity-provider controls are enforced when you create the role and when you modify its trust policy; existing roles are not retroactively checked until you change their trust policy.
- Use `job_workflow_ref` only when you intentionally want to trust a particular reusable workflow and have verified the claim value and AWS policy syntax. It is not a reason to remove repository/workflow restrictions.

---

### 10. Record the role ARN and update the workflow

**Why:** The workflow needs the exact role ARN to tell AWS STS which role to assume. The ARN is an identifier, not a secret — it belongs in the workflow configuration.

```bash
# 1. Get the role ARN from IAM
aws iam get-role \
  --role-name github-actions-role \
  --query 'Role.Arn' \
  --output text

# Output will look like:
# arn:aws:iam::123456789012:role/github-actions-role

# 2. Update .github/workflows/ci-secure.yml — replace the placeholder in
#    the aws-actions/configure-aws-credentials step with the exact ARN:
#
#    role-to-assume: arn:aws:iam::123456789012:role/github-actions-role
#
# 3. Confirm that the aws-region value matches the Region containing the
#    target ECR repository.
#
# 4. Commit and push:
git add .github/workflows/ci-secure.yml
git commit -m "fix: configure GitHub Actions AWS OIDC role ARN"
git push origin main
```

- `role-session-name` includes the GitHub run ID so CloudTrail events are attributable to a specific workflow run.
- `role-duration-seconds` bounds the session lifetime (valid range 900–43200, but never more than the role's configured maximum session duration). Size it to the job's actual needs; shorter is safer.
- `allowed-account-ids` causes the action to fail if the assumed credentials belong to a different AWS account, preventing accidental cross-account assumption.

Replace `YOUR_ACCOUNT_ID` and `YOUR_AWS_REGION` with your real values. Do not put static AWS credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) in the workflow or in repository secrets.

**Verify the trust policy matches what you deployed:**

```bash
aws iam get-role \
  --role-name github-actions-role \
  --query 'Role.AssumeRolePolicyDocument'
```

Confirm the `sub` claim matches your repository's actual emitted subject claim (name-only or immutable ID-based format). If your repository emits immutable subject claims and the trust policy uses the name-only form, `AssumeRoleWithWebIdentity` will fail with `Not authorized to perform sts:AssumeRoleWithWebIdentity`.

---

### 11. Verify the GitHub Actions workflow permissions

**Why:** The job that calls `configure-aws-credentials` must be allowed to request an OIDC token from GitHub. Without `id-token: write`, the action cannot mint a token and AWS STS has nothing to exchange.

The workflow or the AWS-authenticating job must grant permission to request an OIDC token. Add or verify these permissions at the narrowest practical scope:

```yaml
permissions:
  contents: read
  id-token: write
```

`id-token: write` allows the job to request an OIDC token. It does **not** grant permission to write to AWS resources; AWS access is determined by the IAM role's trust policy and attached permissions policies.

If other jobs need different permissions, set permissions per job rather than granting broad permissions to the entire workflow. Check that the job invoking `configure-aws-credentials` is the job with `id-token: write`.

Then commit and push the role ARN and workflow permission changes:

```bash
git add .github/workflows/ci-secure.yml
git commit -m "fix: configure GitHub Actions AWS OIDC role"
git push origin main
```

## Phase 4 — GitHub repository settings

### 12. Enable GitHub security features

1. Open the repository on GitHub.
2. Go to **Settings → Security** (the exact menu grouping can vary).
3. Review **Code security and analysis**.
4. Enable secret scanning and push protection if available for the repository and its plan.
5. Enable any other security features required by your organization.

Availability of some security features depends on repository visibility, organization settings, and GitHub plan. Do not assume GitHub Advanced Security is included for every repository.

### 13. Add repository secrets only when required

1. Open **Settings → Secrets and variables → Actions**.
2. Add `GITLEAKS_LICENSE_KEY` only if your configured Gitleaks action requires a paid license.
3. Skip it if the workflow uses the free functionality configured in `.gitleaks.toml`.

Do **not** add `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, or `GITHUB_TOKEN` for this OIDC setup. GitHub provides `GITHUB_TOKEN` automatically, subject to the workflow's `permissions` configuration.

## Phase 5 — Trigger and verify

### 14. Push a change to start the pipeline

```bash
git add .
git commit -m "chore: verify secure CI pipeline"
git push origin main
```

### 15. Watch the workflow run

1. Open the repository's **Actions** tab.
2. Open **Secure CI Pipeline**.
3. Inspect the jobs configured in the workflow, such as `secret-scan`, `dependency-scan`, `sast`, and `build`.
4. Open each job and inspect its step output.
5. Confirm that the AWS credentials step successfully assumes `github-actions-role` and that the subsequent AWS operation can access only the intended resources.

### 16. Test the pull-request gate

1. Create a feature branch.
2. Make a small change and push the branch.
3. Open a pull request against `main`.
4. Confirm that `dependency-review.yml` runs and applies the configured dependency policy.
5. Confirm that `ci-secure.yml` runs on pull requests if its trigger configuration includes `pull_request`.
6. Verify that pull-request jobs do not receive AWS deployment credentials unless that access is explicitly required and safely restricted.

### 17. Verify results

- **Actions tab:** expected jobs complete successfully.
- **AWS:** the role's CloudTrail events show the expected `AssumeRoleWithWebIdentity` activity.
- **Security tab:** review secret-scanning alerts, CodeQL results, and Trivy findings where configured.
- **IAM:** confirm the role's permissions are limited to the resources the pipeline needs.
- If a job fails, open the failed step, inspect the error, fix the configuration, and push a new commit.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | Trust policy does not match the token's issuer, audience, or subject | Verify the provider URL, `aud`, and exact GitHub `sub` claim. Check repository owner/name, branch, pull-request context, or environment subject format. |
| `MalformedPolicyDocument` while creating/updating the role | Required shared-provider identity-provider claim is not evaluated | Add the required `token.actions.githubusercontent.com:sub` condition, or the supported `job_workflow_ref` condition, with a suitably restrictive value. |
| `Could not assume role with OIDC` / no OIDC token | The job lacks `id-token: write`, or the credentials action is not running in the job that has that permission | Add `id-token: write` to that job or workflow and check the action step. |
| Audience mismatch | IAM provider audience and action request audience differ | Set the IAM provider client ID/audience and the credentials action's `audience` (if customized) consistently; the standard AWS audience is `sts.amazonaws.com`. |
| Role ARN error | Wrong account ID, role name, or ARN | Copy the role ARN from IAM and update `role-to-assume`. |
| `AccessDenied` for an ECR operation | Role was assumed, but its permissions policy lacks an action or resource scope | Identify the denied API action in the job output / CloudTrail and add only the required permission, scoped to the target repository where supported. |
| ECR authorization token denied | Missing `ecr:GetAuthorizationToken` or incorrect permissions policy | Add the required token action; this action generally requires `\"Resource\": \"*\"`. Keep repository actions scoped. |
| AWS operation uses the wrong Region | Workflow Region differs from the target resource Region | Set `aws-region` to the Region containing the resource. |
| First push run fails | AWS role, policy, ARN, or GitHub workflow permissions are not yet configured | Complete Phase 3, then rerun the workflow. |

## Checklist

| # | Task | Done? |
|:- | :-- | :-- |
| 1 | `git init` and initial commit | [ ] |
| 2 | Replace placeholder AWS role ARN in `ci-secure.yml` | [ ] |
| 3 | Pin all actions to verified full commit SHAs | [ ] |
| 4 | Create empty GitHub repository | [ ] |
| 5 | Add remote and push `main` | [ ] |
| 6 | Confirm or create IAM OIDC provider `token.actions.githubusercontent.com` with audience `sts.amazonaws.com` | [ ] |
| 7 | Create the ECR repository `secure-cicd` in the target AWS Region | [ ] |
| 8 | Create a least-privilege IAM permissions policy for the actual workflow operations | [ ] |
| 9 | Create `github-actions-role` with a repository- and branch-scoped trust policy | [ ] |
| 10 | Verify `id-token: write` on the AWS-authenticating job; set the correct role ARN and AWS Region in the workflow | [ ] |
| 11 | Enable applicable GitHub secret scanning and push protection | [ ] |
| 12 | Add `GITLEAKS_LICENSE_KEY` only if required | [ ] |
| 13 | Run the pipeline and verify OIDC role assumption | [ ] |
| 14 | Verify AWS access is limited to the intended resources | [ ] |
| 15 | Test pull-request workflows and confirm they do not receive unintended AWS access | [ ] |

## Official documentation

The AWS and GitHub references below are the authoritative sources for the AWS OIDC configuration described in this guide:

- [AWS: Identity-provider controls for shared OIDC providers](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_oidc_secure-by-default.html)
- [AWS: Create an OpenID Connect identity provider in IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_create_oidc.html)
- [AWS: Create a role for OIDC federation](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp_oidc.html)
- [AWS: IAM and AWS STS condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html)
- [AWS: IAM Access Analyzer policy checks](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-reference-policy-checks.html)
- [GitHub: Configuring OpenID Connect in Amazon Web Services](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)
- [AWS: OIDC provider thumbprint guidance](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_create_oidc_verify-thumbprint.html)

---

**Scope note:** This update revises the deployment instructions based on current official AWS and GitHub documentation and on inspection of the repository's actual workflow files (`.github/workflows/ci-secure.yml`, `.github/workflows/sbom.yml`, `.github/workflows/dependency-review.yml`). The exact least-privilege AWS permissions must still be derived from the real commands and resources used by `.github/workflows/ci-secure.yml` — if you add an ECR push step or other AWS service calls, extend `.github/security/ecr-push-policy.json` accordingly and validate it with IAM policy validation / IAM Access Analyzer before attaching it to the role.
