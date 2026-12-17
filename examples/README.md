# Consumer examples

These directories are **copyable consumer-repository fixtures**, not workflows
that execute from this framework repository. GitHub only discovers workflow
files placed directly under the consumer repository's `.github/workflows/`
directory. Copy the contents of one example directory to the root of a
separate test repository before running it.

All reusable workflow calls are pinned to the immutable framework commit
`2c21e03cce2c6fe533abc54872b6e061280fa604` (the current reviewed main revision). The Python example also passes the
same SHA as `framework-ref`, so its package-policy checker and tests come
from the same reviewed revision.

## Examples

| Example | Demonstrates | Cloud credentials |
|---|---|---|
| [Python API](python-consumer/) | Python-only policy validation, CodeQL, container build/scan, source SBOM | None |
| [Node.js service](node-consumer/) | Node-only policy validation, JavaScript CodeQL, container build/scan, source SBOM | None |
| [Container-only app](container-consumer/) | Configurable Dockerfile/context, image scan and source SBOM without language policy or AWS | None |

## Try an example

1. Create a new, empty GitHub repository for the example.
2. Copy the files from one example directory into that repository's root,
   preserving the paths (especially `.github/workflows/ci.yml`).
3. Push to the repository's `main` branch or open a pull request targeting it.
4. Review the Actions jobs and the uploaded SBOM/image artifacts.
5. Confirm the repository has Actions enabled and that CodeQL/SARIF upload is
   permitted by its repository settings.

These examples intentionally do not call the ECR publisher and do not contain
AWS account identifiers, role ARNs, or secrets. To add publishing, follow
[the reusable workflow guide](../docs/reusable-workflows.md) and [AWS deployment guide](../docs/deployment.md) only after the
security and container jobs are working. Configure a repository/ref-scoped
OIDC trust policy and least-privilege ECR role first.

## Pin updates

The SHA is deliberately immutable. When adopting a newer reviewed framework
revision, update both the reusable workflow `uses:` references and the
security workflow's `framework-ref` input together. Do not replace it with
`main` for production use.

## Validation status

The fixtures are committed examples. They are not claimed to have run as
independent GitHub repositories yet; the copy-and-run procedure above is the
next portability acceptance test. Scanner results can change as vulnerability
databases and upstream base images change.
