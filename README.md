# Secure CI/CD Pipeline

A hands-on reference implementation of a security-focused CI/CD pipeline built with **GitHub Actions, Docker, Trivy, CodeQL, uv, and Amazon ECR**.

The repository contains small Python and Node.js services so the pipeline can demonstrate how application code moves through security checks, containerization, image scanning, software inventory generation, and controlled publication to a private container registry.

[![Secure CI Pipeline](https://github.com/ShijoeBytesBric/secure-cicd/actions/workflows/ci-secure.yml/badge.svg?branch=main)](https://github.com/ShijoeBytesBric/secure-cicd/actions/workflows/ci-secure.yml)
[![SBOM Workflow](https://github.com/ShijoeBytesBric/secure-cicd/actions/workflows/sbom.yml/badge.svg?branch=main)](https://github.com/ShijoeBytesBric/secure-cicd/actions/workflows/sbom.yml)

---

## Reusable framework adoption

This repository also provides four reusable GitHub Actions workflows for source security, container build/scan, source SBOM generation, and optional AWS ECR publication.

Start with the [end-to-end consumer adoption guide](docs/consumer-adoption-guide.md), then choose a [Python, Node.js, or container-only fixture](examples/README.md). The fixtures must be copied into separate consumer repositories for portability testing. Use immutable commit-SHA references until independent-consumer acceptance is complete and a stable release is published.

- [Reusable workflow architecture and migration plan](docs/reusable-workflow-migration.md)
- [Reusable security workflow](docs/reusable-security-workflow.md)
- [Reusable container workflow](docs/reusable-container-workflow.md)
- [Reusable source SBOM workflow](docs/reusable-sbom-workflow.md)
- [Reusable ECR publisher](docs/reusable-ecr-publisher.md)
- [Versioning and release policy](docs/versioning-and-releases.md)

---

## At a glance

| Area | Implementation |
|---|---|
| CI orchestration | GitHub Actions |
| Secret detection | Gitleaks and TruffleHog |
| Dependency and filesystem scanning | Trivy and GitHub Dependency Review |
| Static application security testing | CodeQL for Python and JavaScript |
| Dependency management | uv with a committed Python lockfile |
| Container build | Docker BuildKit |
| Container vulnerability scanning | Trivy |
| Software inventory | CycloneDX SBOMs for source and container image |
| Cloud authentication | GitHub Actions OIDC with AWS IAM |
| Container registry | Amazon Elastic Container Registry (ECR) |

## Pipeline design

The pipeline separates **validation and image creation** from **cloud publication**. Pull requests targeting `main` run the checks and build/scan the container, but do not receive AWS credentials. A push to `main` can publish the image only after the build-and-scan job succeeds.

```mermaid
flowchart TD
    A[Code change] --> B[GitHub Actions]
    B --> C[Secret scanning<br/>Gitleaks + TruffleHog]
    B --> D[Dependency checks<br/>Trivy + Dependency Review + package policy]
    B --> E[Static analysis<br/>CodeQL]
    C --> F[Build container]
    D --> F
    E --> F
    F --> G[Trivy image scan]
    G --> H[Generate image SBOM]
    G --> I[Export scanned image]
    I --> J{Push to main?}
    J -->|No: pull request| K[Validation complete]
    J -->|Yes| L[Separate publisher job]
    L --> M[Verify image ID]
    M --> N[Assume AWS role through OIDC]
    N --> O[Push commit-tagged image to ECR]
```

### What happens at each stage

1. **Inspect source changes.** Gitleaks scans repository history and TruffleHog checks for verified secrets.
2. **Check dependencies.** Trivy scans the repository filesystem; Dependency Review evaluates dependency changes; a small policy script checks declared packages against the repository allowlist.
3. **Analyze application code.** CodeQL analyzes the Python and JavaScript code.
4. **Build only after checks pass.** Docker builds the Python service image using the committed uv lockfile.
5. **Scan the built image.** Trivy blocks configured HIGH and CRITICAL findings and generates a CycloneDX image SBOM.
6. **Separate build from publishing.** The build job exports the scanned image as a short-lived workflow artifact. The publisher loads it and compares its image ID with the ID emitted by the build job.
7. **Publish with short-lived AWS credentials.** The separate reusable ECR publisher downloads and verifies the scanned image artifact, requests `id-token: write` only for its publishing job, assumes the configured IAM role through GitHub OIDC, and pushes the image to ECR using the source commit SHA as its tag.
8. **Generate source inventory separately.** The SBOM workflow calls the reusable source-SBOM workflow on pushes, weekly schedules, and published releases. On releases, a separate job attaches the generated artifact with `contents: write` permission.

The image-ID comparison checks that the artifact loaded by the publisher matches the image produced by the build job. It is not a cryptographic signature or independent provenance verification.

## Security controls and boundaries

| Control | What it does | Current boundary |
|---|---|---|
| Gitleaks + TruffleHog | Detects likely exposed credentials | No scanner can guarantee detection of every secret |
| Trivy filesystem scan | Checks repository dependencies, secrets, and licenses | Depends on supported manifests and vulnerability data |
| Dependency Review | Evaluates dependency changes | Configured to fail on HIGH severity runtime changes |
| Package policy check | Compares declared Python and Node.js packages with `.github/security/policy.yaml` | A repository allowlist, not a complete policy engine |
| CodeQL | Performs static analysis on Python and JavaScript | Coverage depends on language and query support |
| Trivy image scan | Scans the built container for HIGH and CRITICAL vulnerabilities | A point-in-time scan; it does not prove an image is safe |
| CycloneDX SBOM | Records components detected in source and image | Source and image SBOMs describe different inventories |
| GitHub OIDC | Exchanges a GitHub identity token for temporary AWS credentials in the reusable ECR publisher | AWS trust and permissions policies must be narrowly scoped |
| Image artifact handoff | Compares the loaded image ID with the build output | Not a signature, attestation, or deployment verification |

### Important configuration notes

- Runner network hardening currently runs in **audit mode**. It observes outbound connections; it does not enforce an egress allowlist.
- The image is scanned before publication, but image signing and deployment-side signature/provenance verification are not configured.
- The Dockerfile uses the floating `python:3.11-slim` tag rather than a digest.
- GitHub repository protections, secret scanning, and push protection must be configured in repository settings; workflow YAML alone does not enable them.
- The Node.js sample does not yet have a committed dependency lockfile or meaningful automated service tests.
- The repository does not currently include a license.

## Repository structure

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
    reusable-security.yml
    reusable-container.yml
    reusable-sbom.yml
    reusable-publish-ecr.yml
    dependency-review.yml
    sbom.yml
app/
  node/                 # Node.js sample service
  python/               # Python sample service and uv lockfile
  Dockerfile             # Container build definition
examples/
  python-consumer/       # Copyable Python consumer fixture
  node-consumer/         # Copyable Node.js consumer fixture
  container-consumer/    # Copyable container-only fixture
docs/
  architecture.md
  consumer-adoption-guide.md
  deployment.md
  pipeline-setup-checklist.md
  remediation-guide.md
  troubleshooting-workflow-failures.md
scripts/
  check_approved_packages.py
PLAN.md
README.md
```

## Run the applications locally

### Python service

Requires Python 3.11 and [uv](https://docs.astral.sh/uv/).

```bash
cd app/python
uv sync --locked
uv run python src/app.py
```

Health endpoint: [http://localhost:5000/health](http://localhost:5000/health)

Python dependencies are declared in `app/python/pyproject.toml` and resolved versions are recorded in `app/python/uv.lock`. Use `uv add` or `uv remove` to change dependencies, then run `uv lock` and commit both files. CI and Docker use `uv sync --locked`, which fails if the lockfile is out of date.

### Node.js service

Requires a supported Node.js LTS release.

```bash
cd app/node
npm install
npm start
```

Health endpoint: [http://localhost:3000/health](http://localhost:3000/health)

The Node.js sample currently uses package version ranges without a committed lockfile. Its present test script is a placeholder, not a substantive automated test suite.

## Build and run the container

Run these commands from the repository root:

```bash
docker build -f app/Dockerfile -t secure-cicd:local .
docker run --rm -p 5000:5000 secure-cicd:local
```

Then check [http://localhost:5000/health](http://localhost:5000/health).

The image uses a slim Python base, installs locked runtime dependencies, applies OS package updates, and runs the service as a non-root user. BuildKit caching is used for dependency installation.

## Amazon ECR publishing

The workflow is configured with an example private ECR target in `us-east-1`. The AWS account, role, region, and repository values in the workflow and IAM policies are environment-specific; review them before adapting this configuration.

At a high level, the AWS side requires:

- An IAM OIDC identity provider for `https://token.actions.githubusercontent.com` with audience `sts.amazonaws.com`.
- An IAM role trust policy restricted to this repository and the intended branch.
- A least-privilege permissions policy for pushing to the target ECR repository.
- A private ECR repository matching the workflow configuration.

The publisher uses temporary credentials from OIDC. Do not add long-lived AWS access keys to GitHub secrets.

After a successful push to `main`, the image is tagged with the full source commit SHA. The image digest can be checked in the ECR console or with the AWS CLI:

```bash
aws ecr describe-images \
  --repository-name secure-cicd \
  --region us-east-1 \
  --query 'imageDetails[*].[imageTags,imageDigest,imagePushedAt]' \
  --output table
```

### Pipeline execution

The following captures show a successful run of the workflow and the resulting image in the private ECR repository.

**GitHub Actions — security checks and image publication**

The run completed with all six displayed checks successful, including the container build and scan, dependency scanning, source SBOM generation, CodeQL, secret scanning, and the separate ECR publishing job.

![GitHub Actions run showing six successful pipeline checks](docs/images/github-actions-pipeline.webp)

**Amazon ECR — repository images**

The repository view shows the published commit-SHA image tag, image entries, creation time, and stored image size.

![Amazon ECR secure-cicd repository image list](docs/images/ecr-repository.webp)

**Amazon ECR — published image details**

The image details view records the pushed image's tag, digest, repository, timestamp, and size. The AWS registry account identifier has been redacted from this screenshot.

![Amazon ECR image details with registry account identifier redacted](docs/images/ecr-image-details.png)

> **Scanning distinction:** The ECR details page displays `Scan not found`. This is the status of ECR-native scanning in the captured console view; it does not indicate a failed GitHub Actions scan. The pipeline performs its own Trivy image scan before the publisher job pushes the image to ECR. These are separate scanning mechanisms, and this screenshot is not evidence that ECR-native scanning completed.

## Documentation

- [Architecture and control boundaries](docs/architecture.md)
- [Deployment guide: GitHub OIDC and Amazon ECR](docs/deployment.md)
- [Pipeline setup checklist](docs/pipeline-setup-checklist.md)
- [Troubleshooting workflow failures](docs/troubleshooting-workflow-failures.md)
- [Remediation guide](docs/remediation-guide.md)
- [Implementation status and known gaps](PLAN.md)
- [Reusable workflow architecture and migration plan](docs/reusable-workflow-migration.md)
- [End-to-end consumer adoption guide](docs/consumer-adoption-guide.md)
- [Reusable security workflow: inputs and consumer setup](docs/reusable-security-workflow.md)
- [Reusable container workflow: inputs and image handoff](docs/reusable-container-workflow.md)
- [Reusable source SBOM workflow: inputs and release attachment](docs/reusable-sbom-workflow.md)
- [Reusable Amazon ECR publisher: OIDC, inputs, and permissions](docs/reusable-ecr-publisher.md)
- [Consumer examples: Python, Node.js, and container-only](examples/README.md)
- [Reusable workflow versioning and release policy](docs/versioning-and-releases.md)

---

**Project scope:** This is a reference implementation for learning, testing, and adapting security controls in a CI/CD workflow. Review the configuration and close the documented gaps before using it as a production delivery platform.
