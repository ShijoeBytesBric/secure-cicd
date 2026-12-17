# Consumer Adoption Guide

This guide takes an application repository from an empty GitHub repository to
using the reusable security, container, and SBOM workflows. It is intended to
be followed in a separate consumer repository, not inside
`ShijoeBytesBric/secure-cicd`.

## 1. Choose a consumer fixture

Start with one of the minimal fixtures:

- [Python consumer](../examples/python-consumer/)
- [Node.js consumer](../examples/node-consumer/)
- [Container-only consumer](../examples/container-consumer/)

Create a separate test repository and copy the selected fixture's contents to
the root of that repository. Preserve its directory structure, including
`.github/workflows/`. Do not copy multiple fixtures into the same repository
for the initial test.

The fixtures are starting points. Replace their sample application and paths
with the consumer's real files only after the unmodified fixture passes.

## 2. Pin the framework revision

Use the full 40-character commit SHA recorded in
[the examples guide](../examples/README.md), or another reviewed commit SHA
after checking its changes. Use the same revision in both places:

- The `uses:` suffix for each reusable workflow.
- The `framework-ref` input to `reusable-security.yml`.

Do not use `@main`, a branch name, or an unreviewed pull-request ref in a
production consumer. A stable release tag is not available until the
independent-consumer acceptance tests are complete and the first release is
published.

## 3. Enable repository features

In the consumer repository:

1. Enable GitHub Actions.
2. Ensure GitHub Code Security / code-scanning upload is available for the
   repository and its plan.
3. Review the repository's Actions permissions and allow the required
   reusable workflow to run.
4. Add a policy file at the path configured by the example workflow.
5. Add the runtime manifest, lockfile, Dockerfile, and application files
   expected by that example.

The security workflow requires `contents: read` and
`security-events: write`. Do not grant `id-token: write` to the security,
container, or source-SBOM jobs.

## 4. Run without cloud publishing first

Push the copied fixture to its `main` branch or open a pull request targeting
`main`. Review the complete run, not just the overall green status:

- Secret scanning completed.
- Dependency/filesystem and package-policy checks completed for the selected
  manifests.
- CodeQL completed for the selected language(s).
- Container build and Trivy image scan completed.
- Source and image SBOM artifacts were uploaded.
- The exported scanned-image artifact and image ID output were produced.

Download and inspect the SBOM artifacts. Confirm that the paths and language
settings match the consumer repository. A successful run of one fixture does
not validate the other fixtures.

## 5. Add AWS ECR publishing only when needed

Do not configure publishing until the security and container jobs pass without
AWS access. For ECR:

1. Create or select a dedicated ECR repository.
2. Configure the AWS IAM OIDC provider for
   `https://token.actions.githubusercontent.com` with audience
   `sts.amazonaws.com`.
3. Create a role whose trust policy is scoped to the exact consumer repository
   and trusted branch or protected GitHub environment.
4. Restrict the role's permissions to the required ECR operations on that
   repository.
5. Add `AWS_ACCOUNT_ID`, `AWS_REGION`, `AWS_ROLE_ARN`, and
   `ECR_REPOSITORY` as consumer repository or environment secrets.
6. Call `reusable-publish-ecr.yml` only from the trusted publication path,
   after the container job, and grant `id-token: write` only to that publisher
   job.

Never expose the AWS secrets to pull-request validation. Do not add static AWS
access keys. Test the OIDC/ECR path in a non-production repository and account
before adopting it for production.

The publisher verifies that the downloaded artifact loads to the image ID
produced by the container workflow. This is an identity consistency check,
not a cryptographic signature or deployment-side provenance verification.

## 6. Troubleshoot common failures

| Symptom | First checks |
|---|---|
| Reusable workflow not found | Check repository visibility/access, exact workflow path, and pinned commit SHA. |
| Package-policy checker cannot find a manifest | Check the caller-relative manifest path and pass an empty string for an unused runtime. |
| Python lock validation fails | Run `uv sync --locked` from the configured Python working directory and commit the updated `uv.lock`. |
| CodeQL or SARIF upload fails | Check selected language identifiers, repository Code Security availability, and `security-events: write`. |
| Docker build fails | Check the Dockerfile path, build context, and any files referenced by `COPY`. |
| Image artifact or ID verification fails | Ensure the publisher depends on the matching container job and uses its image ID, image reference, and artifact-name outputs. |
| AWS role assumption fails | Check the OIDC provider audience, exact `sub` trust condition, branch/environment, role ARN, and caller `id-token: write`. |
| ECR push is denied | Check the role's ECR permissions, account, region, repository name, and repository policy. |

See the workflow-specific guides for complete inputs, outputs, and permission
contracts:
[security](reusable-security-workflow.md),
[container](reusable-container-workflow.md),
[source SBOM](reusable-sbom-workflow.md), and
[ECR publisher](reusable-ecr-publisher.md).

## 7. Record the portability acceptance result

Before declaring the framework release-ready, run each fixture from its own
separate GitHub repository and record:

- Consumer repository URL and fixture type.
- Framework commit SHA used by all workflow references.
- Workflow run URL and final conclusion.
- Jobs that ran and artifacts produced.
- Any consumer-specific overrides required.
- For ECR, the test account/repository context (never record credentials).

All three non-publishing examples must pass independently. If validating ECR,
also record a successful trusted-branch OIDC publication test. Do not use an
untrusted pull request to test cloud publication.

A PR merge or a successful workflow run in the framework repository does not
satisfy this acceptance test. Until independent consumer evidence is recorded,
keep the first stable release blocked and continue using reviewed commit-SHA
pins.
