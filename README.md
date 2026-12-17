# Secure CI/CD Reference Project

A reference repository for building a security-focused GitHub Actions pipeline around a small Python and Node.js sample application.

The project demonstrates secret detection, dependency vulnerability scanning, package policy checks, CodeQL analysis, SBOM generation, short-lived AWS authentication through GitHub OIDC, and publishing a scanned container image to Amazon ECR.

> **Scope:** This is a learning and adaptation reference, not a drop-in production platform. Review the configuration, replace repository-specific values, enable repository protections, and validate the pipeline in your own environment before relying on it.

## What the pipeline does

| Stage | Control | What it provides |
|---|---|---|
| Pull request checks | Gitleaks and TruffleHog | Detects likely secrets in repository content and history |
| Dependency checks | Trivy, Dependency Review, package policy script | Finds known vulnerabilities and checks declared Python packages against repository policy |
| Python dependency management | uv with `pyproject.toml` and committed `uv.lock` | Reproducible, lockfile-enforced Python dependency installation in CI and Docker builds |
| Static analysis | CodeQL | Analyzes the JavaScript and Python sample code |
| Container build | Docker BuildKit | Builds the Python sample image after security jobs pass |
| Image checks | Trivy | Fails on configured HIGH or CRITICAL vulnerabilities and generates an image SBOM |
| Artifact handoff | GitHub Actions artifact | Transfers the exact scanned image to a separate publishing job; the publisher verifies its image ID after loading |
| Artifact publishing | Amazon ECR | A separate job obtains AWS credentials through OIDC and publishes the scanned image from pushes to `main`, tagged with the source commit SHA |
| Source inventory | Trivy | Generates a CycloneDX source SBOM, retained as a workflow artifact and attached to published releases |

The build-and-scan job does not receive AWS OIDC permission. Only the ECR publishing job has `id-token: write` and assumes the AWS role. Pull requests build and scan but cannot publish. Runner hardening currently runs in **audit mode**: it observes network activity but does not block outbound connections.

The image-ID check protects the artifact handoff against accidental or unexpected image substitution. It is not a cryptographic signature or an independent provenance verification.

## Repository layout

```text
.github/
  CODEOWNERS
  dependabot.yml
  security/
    policy.yaml
    ecr-push-policy.json
    ecr-push-trust-policy.json
  workflows/
    ci-secure.yml
    dependency-review.yml
    sbom.yml
.gitleaks.toml
.dockerignore
app/
  node/
  python/
    .python-version
    pyproject.toml
    uv.lock
  Dockerfile
docs/
  architecture.md
  deployment.md
  pipeline-setup-checklist.md
  remediation-guide.md
  troubleshooting-workflow-failures.md
scripts/
  check_approved_packages.py
PLAN.md
README.md
```

## Run the sample applications locally

### Python

Requires Python 3.11 and [uv](https://docs.astral.sh/uv/). Dependencies are declared in `app/python/pyproject.toml`; exact resolved versions are recorded in `app/python/uv.lock`.

```bash
cd app/python
uv sync --locked
uv run python src/app.py
```

Add or remove dependencies with `uv add <package>` and `uv remove <package>`. After changing dependency declarations, run `uv lock`, review the lockfile diff, and commit both `pyproject.toml` and `uv.lock`. CI and Docker use `uv sync --locked`, which fails rather than silently changing an out-of-date lockfile.

The health endpoint is available at `http://localhost:5000/health`.

### Node.js

Requires a supported Node.js LTS release.

```bash
cd app/node
npm install
npm start
```

The health endpoint is available at `http://localhost:3000/health`. The Node.js sample does not currently have a committed dependency lockfile or meaningful automated service tests; treat this as a remaining reproducibility and test-coverage gap.

These are demonstration applications. The Python app uses Flask's development server; use a production WSGI server and an application-specific deployment configuration before deploying it.

## Build and run the container locally

From the repository root:

```bash
docker build -f app/Dockerfile -t secure-cicd:local .
docker run --rm -p 5000:5000 secure-cicd:local
```

Then request `http://localhost:5000/health`.

The Dockerfile uses `python:3.11-slim`, installs the locked runtime dependencies with uv, applies OS package updates, and runs as a non-root user. It uses a floating base-image tag rather than a digest; pin the base image by digest and define a controlled patching process for reproducible production builds.

## GitHub Actions and AWS setup

The workflows run for pull requests targeting `main` and pushes to `main`. The ECR publishing job runs only on a push to `main), after the security checks and image scan pass.

To configure the AWS publishing path:

1. Create a private ECR repository named `secure-cicd` in the configured AWS Region, or update the workflow and IAM policy for your repository name.
2. Configure the GitHub Actions OIDC identity provider in AWS with provider URL `https://token.actions.githubusercontent.com` and audience `sts.amazonaws.com`.
3. Create an IAM role whose trust policy restricts the subject to this repository's `main` branch.
4. Attach a least-privilege permissions policy scoped to the target ECR repository. The registry authorization action `ecr:GetAuthorizationToken` requires `Resource: "*"`; repository operations should be scoped to the repository ARN.
5. Set the role ARN, AWS Region, and ECR repository name in `.github/workflows/ci-secure.yml` for your environment.
6. Push to `main) and verify the commit-SHA image tag and digest in ECR.

This repository currently contains example account-specific AWS values. Replace them when adapting the project. AWS credentials are obtained through OIDC; do not add long-lived AWS access keys to GitHub secrets. The pipeline uses the automatically provided `GITHUB_TOKEN`; a GitHub App is not required.

## Repository settings and remaining hardening

Workflow YAML cannot enable all repository-level protections. Before treating this as a production control set:

- Enable secret scanning and push protection if available for the repository.
- Replace the `@security-team` placeholder in `.github/CODEOWNERS` with real maintainers.
- Protect `main` with a ruleset or branch protection rule. Require relevant CI checks and reviews, and prevent force pushes and deletion.
- Review GitHub Actions permissions and third-party action updates.
- Decide whether runner egress should be enforced. The current `harden-runner` configuration is audit-only, not an egress firewall.
- Add meaningful tests for both sample applications and a Node.js lockfile.
- Pin the Docker base image by digest and define an OS patching strategy.
- Add image signing and deployment-side provenance/signature verification if required by the deployment threat model.
- Document any scanner exception with an owner, justification, and expiry.

## Documentation

- [Architecture and control boundaries](docs/architecture.md)
- [Deployment guide, including AWS OIDC and ECR](docs/deployment.md)
- [Pipeline setup checklist](docs/pipeline-setup-checklist.md)
- [Troubleshooting workflow failures](docs/troubleshooting-workflow-failures.md)
- [Finding remediation guide](docs/remediation-guide.md)
- [Implementation status and known gaps](PLAN.md)

## License

No license file is currently present. Add a license before redistributing or adopting this repository as an open-source project.
