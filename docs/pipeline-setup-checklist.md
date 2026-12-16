# Pipeline Setup — Missing Items & Pre-Flight Checklist

This document investigates everything that is missing or still needs configuration before the `secure-cicd` pipeline can run successfully end-to-end.

## 1. Current State Summary

| Item | Status | Location |
|------|--------|----------|
| All action references use valid full commit SHAs | Done | `.github/workflows/*.yml` |
| Egress allowlists include GitHub release CDN hosts | Done | `.github/workflows/*.yml` |
| dependency-review `fail-on-severity` uses lowercase enum | Done | `.github/workflows/dependency-review.yml` |
| ECR permissions policy JSON (account ID filled) | Done | `.github/security/ecr-push-policy.json` |
| IAM trust policy JSON (org + account ID filled) | Done | `.github/security/ecr-push-trust-policy.json` |
| `role-to-assume` in ci-secure.yml (account ID filled) | Done | `.github/workflows/ci-secure.yml` line 140 |
| AWS resources created in your AWS account | **MISSING** | Must create via Console/CLI |
| GitHub repository security features | **MISSING** | Must enable in GitHub repo settings |

## 2. What Still Needs to Be Done (in order)

### Step A — Create AWS Infrastructure (must be done before first pipeline run)

The workflow references AWS resources that do not exist yet. You must create them in your AWS account (`674070576535`), region `us-east-1`.

#### A1. Create the ECR repository

The IAM permissions policy references `arn:aws:ecr:us-east-1:674070576535:repository/secure-cicd`. This repository must exist before the pipeline can push or pull images.

**Console:**
1. Sign in to the [AWS Management Console](https://console.aws.amazon.com/).
2. Open **Amazon ECR → Repositories → Create repository**.
3. **Visibility:** Private
4. **Repository name:** `secure-cicd`
5. **Tag mutability:** Mutable
6. **Scan on push:** Enable
7. **Encryption:** Default encryption (AES-256)
8. Choose **Create repository**.
9. Copy the **Repository ARN** — it must match `arn:aws:ecr:us-east-1:674070576535:repository/secure-cicd`.

**CLI:**
```bash
aws ecr create-repository \
  --repository-name secure-cicd \
  --region us-east-1 \
  --image-scanning-configuration scanOnPush=true \
  --image-tag-mutability MUTABLE
```

> **Do not** add `ecr:CreateRepository` to the CI role's permissions policy. The role should push to/pull from an existing repository only.

#### A2. Create the OIDC identity provider (one-time per AWS account)

1. Open **IAM → Identity providers**.
2. Look for `https://token.actions.githubusercontent.com`.
3. If it does not exist, choose **Add provider**:
   - **Provider type:** OpenID Connect
   - **Provider URL:** `https://token.actions.githubusercontent.com`
   - **Audience:** `sts.amazonaws.com`
   - Choose **Add provider**.

#### A3. Create the IAM permissions policy

1. Open **IAM → Policies → Create policy**.
2. Choose the **JSON** tab.
3. Paste the contents of `.github/security/ecr-push-policy.json` (already has your account ID `674070576535` and region `us-east-1`).
4. Choose **Next**.
5. **Name:** `github-actions-ecr-push`
6. **Description:** `Least-privilege ECR push/pull policy for secure-cicd GitHub Actions OIDC role`
7. Choose **Create policy**.

**CLI:**
```bash
aws iam create-policy \
  --policy-name github-actions-ecr-push \
  --policy-document file://.github/security/ecr-push-policy.json \
  --description "Least-privilege ECR push/pull policy for secure-cicd GitHub Actions OIDC role"
```

#### A4. Create the IAM role with trust policy

1. Open **IAM → Roles → Create role**.
2. **Trusted entity type:** Web identity
3. **Identity provider:** `token.actions.githubusercontent.com`
4. **Audience:** `sts.amazonaws.com`
5. Choose **Next**.
6. **Add permissions:** Attach `github-actions-ecr-push`.
7. **Role name:** `github-actions-role`
8. Choose **Create role**.
9. Open the role → **Trust relationships** → **Edit trust policy**.
10. Paste the contents of `.github/security/ecr-push-trust-policy.json` (already has `ShijoeBytesBric/secure-cicd` and account `674070576535`).
11. Choose **Save changes**.

**CLI:**
```bash
aws iam create-role \
  --role-name github-actions-role \
  --assume-role-policy-document file://.github/security/ecr-push-trust-policy.json \
  --description "GitHub Actions OIDC role for secure-cicd CI/CD pipeline"

aws iam attach-role-policy \
  --role-name github-actions-role \
  --policy-arn arn:aws:iam::674070576535:policy/github-actions-ecr-push
```

#### A5. Record the role ARN

1. Open **IAM → Roles → `github-actions-role`**.
2. Copy the **ARN** — it will look like `arn:aws:iam::674070576535:role/github-actions-role`.

---

### Step B — Update ci-secure.yml with the real role ARN

The workflow already has `arn:aws:iam::674070576535:role/github-actions-role` on line 140, which matches your account ID. However, there is a **misleading comment** on line 144 that says "replace with your real AWS account ID" even though the value is already set.

**Fix:** Remove or update the misleading comment on line 144 of `.github/workflows/ci-secure.yml`.

**Before:**
```yaml
          allowed-account-ids: 674070576535  # replace with your real AWS account ID
```

**After:**
```yaml
          allowed-account-ids: 674070576535
```

Also, `aws-region` on line 141 is `us-east-1` — confirm this matches the region where you created the ECR repository.

---

### Step C — Configure GitHub repository settings

1. Open your repository on GitHub: `https://github.com/ShijoeBytesBric/secure-cicd`
2. Go to **Settings → Security → Code security and analysis**.
3. **Enable secret scanning** (if available for your plan).
4. **Enable push protection** (if available for your plan).
5. Do **not** add `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` as repository secrets — this project uses OIDC instead.

---

### Step D — Optional: GITLEAKS_LICENSE_KEY

The `secret-scan` job references `${{ secrets.GITLEAKS_LICENSE_KEY }}` on line 44 of `ci-secure.yml`.

- This is **optional**. Gitleaks works with free rules without a license key.
- Only add `GITLEAKS_LICENSE_KEY` as a repository secret if you have a paid Gitleaks license and want pro rules.
- If you don't add it, the free rules in `.gitleakes.toml` will still run.

---

## 3. Pre-Flight Checklist

| # | Task | Status |
|---|------|--------|
| 1 | ECR repository `secure-cicd` created in AWS account `674070576535`, region `us-east-1` | [ ] |
| 2 | OIDC identity provider `token.actions.githubusercontent.com` created in IAM | [ ] |
| 3 | IAM policy `github-actions-ecr-push` created from `ecr-push-policy.json` | [ ] |
| 4 | IAM role `github-actions-role` created with trust policy from `ecr-push-trust-policy.json` | [ ] |
| 5 | Policy `github-actions-ecr-push` attached to role `github-actions-role` | [ ] |
| 6 | Role ARN matches `role-to-assume` in `ci-secure.yml` | [ ] |
| 7 | Misleading comment removed from ci-secure.yml line 144 | [ ] |
| 8 | GitHub secret scanning enabled | [ ] |
| 9 | GitHub push protection enabled (if available) | [ ] |
| 10 | No static AWS keys stored in GitHub Secrets | [ ] |
| 11 | `GITLEAKS_LICENSE_KEY` added only if you have a pro license | [ ] |

---

## 4. What Is NOT Missing

These items are already configured correctly in the repository:

- **GitHub Actions OIDC permission:** `id-token: write` is set on the `build` job (line 129 of ci-secure.yml).
- **Egress allowlists:** All three workflow files include `releases.githubusercontent.com`, `github-cloud.s3.amazonaws.com`, and `objects-production.global.ssl.fastly.net` so gitleaks and other actions can download binaries.
- **Action pinning:** All `uses:` references use verified full commit SHAs (no tags).
- **Trust policy scope:** Restricted to `repo:ShijoeBytesBric/secure-cicd:ref:refs/heads/main` using `StringEquals`.
- **Permissions policy scope:** Limited to ECR push/pull on one repository ARN; `ecr:GetAuthorizationToken` correctly uses `Resource: *`.

---

## 5. First Pipeline Run

After completing Steps A–C above:

1. Push a change to `main`:
   ```bash
   git add .
   git commit -m "chore: verify secure CI pipeline"
   git push origin main
   ```
2. Open the **Actions** tab in GitHub.
3. Watch the `secret-scan`, `dependency-scan`, `sast`, and `build` jobs.
4. The `build` job's `Configure AWS credentials via OIDC` step should successfully assume `github-actions-role`.

If a job fails, open the failed step, inspect the error, and consult the Troubleshooting table in `docs/deployment.md`.
