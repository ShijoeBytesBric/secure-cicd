# How GitHub Actions Connects to AWS (OIDC)

This document explains the full flow of how the `secure-cicd` GitHub repository authenticates to AWS without static access keys, how the pieces fit together, and the order in which they must be set up.

## 1. The Big Picture

GitHub Actions and AWS are two separate platforms. To let a GitHub Actions workflow call AWS APIs (for example, pushing a Docker image to Amazon ECR), the workflow needs temporary AWS credentials. This project uses **OpenID Connect (OIDC)** so that GitHub mints a short-lived token for each job run, and AWS exchanges that token for temporary credentials.

No `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` is ever stored in GitHub repository secrets.

```
┌─────────────────┐      OIDC token      ┌──────────────────┐
│   GitHub        │─────────────────────▶│   AWS STS        │
│   Actions       │  (signed JWT, ~1 hr) │  (assume role)   │
│   workflow job  │                      │                  │
└─────────────────┘                      └────────┬─────────┘
                                                 │
                                       temporary AWS credentials
                                                 │
                                                 ▼
                                      ┌─────────────────┐
                                      │  AWS IAM Role   │
                                      │  (trust policy  │
                                      │   + permissions)│
                                      └────────┬─────────┘
                                               │
                                               ▼
                                      ┌─────────────────┐
                                      │  Amazon ECR     │
                                      │  repository     │
                                      └─────────────────┘
```

## 2. The Components

| Component | Where it lives | What it does |
|-----------|---------------|--------------|
| **GitHub Actions workflow** | `.github/workflows/ci-secure.yml` | Runs the CI job. The `build` job requests an OIDC token and calls `aws-actions/configure-aws-credentials` to assume the AWS role. |
| **`id-token: write` permission** | Workflow/job `permissions` | Grants the job permission to request an OIDC token from GitHub. Without this, no token is minted and AWS authentication fails. |
| **`aws-actions/configure-aws-credentials`** | GitHub Action step | Requests the OIDC token from GitHub, sends it to AWS STS, and exports temporary AWS credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`) as environment variables for subsequent steps. |
| **OIDC identity provider** | AWS IAM | Tells AWS to trust tokens issued by `https://token.actions.githubusercontent.com`. Must exist once per AWS account. |
| **Trust policy** | IAM role (`github-actions-role`) | The gatekeeper. Determines *which* GitHub workflows can assume this role. Scoped by repository, branch, and audience using the `sub` and `aud` claims. |
| **Permissions policy** | IAM policy (`github-actions-ecr-push`) | Determines *what* the assumed role can do in AWS. Scoped to ECR push/pull on one repository. |
| **Amazon ECR repository** | AWS ECR | The container image registry. Must exist before the IAM policy is attached, because the policy references its ARN. |

## 3. The Authentication Flow (Step by Step)

Here is exactly what happens when the `build` job runs:

### Step A — GitHub mints an OIDC token
The `build` job has `id-token: write` in its `permissions`. When the `aws-actions/configure-aws-credentials` step runs, it asks GitHub for an OIDC token (a signed JWT). The token contains claims describing the run, including:

- `aud` — audience, always `sts.amazonaws.com` for AWS
- `sub` — subject, e.g. `repo:shijoe/secure-cicd:ref:refs/heads/main`
- `repository`, `repository_owner`, `ref`, `actor`, etc.

### Step B — The token is sent to AWS STS
The action sends the OIDC token to AWS Security Token Service (STS) via `AssumeRoleWithWebIdentity`, along with the role ARN to assume (`arn:aws:iam::ACCOUNT:role/github-actions-role`).

### Step C — AWS validates the trust policy
AWS looks at the role's trust policy and checks:

| Trust policy element | What AWS checks |
|----------------------|-----------------|
| `Principal.Federated` | Is the token issued by `arn:aws:iam::ACCOUNT:oidc-provider/token.actions.githubusercontent.com`? |
| `Action` | Is it `sts:AssumeRoleWithWebIdentity`? |
| `Condition.StringEquals.aud` | Is the token's audience `sts.amazonaws.com`? |
| `Condition.StringEquals.sub` | Does the token's subject exactly match `repo:ORG/secure-cicd:ref:refs/heads/main`? |

If any check fails, AWS returns `Not authorized to perform sts:AssumeRoleWithWebIdentity`. If the trust policy omits the `sub` condition entirely, AWS rejects role creation/update with `MalformedPolicyDocument` (identity-provider controls for shared OIDC providers).

### Step D — AWS issues temporary credentials
On success, STS returns temporary credentials valid for up to 1 hour (configured via `role-duration-seconds`, max bounded by the role's max session duration). The action exports them as environment variables.

### Step E — The workflow calls AWS
Subsequent steps (e.g. `aws ecr get-login-password`, `docker push`) use those temporary credentials to call ECR. AWS checks the role's **permissions policy** to verify the action and resource are allowed.

## 4. Setup Order (What Must Happen First)

The components have hard dependencies. Follow this order:

1. **Create the ECR repository** in AWS (Step 7 in `docs/deployment.md`). The repository must exist because the IAM policy references its ARN.
2. **Create the OIDC identity provider** in AWS IAM (Step 6). One-time setup per AWS account.
3. **Create the IAM permissions policy** (Step 8). Scoped to ECR actions on the repository ARN.
4. **Create the IAM role with a trust policy** (Step 9). Attach the permissions policy. The trust policy restricts assumption to your GitHub repo/branch.
5. **Record the role ARN and update `.github/workflows/ci-secure.yml`** (Step 10). Replace `role-to-assume` with the real ARN.
6. **Push to GitHub** and run the pipeline (Steps 14–17).

## 5. Key Files in This Repository

| File | Purpose |
|------|---------|
| `.github/workflows/ci-secure.yml` | CI pipeline. The `build` job requests OIDC token and assumes the AWS role. |
| `.github/security/ecr-push-policy.json` | IAM permissions policy. Grants ECR push/pull on one repository. |
| `.github/security/ecr-push-trust-policy.json` | IAM trust policy. Restricts role assumption to one GitHub repo/branch. |
| `docs/deployment.md` | End-to-end setup instructions (Phases 1–5). |

## 6. Why OIDC Instead of Static AWS Keys

| Static keys (`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`) | OIDC (this project) |
|------------------------------------------------------------|---------------------|
| Long-lived bearer credentials stored in GitHub Secrets | Short-lived tokens, ~1 hour, per job run |
| Must be rotated manually | Nothing to rotate; nothing static to steal |
| Leaks via logs, malicious Actions, or compromised maintainer accounts | Token is bound to the specific repo/branch/run; useless outside that context |
| Compromised key = full access until revoked | Compromised job = temporary access only to what the role allows |
| CloudTrail shows "an IAM user acted" — no run attribution | CloudTrail shows `AssumeRoleWithWebIdentity` attributable to a specific GitHub run ID via `role-session-name` |

## 7. Security Boundaries

The trust policy is the most important control. It answers: *who can assume this role?*

- **Repository scoped:** `sub = repo:YOUR-ORG/secure-cicd:ref:refs/heads/main` means only the `main` branch of this repository can assume the role. A different repository, or a feature branch, cannot.
- **Audience scoped:** `aud = sts.amazonaws.com` ensures the token was intended for AWS, not another service.
- **StringEquals, not StringLike:** Admits only the exact subject. Wildcards (`repo:YOUR-ORG/*`) trust a broader surface than necessary.
- **Immutable subject claims:** For repositories created after July 15, 2026 (or opted in), the `sub` claim includes numeric org/repo IDs (e.g. `repo:ORG@123/REPO@456:ref:refs/heads/main`). The trust policy must match the exact format your repository emits, or assumption fails.

The permissions policy answers: *what can the role do?* It is scoped to ECR actions on one repository ARN. It does not include `ecr:CreateRepository` — the repo is provisioned separately as infrastructure.

## 8. Quick Troubleshooting

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | Trust policy `sub` doesn't match the token's subject claim | Verify repo name, branch, and immutable ID format in `.github/security/ecr-push-trust-policy.json` |
| `MalformedPolicyDocument` creating/updating role | Missing `sub` or `job_workflow_ref` condition in trust policy | Add `token.actions.githubusercontent.com:sub` with a restrictive value |
| `Could not assume role with OIDC` | Job lacks `id-token: write` | Add `id-token: write` to the `build` job's `permissions` |
| `AccessDenied` for ECR operation | Permissions policy missing the action or resource scope | Add the denied action to `.github/security/ecr-push-policy.json`, scoped to the repo ARN |
| ECR authorization token denied | Missing `ecr:GetAuthorizationToken` or wrong resource | This action requires `Resource: "*"` — keep it separate from repo-scoped statements |
| `RepositoryNotFoundException` | ECR repository doesn't exist yet | Create the ECR repository first (Step 7), then attach the policy |

## 9. What Still Needs to Be Done (Placeholders)

Before this works in your account:

1. Replace `123456789012` with your real AWS account ID in both JSON files and in `ci-secure.yml`.
2. Replace `us-east-1` with your ECR region if different.
3. Replace `secure-cicd` with your exact ECR repository name.
4. Replace `YOUR-ORG` in the trust policy with your GitHub organization or username.
5. Confirm your repository's emitted `sub` claim format (name-only vs. immutable ID-based) and match the trust policy to it.

After those replacements, run Steps 7–10 in `docs/deployment.md`, then push to trigger the pipeline.
