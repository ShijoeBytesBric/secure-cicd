# Reusable workflows

Call these from a consumer repository with \`jobs.<job_id>.uses\`. Replace \`<PINNED_SHA>\` with a reviewed 40-character commit SHA from this repository. Use the same revision for \`framework-ref\` in the security workflow. Do not use a floating branch for production consumers.

## 1. Source security

File: \`.github/workflows/reusable-security.yml\`

Runs Gitleaks (full Git history), TruffleHog (verified secrets), the shared package-policy checker and tests, optional Python lock validation, Trivy filesystem scanning, and CodeQL.

Example:

\`\`\`yaml
name: Security
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  security:
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-security.yml@<PINNED_SHA>
    with:
      framework-ref: <PINNED_SHA>
      policy-file: .github/security/policy.yaml
      node-package: services/web/package.json
      python-project: services/api/pyproject.toml
      codeql-languages: javascript,python
      validate-python-lock: false
    permissions:
      contents: read
      security-events: write
    secrets:
      GITLEAKS_LICENSE_KEY: \${{ secrets.GITLEAKS_LICENSE_KEY }}
\`\`\`

| Input | Default | Meaning |
|---|---|---|
| \`framework-ref\` | \`main\` | Revision for shared checker/tests; pin externally |
| \`policy-file\` | \`.github/security/policy.yaml\` | Consumer policy YAML |
| \`node-package\` | \`app/node/package.json\` | Node manifest; empty skips Node |
| \`python-project\` | \`app/python/pyproject.toml\` | Python project; empty skips Python |
| \`codeql-languages\` | \`javascript,python\` | CodeQL languages |
| \`validate-python-lock\` | \`false\` | Run \`uv sync --locked\` |
| \`python-working-directory\` | \`app/python\` | Directory for uv validation |

At least one of \`node-package\` or \`python-project\` must be set. The policy schema follows \`.github/security/policy.yaml\`, with \`approved_packages.node\`, \`approved_packages.python\`, and \`blocked_packages\`. The optional Gitleaks license secret is only used by the secret scan. This workflow does not request AWS credentials or \`id-token: write\`.

## 2. Container build and scan

File: \`.github/workflows/reusable-container.yml\`

Builds one image, scans it with Trivy, generates a CycloneDX image SBOM, and exports the exact scanned image as an artifact.

\`\`\`yaml
jobs:
  container:
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-container.yml@<PINNED_SHA>
    with:
      dockerfile: services/api/Dockerfile
      context: .
      image-name: example-api
      image-tag: \${{ github.sha }}
      severity: CRITICAL,HIGH
    permissions:
      contents: read
\`\`\`

| Input | Default | Meaning |
|---|---|---|
| \`dockerfile\` | \`Dockerfile\` | Dockerfile path |
| \`context\` | \`.\` | Docker build context |
| \`image-name\` | Required | Lowercase local image name |
| \`image-tag\` | Required | Image tag; prefer source commit SHA |
| \`severity\` | \`CRITICAL,HIGH\` | Trivy severities that fail the scan |
| \`artifact-name\` | \`scanned-image\` | Exported image artifact |
| \`sbom-artifact-name\` | \`sbom-image\` | Image SBOM artifact |
| \`artifact-retention-days\` | \`1\` | Image artifact retention (1–90 days) |
| \`sbom-retention-days\` | \`90\` | SBOM retention (1–90 days) |

Outputs: \`image_id\`, \`image_ref\`, and \`artifact_name\`. A downstream publisher must download the artifact and compare the loaded image ID with \`image_id\`. Do not rebuild the image before publishing. The ID comparison is not a cryptographic signature or provenance statement.

## 3. Source SBOM

File: \`.github/workflows/reusable-sbom.yml\`

\`\`\`yaml
jobs:
  source-sbom:
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-sbom.yml@<PINNED_SHA>
    with:
      scan-path: .
      artifact-name: source-sbom
      retention-days: 90
    permissions:
      contents: read
\`\`\`

| Input | Default | Meaning |
|---|---|---|
| \`scan-path\` | \`.\` | File or directory to inventory |
| \`artifact-name\` | \`sbom-source\` | Uploaded CycloneDX artifact |
| \`retention-days\` | \`90\` | Retention (1–90 days) |
| \`trivy-version\` | \`v0.77.0\` | Trivy version |

The artifact contains \`sbom-source.cyclonedx.json\`. This workflow only generates and uploads the source inventory. To attach it to a release, use a separate caller job guarded by the release event and grant \`contents: write\` only to that job.

## 4. Amazon ECR publisher (optional)

File: \`.github/workflows/reusable-publish-ecr.yml\`

Call only after security and container jobs pass, and only from a trusted branch or protected environment:

\`\`\`yaml
jobs:
  publish:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: [container]
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-publish-ecr.yml@<PINNED_SHA>
    with:
      image-id: \${{ needs.container.outputs.image_id }}
      image-ref: \${{ needs.container.outputs.image_ref }}
      image-artifact: \${{ needs.container.outputs.artifact_name }}
      image-tag: \${{ github.sha }}
    secrets:
      AWS_ACCOUNT_ID: \${{ secrets.AWS_ACCOUNT_ID }}
      AWS_REGION: \${{ secrets.AWS_REGION }}
      AWS_ROLE_ARN: \${{ secrets.AWS_ROLE_ARN }}
      ECR_REPOSITORY: \${{ secrets.ECR_REPOSITORY }}
    permissions:
      contents: read
      id-token: write
\`\`\`

Required inputs: \`image-id\`, \`image-ref\`, \`image-artifact\`, and \`image-tag\`.

| Secret | Meaning |
|---|---|
| \`AWS_ACCOUNT_ID\` | Expected 12-digit AWS account |
| \`AWS_REGION\` | Region containing ECR |
| \`AWS_ROLE_ARN\` | IAM role assumed through GitHub OIDC |
| \`ECR_REPOSITORY\` | Destination ECR repository |

The publisher downloads and loads the artifact, verifies its image ID, assumes the AWS role through OIDC, and pushes the same image. It does not rebuild and does not accept static AWS access keys. Keep AWS secrets out of security, container, and SBOM jobs.

## Consumer requirements

- Copy a fixture from \`examples/\` or adapt the examples above.
- Add a policy file matching the framework schema when using package-policy checks.
- Set caller permissions explicitly. The called workflow cannot elevate permissions beyond those granted by the caller.
- Grant \`security-events: write\` where SARIF/CodeQL results are uploaded.
- For a private framework repository, configure GitHub Actions access so consumer repositories can call the workflows and check out the framework source.
- Validate from an independent consumer repository before relying on the framework.
- Restrict the consumer's AWS trust policy to its exact repository and trusted ref/environment.

## Security boundaries

Security, container, and source SBOM workflows do not request AWS credentials. Only the isolated publisher requests \`id-token: write\`. The image artifact handoff checks identity consistency, not signing or provenance. Runner egress hardening is in audit mode and does not enforce network restrictions.
