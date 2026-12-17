# Deployment Guide — secure-cicd

This guide describes how to configure the repository's current GitHub Actions pipeline and AWS OIDC publishing path. Commands are examples; replace repository, account, Region, and resource values for your environment.

> **Current pipeline behavior:** Pull requests targeting `main` run security checks and build/scan the image, but do not receive AWS credentials. A push to `main` runs the same checks and, after they pass, a separate publisher job assumes the AWS role through OIDC and pushes the already-scanned image to ECR.

## Prerequisites

- Git and Docker with BuildKit support.
- Python 3.11 and [uv](https://docs.astral.sh/uv/) for local Python development.
- A GitHub repository with Actions enabled.
- An AWS account with permission to configure IAM OIDC, IAM roles/policies, and Amazon ECR.
- An ECR repository in the same Region configured in `.github/workflows/ci-secure.yml`.

## 1. Prepare and validate the repository

Clone your repository and install the Python dependencies from the committed lockfile:

```bash
git clone https://github.com/YOUR-OWNER/secure-cicd.git
cd secure-cicd

cd app/python
uv sync --locked
uv run python src/app.py
```

The Python project declares dependencies in `app/python/pyproject.toml`; `app/python/uv.lock` records the resolved versions. When changing dependencies, use `uv add` or `uv remove`, regenerate the lockfile with `uv lock`, review the diff, and commit both files. CI and Docker use `uv sync --locked` so they fail if the lockfile is stale.

Build and run the image from the repository root:

```bash
docker build -f app/Dockerfile -t secure-cicd:local .
docker run --rm -p 5000:5000 secure-cicd:local
```

Verify `http://localhost:5000/health`. The container runs as a non-root user. The Dockerfile currently uses the floating `python:3.11-slim` tag and upgrades OS packages during the build; pin a digest and define a controlled patching strategy for reproducible production builds.

## 2. Understand the AWS OIDC components

GitHub Actions requests an OIDC identity token and AWS STS exchanges it for temporary role credentials. Do not create or store long-lived `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` credentials for this pipeline.

| Component | Purpose |
|---|---|
| IAM OIDC identity provider | Establishes trust in tokens issued by `https://token.actions.githubusercontent.com` |
| IAM role trust policy | Restricts which GitHub repository/ref and audience may assume the role |
| IAM permissions policy | Limits what the assumed role can do, here ECR push operations on one repository |
| Workflow job permission | `id-token: write` allows the publisher job to request the OIDC token; it does not itself grant AWS permissions |

The build-and-scan job has only repository read permission and does not assume the AWS role. The separate `publish` job has `id-token: write`, runs only for a push to `main`, verifies the image artifact ID, then authenticates to ECR and pushes it.

## 3. Configure the AWS OIDC provider

In the AWS console:

1. Open **IAM → Identity providers**.
2. Check whether `https://token.actions.githubusercontent.com` already exists.
3. If it does not exist, choose **Add provider**.
4. Select **OpenID Connect**.
5. Set the provider URL to `https://token.actions.githubusercontent.com`.
6. Set the audience to `sts.amazonaws.com` and add the provider.

The provider is created once per AWS account and can be reused by multiple roles. Follow current AWS guidance if the console requests additional certificate/thumbprint configuration; do not copy an unrelated thumbprint.

## 4. Create or verify the ECR repository

The publisher workflow reads `AWS_ACCOUNT_ID`, `AWS_REGION`, `AWS_ROLE_ARN`, and `ECR_REPOSITORY` from GitHub repository Actions secrets. Configure all four under **Settings → Secrets and variables → Actions → Repository secrets**. The sample commands below use `secure-cicd` and `us-east-1`; replace them with your own repository and Region when adapting the example.

Create the private ECR repository separately from the CI role:

```bash
aws ecr create-repository \
  --repository-name secure-cicd \
  --region us-east-1 \
  --image-scanning-configuration scanOnPush=true
```

If it already exists, do not create it again. Confirm the account, Region, and repository name match the workflow and IAM policy.

## 5. Configure the IAM role

The repository contains example policy documents:

- `.github/security/ecr-push-trust-policy.json` — who may assume the role.
- `.github/security/ecr-push-policy.json` — ECR permissions granted to the role.

Review both files before applying them. Replace the `<AWS_ACCOUNT_ID>`, `<AWS_REGION>`, and `<ECR_REPOSITORY>` placeholders with your AWS values, and replace the GitHub owner/repository subject if adapting the project. Keep the trust policy restricted to the exact repository and `main` branch; avoid wildcard subjects.

The permissions policy should allow `ecr:GetAuthorizationToken` on `*` because that registry-level action does not support repository-level resource scoping. Scope image upload operations to the target repository ARN. Do not attach broad managed policies simply for convenience.

Create or update the IAM role `github-actions-role` with the trust policy and attach the reviewed ECR permissions policy. The role ARN must match the `role-to-assume` value in the publisher job in `.github/workflows/ci-secure.yml`.

## 6. Configure the workflow for your environment

Review the `publish` job in `.github/workflows/ci-secure.yml` and verify:

- `role-to-assume` is the intended IAM role ARN.
- `aws-region` matches the ECR repository Region.
- `allowed-account-ids` matches the AWS account.
- `REPOSITORY` matches the ECR repository name.
- The harden-runner endpoint list reflects required endpoints for the job.

The workflow reads its account, Region, role ARN, and ECR repository from the four repository secrets listed above. Do not add static AWS access keys as GitHub secrets; OIDC supplies temporary credentials.

## 7. Verify the end-to-end workflow

1. Open a pull request targeting `main`. Confirm secret scanning, dependency scanning, CodeQL, container build, Trivy image scan, and image SBOM generation run. Confirm there is no ECR publishing job for the pull request.
2. After review and merge, inspect the push workflow run on `main`.
3. Confirm the build-and-scan job passed before the publisher starts.
4. Confirm the publisher loads the artifact and verifies its image ID matches the build output.
5. Confirm OIDC role assumption and ECR login succeed.
6. In ECR, verify the image exists with the source commit SHA tag and record its digest.

A successful CI run is not a substitute for deployment-side signature/provenance verification. This repository currently does not sign the image or configure a production deployment.

## 8. Repository-level security settings

Configure these separately in GitHub; workflow YAML cannot enable them:

- Replace the `@security-team` placeholder in `.github/CODEOWNERS`.
- Protect `main` with a ruleset or branch protection policy; require reviews and the relevant status checks.
- Enable secret scanning and push protection where available.
- Review Actions permissions and third-party action pins regularly.

## 9. Known limitations

- Runner hardening is configured in audit mode and does not block outbound network traffic.
- The image is scanned and handed off with an image-ID comparison, but is not cryptographically signed.
- There is no deployment-side provenance or signature verification.
- The Docker base image is not digest-pinned.
- Python dependencies are locked with uv; the Node.js sample still needs a committed lockfile and meaningful automated tests.
- No license file is currently present.

See [Architecture and Control Boundaries](architecture.md) and [Implementation Status](../PLAN.md) for the control inventory and remaining work.
