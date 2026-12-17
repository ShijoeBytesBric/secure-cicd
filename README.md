# Secure CI/CD Reference Project

A reference repository for building a security-focused GitHub Actions pipeline around a small Python and Node.js sample application.

The project demonstrates source and image scanning, secret detection, dependency policy checks, SAST, SBOM generation, short-lived AWS authentication through GitHub OIDC, and publishing a container image to Amazon ECR.

> **Scope:** This is a learning and adaptation reference, not a drop-in production platform. Review the configuration, replace repository-specific values, enable repository protections, and validate the pipeline in your own environment before relying on it.

## What the pipeline does

| Stage | Control | What it provides |
|---|---|---|
| Pull request checks | Gitleaks and TruffleHog | Detects likely secrets in the repository and its history |
| Dependency checks | Trivy, Dependency Review, package policy script | Finds known vulnerabilities and enforces the repository's package policy |
| Static analysis | CodeQL | Analyzes the JavaScript and Python sample code |
| Container build | Docker | Builds the Python sample image after the security jobs pass |
| Image checks | Trivy | Blocks images with configured HIGH or CRITICAL vulnerabilities and generates an image SBOM |
| Artifact handoff | GitHub Actions artifact | Transfers the exact scanned image to a separate publishing job and verifies its image ID after loading |
| Artifact publishing | Amazon ECR | A separate, trusted job obtains AWS credentials through OIDC and publishes the scanned image from pushes to `main`, tagged with the source commit SHA |
| Source inventory | Trivy | Generates a CycloneDX source SBOM, retained as a workflow artifact and attached to published releases |

The build-and-scan job has no AWS OIDC permission. Only the ECR publishing job receives `id-token: write` and assumes the AWS role. Pull requests build and scan but cannot publish. The runner hardening steps currently run in **audit mode**; they record network activity but do not block outbound connections.

## Repository layout

```text
.github/
  CODEOWNERS
  dependabot.yml
  security/policy.yaml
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
  remediation-guide.md
scripts/
  check_approved_packages.py
PLAN.md
README.md
```

## Run the sample applications locally

### Python

Requires Python 3.11 and [uv](https://docs.astral.sh/uv/). Dependencies are declared in `app/python/pyproject.toml` and resolved versions are recorded in `app/python/uv.lock`.

```bash
cd app/python
uv sync --locked
uv run python src/app.py
```

Add or remove dependencies with `uv add <package>` and `uv remove <package>`. After changing dependency declarations, run `uv lock` and commit the updated `uv.lock`.

The health endpoint is available at `http://localhost:5000/health`.

### Node.js

Requires a supported Node.js LTS release.

```bash
cd app/node
npm install
npm start
```

The health endpoint is available at `http://localhost:3000/health`.

These are demonstration applications. The Python app uses Flask's development server; use a production WSGI server and an application-specific deployment configuration before deploying it. The Dockerfile still uses the floating `python:3.11-slim` tag and upgrades OS packages during the build. For reproducible production builds, pin the base image by digest and define a controlled base-image and OS patching process.

## Run the container locally

From the repository root:

```bash
docker build -f app/Dockerfile -t secure-cicd:local .
docker run --rm -p 5000:5000 secure-cicd:local
```

Then request `http://localhost:5000/health`.

## GitHub and AWS setup

The workflows run automatically for pull requests targeting `main` and pushes to `main`. The ECR publishing job runs only for a push to `main`; pull requests build and scan but do not receive AWS credentials or publish an image.

To use the AWS publishing path:

1. Create an ECR repository named `secure-cicd` in the configured AWS region, or change the repository name in `.github/workflows/ci-secure.yml`.
2. Configure the GitHub Actions OIDC identity provider in AWS.
3. Create an IAM role with only the ECR permissions required to push to that repository.
4. Configure the role trust policy to accept the exact GitHub OIDC subject for this repository's `main` branch. Do not use a wildcard subject.
5. Update the role ARN, AWS region, and ECR repository name in `ci-secure.yml` for your environment.
6. Run a push to `main` and verify the image digest and tag in ECR.

The current workflow contains this repository's example role ARN and AWS region. Replace them when adapting the project. AWS credentials are obtained through OIDC; do not add long-lived AWS access keys to GitHub secrets.

The workflows use the automatically provided `GITHUB_TOKEN`. A GitHub App is not required for the current pipeline.

## Repository settings to configure

Workflow YAML cannot enable all repository-level protections. Before treating this as a production control set:

- Enable secret scanning and push protection if available for the repository.
- Add real maintainers to `.github/CODEOWNERS`; the example `@security-team` entry is a placeholder.
- Protect `main` with a ruleset or branch protection rule. Require the relevant CI checks, require review, and prevent force pushes and deletion.
- Review the permissions granted to GitHub Actions and third-party actions.
- Decide whether runner egress should be enforced. The current `harden-runner` configuration is audit-only and must not be described as an egress firewall.
- Do not add scanner suppressions until a finding is confirmed and the exception has a documented owner, justification, and expiry.

## Documentation

- [Architecture and control boundaries](docs/architecture.md)
- [Finding remediation guide](docs/remediation-guide.md)
- [Implementation status and known gaps](PLAN.md)

## License

No license file is currently present. Add a license before redistributing or adopting this repository as an open-source project.
