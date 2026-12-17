# Reusable Amazon ECR publisher workflow

The framework publishes a previously built and scanned Docker image through
`.github/workflows/reusable-publish-ecr.yml`. The publisher does not rebuild
the image. It downloads the image artifact produced by
`reusable-container.yml`, loads it, checks its Docker image ID against the
container workflow output, then authenticates to AWS using GitHub OIDC and
pushes the verified image to ECR.

## Consumer example

Call this workflow only from a trusted branch or protected environment after
the security and container jobs have succeeded:

```yaml
jobs:
  publish:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: [container]
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-publish-ecr.yml@<PINNED_REF>
    with:
      image-id: ${{ needs.container.outputs.image_id }}
      image-ref: ${{ needs.container.outputs.image_ref }}
      image-artifact: ${{ needs.container.outputs.artifact_name }}
      image-tag: ${{ github.sha }}
    secrets:
      AWS_ACCOUNT_ID: ${{ secrets.AWS_ACCOUNT_ID }}
      AWS_REGION: ${{ secrets.AWS_REGION }}
      AWS_ROLE_ARN: ${{ secrets.AWS_ROLE_ARN }}
      ECR_REPOSITORY: ${{ secrets.ECR_REPOSITORY }}
    permissions:
      contents: read
      id-token: write
```

Replace `<PINNED_REF>` with a reviewed release tag or immutable commit SHA.
Do not use a floating branch for production consumers. The `needs` dependency
must include the reusable container job (and, transitively, the security job).

## Inputs

| Input | Required | Purpose |
|---|---|---|
| `image-id` | Yes | Docker image ID output by the reusable container workflow. |
| `image-ref` | Yes | Local image reference output by the reusable container workflow. |
| `image-artifact` | Yes | Artifact name containing the exported `image.tar`. |
| `image-tag` | Yes | ECR tag; use the full source commit SHA. |

## Required secrets

| Secret | Purpose |
|---|---|
| `AWS_ACCOUNT_ID` | Expected 12-digit AWS account ID. |
| `AWS_REGION` | Region containing the ECR repository. |
| `AWS_ROLE_ARN` | IAM role assumed through GitHub OIDC. |
| `ECR_REPOSITORY` | Destination ECR repository name. |

Create these as repository or environment secrets in the consumer. They are
passed only to the reusable publisher; do not pass AWS secrets to source
security, container build, or SBOM jobs. These values identify the AWS target
and role; OIDC supplies temporary credentials rather than using long-lived
AWS access keys.

## Permissions and AWS configuration

- The caller publisher job must grant `contents: read` and `id-token: write`.
- The reusable workflow grants those permissions only to its single publishing
  job. The caller cannot be elevated beyond the permissions it grants.
- Configure an IAM OIDC provider for
  `https://token.actions.githubusercontent.com` with audience
  `sts.amazonaws.com`.
- Restrict the IAM role trust policy to the exact consumer repository and
  intended branch or protected GitHub environment.
- Restrict the IAM role permissions policy to the required ECR actions and
  target repository. Avoid broad account-wide ECR access.
- The workflow checks the configured account ID using the AWS credentials
  action's `allowed-account-ids` setting.

## Security boundaries and limitations

- The publisher validates its input formats and fails closed if the artifact
  is missing or the loaded image ID differs from the scanned image ID.
- The publisher consumes the exact image artifact; it does not rebuild.
- The image-ID comparison is an identity consistency check, not a cryptographic
  signature, signed provenance statement, or deployment verification.
- The workflow does not accept static AWS access keys.
- Runner egress hardening remains in audit mode and does not enforce network
  restrictions.
- Consumers must test their IAM trust policy and ECR permissions in a
  non-production repository/account before relying on the workflow.
