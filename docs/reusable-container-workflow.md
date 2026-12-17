# Reusable container build and scan workflow

The framework exposes container build, vulnerability scanning, CycloneDX image
SBOM generation, and exact-image artifact handoff through
`.github/workflows/reusable-container.yml`.

The workflow builds one local Docker image, scans that image, generates its
SBOM, and exports that same image as a workflow artifact. It also exposes the
Docker image ID and local image reference as outputs. A downstream publisher
should download the exported artifact and verify the loaded image ID before
pushing; it must not rebuild the image.

## Consumer example

```yaml
name: Container

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  container:
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-container.yml@<PINNED_REF>
    with:
      dockerfile: services/api/Dockerfile
      context: .
      image-name: example-api
      image-tag: ${{ github.sha }}
      severity: CRITICAL,HIGH
      artifact-name: scanned-image
      sbom-artifact-name: image-sbom
    permissions:
      contents: read
```

Replace `<PINNED_REF>` with a reviewed release tag or immutable commit SHA.
Do not use a floating branch for production consumers.

## Inputs

| Input | Default | Purpose |
|---|---|---|
| `dockerfile` | `Dockerfile` | Dockerfile path, relative to the caller's checkout. |
| `context` | `.` | Docker build context. |
| `image-name` | Required | Lowercase local image name. |
| `image-tag` | Required | Image tag; use the source commit SHA for immutable identification. |
| `severity` | `CRITICAL,HIGH` | Trivy severities that fail the scan. |
| `artifact-name` | `scanned-image` | Artifact containing the exported image tarball. |
| `sbom-artifact-name` | `sbom-image` | CycloneDX image SBOM artifact. |
| `artifact-retention-days` | `1` | Image artifact retention, 1–90 days. |
| `sbom-retention-days` | `90` | SBOM artifact retention, 1–90 days. |

The workflow validates the image name, tag, Dockerfile, build context,
severity list, and artifact retention inputs before building.

## Outputs

| Output | Meaning |
|---|---|
| `image_id` | Docker image ID of the image that passed the Trivy scan. |
| `image_ref` | Local image reference in `name:tag` form. |
| `artifact_name` | Name of the artifact containing the exact scanned image tarball. |

Example downstream handoff:

```yaml
  publish:
    needs: [container]
    steps:
      - uses: actions/download-artifact@<PINNED_SHA>
        with:
          name: ${{ needs.container.outputs.artifact_name }}
      - name: Load and verify image
        env:
          EXPECTED_IMAGE_ID: ${{ needs.container.outputs.image_id }}
          IMAGE_REF: ${{ needs.container.outputs.image_ref }}
        run: |
          docker load --input image.tar
          actual_image_id="$(docker image inspect "$IMAGE_REF" --format='{{.Id}}')"
          if [ "$actual_image_id" != "$EXPECTED_IMAGE_ID" ]; then
            echo "::error::Downloaded image does not match the scanned image."
            exit 1
          fi
```

The downstream job must be separately permissioned. In particular, do not
grant `id-token: write` to the build/scan workflow. Grant cloud identity
permissions only to the isolated publisher after the security and container
jobs have succeeded.

## Security boundaries and limitations

- The workflow does not publish images or request cloud credentials.
- The Trivy image scan fails on the configured severity levels and ignores
  unfixed vulnerabilities, matching the current repository pipeline.
- The CycloneDX SBOM describes the built image and is uploaded separately.
- The exported image artifact is retained for a short period by default.
- The image ID handoff is an identity consistency check, not a cryptographic
  signature, signed provenance statement, or deployment verification.
- Runner egress hardening currently runs in audit mode; it observes outbound
  connections but does not enforce the allowlist.
- Consumers must validate their Dockerfile and build context in their own
  repository before relying on this workflow.
