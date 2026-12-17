# Secure CI/CD

A reusable security-focused CI/CD framework built with GitHub Actions, Docker, Trivy, CodeQL, and optional Amazon ECR publishing.

Four reusable workflows are provided:
- **Security:** secret scanning, dependency and package-policy checks, filesystem scanning, and CodeQL.
- **Container:** build, vulnerability scan, image SBOM, and export of the exact scanned image.
- **Source SBOM:** generate and upload a CycloneDX source inventory.
- **ECR publisher:** verify the exported image ID and publish it using GitHub OIDC.

[![Secure CI Pipeline](https://github.com/ShijoeBytesBric/secure-cicd/actions/workflows/ci-secure.yml/badge.svg?branch=main)](https://github.com/ShijoeBytesBric/secure-cicd/actions/workflows/ci-secure.yml)
[![SBOM Workflow](https://github.com/ShijoeBytesBric/secure-cicd/actions/workflows/sbom.yml/badge.svg?branch=main)](https://github.com/ShijoeBytesBric/secure-cicd/actions/workflows/sbom.yml)

## Pipeline

\`\`\`mermaid
flowchart TD
  A[Push or pull request] --> B[Reusable security checks]
  B --> C[Build and scan container]
  C --> D[Export scanned image and image SBOM]
  D --> E{Push to main?}
  E -->|No| F[Validation complete]
  E -->|Yes| G[Isolated ECR publisher]
  G --> H[Verify image ID]
  H --> I[AWS OIDC authentication]
  I --> J[Push image to ECR]
\`\`\`

Pull requests run security checks and container scanning without AWS credentials. Only a trusted push to \`main\`, after the container workflow succeeds, can invoke the separate publisher. The publisher does not rebuild the image.

## Use the reusable workflows

Start with [consumer examples](examples/README.md), then read the [reusable workflow guide](docs/reusable-workflows.md) for inputs, outputs, permissions, secrets, and consumer setup.

Pin external workflow calls to a reviewed immutable commit SHA. Do not use \`main\` as the production reference. Independent consumer-repository validation is required before publishing a stable major release.

## Run locally

**Python** (Python 3.11 and [uv](https://docs.astral.sh/uv/)):

\`\`\`bash
cd app/python
uv sync --locked
uv run python src/app.py
\`\`\`

Health endpoint: http://localhost:5000/health

**Node.js** (supported Node.js LTS):

\`\`\`bash
cd app/node
npm install
npm start
\`\`\`

Health endpoint: http://localhost:3000/health

**Container**, from the repository root:

\`\`\`bash
docker build -f app/Dockerfile -t secure-cicd:local .
docker run --rm -p 5000:5000 secure-cicd:local
\`\`\`

## Security boundaries

- Third-party Actions are pinned to full commit SHAs.
- Pull-request jobs do not receive AWS publishing credentials.
- The publisher uses short-lived AWS credentials through GitHub OIDC; static AWS access keys are not required.
- The publisher verifies that the downloaded image ID matches the image produced by the scan workflow.
- Trivy gates configured HIGH and CRITICAL findings.

The image-ID comparison is an identity consistency check, not a signature or provenance verification. Runner network hardening is in audit mode, not enforcement mode. The Docker base image is not digest-pinned. The Node.js sample does not yet include a committed lockfile or meaningful automated service tests. See [implementation status](PLAN.md).

## Repository layout

\`\`\`text
.github/workflows/   Caller and reusable GitHub Actions workflows
.github/security/    Package policy and AWS IAM policy examples
app/python/          Python sample and uv lockfile
app/node/            Node.js sample
examples/            Python, Node.js, and container consumer fixtures
docs/                Reusable workflow and AWS deployment guides
scripts/             Shared package-policy checker
tests/               Package-policy checker tests
\`\`\`

## Deploy to Amazon ECR

AWS OIDC and ECR are optional. Follow the [deployment guide](docs/deployment.md) for the identity provider, narrowly scoped IAM role, repository secrets, and ECR configuration.

## Documentation

- [Reusable workflows and consumer setup](docs/reusable-workflows.md)
- [AWS OIDC and ECR deployment](docs/deployment.md)
- [Operations and troubleshooting](docs/operations.md)
- [Implementation status and known limitations](PLAN.md)
- [Consumer examples](examples/README.md)

## Project scope

This is a reference implementation and reusable workflow framework, not a complete production deployment platform. Review the documented limitations and validate the workflows in an independent consumer repository before production adoption.
