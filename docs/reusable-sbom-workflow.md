# Reusable source SBOM workflow

The framework generates a CycloneDX source inventory through
`.github/workflows/reusable-sbom.yml`. Consumers can select the file or
directory to inventory and configure the artifact name and retention period.
The workflow does not publish releases or request cloud credentials.

## Consumer example

```yaml
name: Source SBOM

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  sbom:
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-sbom.yml@<PINNED_REF>
    with:
      scan-path: .
      artifact-name: source-sbom
      retention-days: 90
    permissions:
      contents: read
```

Replace `<PINNED_REF>` with a reviewed release tag or immutable commit SHA.
Do not use a floating branch for production consumers.

## Inputs

| Input | Default | Purpose |
|---|---|---|
| `scan-path` | `.` | File or directory in the caller's checkout to inventory. |
| `artifact-name` | `sbom-source` | Name of the uploaded CycloneDX artifact. |
| `retention-days` | `90` | Artifact retention, from 1 to 90 days. |
| `trivy-version` | `v0.77.0` | Trivy version used by the pinned Trivy action. |

The workflow fails if the scan path does not exist, the artifact name is
invalid, retention is outside 1–90 days, or the Trivy version is empty.

## Release attachment

A caller can download the artifact in a separate release-only job and attach
it to a GitHub release. Keep `contents: write` on that job only:

```yaml
jobs:
  source-sbom:
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-sbom.yml@<PINNED_REF>
    with:
      scan-path: .
      artifact-name: sbom-source
    permissions:
      contents: read

  attach-release-sbom:
    needs: [source-sbom]
    if: github.event_name == 'release'
    runs-on: ubuntu-latest
    permissions:
      contents: write
    steps:
      - uses: actions/download-artifact@<PINNED_SHA>
        with:
          name: sbom-source
          path: .
      - uses: softprops/action-gh-release@<PINNED_SHA>
        with:
          files: sbom-source.cyclonedx.json
```

The caller must include a `release: types: [published]` trigger for this
job to run. The called workflow cannot elevate permissions beyond those
granted by the caller.

## Security boundaries and limitations

- The workflow only reads the caller repository and uploads an artifact.
- It does not request `id-token: write`, AWS credentials, or release write
  permissions.
- The release attachment is a distinct caller job and should be guarded by
  the release event with `contents: write` scoped to that job.
- Trivy filesystem SBOM generation inventories components it can detect; it
  is not a vulnerability scan or proof that dependencies are safe.
- Runner egress hardening currently runs in audit mode, not enforcement mode.
- The source SBOM describes the selected source tree; it is distinct from
  the container image SBOM produced by the reusable container workflow.
