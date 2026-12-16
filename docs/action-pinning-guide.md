# GitHub Actions Pinning & Initialization Guide

This document explains how to resolve GitHub Actions to full commit SHAs, why tag references are unsafe for production, and the correct order to initialize a new repository before the first commit to `main`.

## 1. The problem with tag references

GitHub Actions supports two reference types in `uses:`:

| Reference type | Example | Mutable? | Production safe? |
|----------------|---------|----------|------------------|
| Release tag | `actions/checkout@v4` | Yes — a tag can be retagged to a different commit | No |
| Release tag with version | `actions/checkout@v4.1.1` | Yes — the tag can move | No |
| Full commit SHA | `actions/checkout@a81bbbf8653893c4e67da619e5022459e6491b68` | No — a commit SHA is immutable | Yes |

A release tag like `v4.1.1` is a pointer that the action maintainer can move to a different commit at any time. If a maintainer's account is compromised, or they intentionally retag, your pipeline could execute attacker-controlled code with your job's full permissions (including OIDC AWS credentials and `GITHUB_TOKEN`). A full commit SHA is cryptographically immutable — it can never change.

## 2. What `a81bbbf8653893c4e67da619e5022459e6491b68` means

In your workflow:

```yaml
uses: actions/checkout@a81bbbf8653893c4e67da619e5022459e6491b68 # v4.1.1
```

- `actions/checkout` — the action repository (owner/repo)
- `a81bbbf8653893c4e67da619e5022459e6491b68` — the full 40-character commit SHA
- `# v4.1.1` — a human-readable comment so you know which release this SHA corresponds to

This SHA is already a full commit pin for `actions/checkout` v4.1.1. If you created a new repository and copied this workflow, the SHA is still valid — it does not depend on your repository. It points to a commit in the `actions/checkout` repository, not yours.

## 3. Actions in your workflow that still need full SHA resolution

As of the current `.github/workflows/ci-secure.yml`, these actions use release tags and should be resolved before production:

| Line | Action | Current reference | Status |
|------|--------|-------------------|--------|
| 24 | `step-security/harden-runner` | `@1.2.3` | Needs full SHA |
| 38 | `gitleaks/gitleaks-action` | `@v2.0.0` | Needs full SHA |
| 44 | `trufflesecurity/trufflehog` | `@3.5.0` | Needs full SHA |
| 72 | `aquasecurity/trivy-action` | `@v0.36.0` | Needs full SHA |
| 83 | `github/codeql-action/upload-sarif` | `@v3` | Needs full SHA |
| 105 | `github/codeql-action/init` | `@v3` | Needs full SHA |
| 110 | `github/codeql-action/autobuild` | `@v3` | Needs full SHA |
| 113 | `github/codeql-action/analyze` | `@v3` | Needs full SHA |
| 132 | `aws-actions/configure-aws-credentials` | `@v6.3.3` | Needs full SHA |
| 145 | `aquasecurity/trivy-action` | `@v0.36.0` | Needs full SHA |
| 152 | `aquasecurity/trivy-action` | `@v0.36.0` | Needs full SHA |
| 159 | `actions/upload-artifact` | `@v4` | Needs full SHA |

`actions/checkout` is already pinned to a full SHA at lines 33, 69, 102, 129.

## 4. How to resolve an action to its full commit SHA

### Method A: GitHub API (recommended)

```bash
# Replace OWNER/REPO and TAG with the action's details
curl -s "https://api.github.com/repos/OWNER/REPO/git/ref/tags/TAG" \
  | jq -r '.object.sha'
```

Example for `actions/checkout` v4.1.1:

```bash
curl -s "https://api.github.com/repos/actions/checkout/git/ref/tags/v4.1.1" \
  | jq -r '.object.sha'
# Output: a81bbbf8653893c4e67da619e5022459e6491b68
```

If `jq` is not installed, use Python:

```bash
curl -s "https://api.github.com/repos/actions/checkout/git/ref/tags/v4.1.1" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['object']['sha'])"
```

### Method B: GitHub CLI (`gh`)

```bash
gh api repos/OWNER/REPO/git/ref/tags/TAG --jq '.object.sha'
```

Example:

```bash
gh api repos/actions/checkout/git/ref/tags/v4.1.1 --jq '.object.sha'
```

### Method C: GitHub web UI

1. Go to `https://github.com/OWNER/REPO`
2. Click the **Tags** dropdown (or **Releases** on the right sidebar)
3. Open the tag you want (e.g. `v4.1.1`)
4. The commit SHA is shown on the tag page — copy the full 40-character SHA

## 5. Initialize before committing to `main` (correct order)

Do not push to `main` until these prerequisites are in place. Otherwise the first pipeline run will fail on AWS authentication or ECR access.

### Phase A — Local repository setup (before any `git push`)

```bash
# 1. From your project directory
cd /home/shijoe/Projects/secure-cicd

# 2. Initialize git if not already done
git init
git branch -M main

# 3. Review and edit .github/workflows/ci-secure.yml
#    - Replace tag references with full commit SHAs (see Section 6)
#    - Replace YOUR_ACCOUNT_ID in role-to-assume with your real AWS account ID
#    - Confirm aws-region matches your ECR region

# 4. Review .github/security/ecr-push-policy.json
#    - Replace 123456789012 with your real AWS account ID
#    - Replace us-east-1 with your ECR region if different
#    - Replace secure-cicd with your exact ECR repository name

# 5. Review .github/security/ecr-push-trust-policy.json
#    - Replace 123456789012 with your real AWS account ID
#    - Replace YOUR-ORG with your GitHub organization or username

# 6. Stage and commit locally (do NOT push yet)
git add .
git commit -m "Initial commit: secure-cicd reference pipeline"
```

### Phase B — AWS infrastructure (before pushing to GitHub)

Complete these in AWS Console or CLI before your first `git push origin main`:

| Step | Action | Where |
|------|--------|-------|
| 1 | Create OIDC identity provider `https://token.actions.githubusercontent.com` with audience `sts.amazonaws.com` | IAM → Identity providers |
| 2 | Create ECR repository `secure-cicd` (Private, scan on push) | Amazon ECR → Repositories |
| 3 | Create IAM permissions policy `github-actions-ecr-push` from `.github/security/ecr-push-policy.json` | IAM → Policies |
| 4 | Create IAM role `github-actions-role` with trust policy from `.github/security/ecr-push-trust-policy.json` | IAM → Roles |
| 5 | Attach `github-actions-ecr-push` to `github-actions-role` | IAM → Roles → `github-actions-role` → Permissions |
| 6. Copy role ARN (`arn:aws:iam::ACCOUNT:role/github-actions-role`) | IAM → Roles → `github-actions-role` |

### Phase C — Connect GitHub and push

```bash
# 1. Create an empty repository on GitHub (do NOT initialize with README)
# 2. Add remote
git remote add origin https://github.com/YOUR-USERNAME/secure-cicd.git

# 3. Push main
git push -u origin main

# 4. Update role-to-assume in ci-secure.yml with the real role ARN
# 5. Commit and push the workflow update
git add .github/workflows/ci-secure.yml
git commit -m "fix: configure AWS OIDC role ARN"
git push origin main
```

## 6. How to update the workflow file with resolved SHAs

### Example: resolving `step-security/harden-runner@1.2.3`

```bash
# Resolve the SHA
SHA=$(curl -s "https://api.github.com/repos/step-security/harden-runner/git/ref/tags/1.2.3" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['object']['sha'])")
echo "$SHA"
```

Then edit `.github/workflows/ci-secure.yml`:

```yaml
# Before:
uses: step-security/harden-runner@1.2.3  # resolve to full commit SHA before prod

# After (replace with the actual SHA returned above):
uses: step-security/harden-runner@a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0  # v1.2.3
```

Repeat for every tag reference listed in Section 3.

### Bulk resolution script

Save this as `scripts/resolve-action-shas.py` and run it to generate a mapping:

```python
#!/usr/bin/env python3
import json
import subprocess
import sys

actions = [
    "step-security/harden-runner@1.2.3",
    "gitleaks/gitleaks-action@v2.0.0",
    "trufflesecurity/trufflehog@3.5.0",
    "aquasecurity/trivy-action@v0.36.0",
    "github/codeql-action/upload-sarif@v3",
    "github/codeql-action/init@v3",
    "github/codeql-action/autobuild@v3",
    "github/codeql-action/analyze@v3",
    "aws-actions/configure-aws-credentials@v6.3.3",
    "actions/upload-artifact@v4",
]

for ref in actions:
    owner_repo, tag = ref.split("@")
    try:
        result = subprocess.run(
            ["curl", "-s", f"https://api.github.com/repos/{owner_repo}/git/ref/tags/{tag}"],
            capture_output=True, text=True, check=True
        )
        data = json.loads(result.stdout)
        sha = data["object"]["sha"]
        print(f"{ref}  @{sha}  # {tag}")
    except Exception as e:
        print(f"# ERROR resolving {ref}: {e}", file=sys.stderr)
```

## 7. Verification checklist before first push

- [ ] All `uses:` references in `.github/workflows/ci-secure.yml` use full 40-character SHAs (no tags like `@v4`, `@latest`, `@main`)
- [ ] Each SHA has a comment with the corresponding release version (e.g. `# v4.1.1`)
- [ ] `role-to-assume` contains your real role ARN, not `123456789012`
- [ ] `aws-region` matches your ECR repository region
- [ ] `allowed-account-ids` contains your real AWS account ID
- [ ] ECR repository `secure-cicd` exists in the target region
- [ ] OIDC provider `token.actions.githubusercontent.com` exists in IAM
- [ ] IAM role `github-actions-role` exists with trust policy scoped to your repo/branch
- [ ] IAM permissions policy `github-actions-ecr-push` is attached to the role
- [ ] No `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` in GitHub Secrets or workflow files

## 8. Common mistakes

| Mistake | Why it fails | Fix |
|---------|-------------|-----|
| Using `@v4` instead of full SHA | Tag can be retagged; supply chain risk | Resolve to full SHA via GitHub API |
| Pushing to `main` before creating IAM role | First pipeline run fails on `AssumeRoleWithWebIdentity` | Complete Phase B before Phase C |
| Using `123456789012` as account ID | Invalid ARN; role assumption fails | Replace with your real 12-digit AWS account ID |
| `sub` trust policy uses `*` wildcard | AWS rejects with `MalformedPolicyDocument` | Use exact `repo:OWNER/REPO:ref:refs/heads/main` |
| Committing static AWS keys | Long-lived credentials leak | Use OIDC only; never store keys in GitHub Secrets |

## 9. Updating a pinned SHA later

When you want to update an action to a newer release:

1. Resolve the new release tag to a full SHA (Section 4).
2. Edit `.github/workflows/ci-secure.yml` — replace the old SHA and update the version comment.
3. Commit and push.
4. The next pipeline run uses the new immutable SHA.

Never edit a SHA in place to point to a different commit without verifying the release — that defeats the immutability guarantee.
