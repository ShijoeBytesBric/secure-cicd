# Versioning and Release Policy

## Status

This document defines the release contract for the reusable workflows. It does
not create or imply that a stable release has already been published. The
first stable `v1.0.0` release must wait until the release-readiness checks
below are complete, especially independent-consumer validation.

Until a stable major release exists, consumers should pin reusable workflow
calls to a reviewed full commit SHA. Do not assume that a `v1` or `v1.0.0`
reference is available.

## What is versioned

The public API is the set of reusable workflow files and their contracts:

- `.github/workflows/reusable-security.yml`
- `.github/workflows/reusable-container.yml`
- `.github/workflows/reusable-sbom.yml`
- `.github/workflows/reusable-publish-ecr.yml`

Treat each workflow's `workflow_call` inputs, defaults, types, required
secrets, outputs, permissions, artifact contracts, and security behavior as
public API. The package-policy script and its command-line interface are also
part of the security workflow's compatibility surface.

## Semantic versioning

Use semantic version tags in the form `vMAJOR.MINOR.PATCH`.

| Change | Version increment | Examples |
|---|---|---|
| Breaking public-contract or security-behavior change | MAJOR | Remove/rename an input or output; change an input type; remove a workflow; change a required secret; change artifact/output semantics; change a default in a way that breaks callers; require new caller permissions |
| Backward-compatible capability | MINOR | Add an optional input with a safe default; add an output; add a new reusable workflow; add a supported configuration option |
| Backward-compatible correction | PATCH | Fix a bug without changing the documented contract; correct docs; update a pinned action or scanner version after validation without changing caller requirements |

A security fix may require a behavior change. Do not delay a necessary
security fix merely to preserve compatibility. Document any consumer impact
and choose the version increment according to the actual contract change.

Treat changes to security gates, scanner severity defaults, permission
requirements, OIDC trust expectations, artifact verification, or package
policy semantics as compatibility-sensitive. Review them explicitly rather
than assuming they are ordinary implementation details.

## Consumer reference choices

A reusable workflow can be called using a full commit SHA, a release tag, or a
major-version tag:

```yaml
jobs:
  security:
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-security.yml@FULL_40_CHARACTER_COMMIT_SHA
```

| Reference | Behavior | Recommended use |
|---|---|---|
| Full commit SHA | Immutable reference to one reviewed commit | Strongest reproducibility; recommended for production and regulated environments |
| Exact release tag, e.g. `@v1.2.3` | Points to a specific release tag, provided the tag is protected | Readable and controlled upgrade cadence |
| Major tag, e.g. `@v1` | Maintainer moves it to the latest compatible v1 release | Convenient updates, but behavior can change without a caller-file change |

A tag is not inherently immutable. Protect release tags with repository rules
or rulesets, restrict who can create/update them, and never silently move an
exact `vMAJOR.MINOR.PATCH` tag. The major alias is intentionally movable and
must only advance to a release that preserves the major-version contract.

For the strictest supply-chain control, pin the reusable workflow to the full
commit SHA even when a release tag exists. Record the corresponding release
version in a comment for maintainability.

Example:

```yaml
jobs:
  source-sbom:
    # secure-cicd v1.2.3
    uses: ShijoeBytesBric/secure-cicd/.github/workflows/reusable-sbom.yml@FULL_40_CHARACTER_COMMIT_SHA
```

Do not use `@main`, a feature branch, or an unreviewed pull-request ref in a
production consumer.

## Release process

A maintainer should perform these steps for each release:

1. Merge the change through a reviewed pull request after required checks pass.
2. Confirm the framework's own CI is green on the exact commit to be released.
3. Run the Python, Node.js, and container-only examples from separate
   consumer repositories; record the tested commit and workflow runs.
4. For a release that includes ECR publishing changes, validate the publishing
   path in a trusted test repository using a repository/ref-scoped AWS OIDC
   trust policy and least-privilege ECR permissions. Never use an untrusted
   pull request to test cloud publication.
5. Review all four reusable workflow contracts, action SHA pins, scanner
   versions, default severities, permissions, secrets, outputs, and artifact
   names/retention.
6. Review the diff from the previous release and assign the semantic version.
7. Create an annotated release tag `vMAJOR.MINOR.PATCH` on the exact tested
   commit. Protect the exact tag against updates.
8. Publish GitHub Release notes describing changes, migration actions,
   security-relevant behavior, and any known limitations.
9. For a compatible release, move the corresponding major alias (for example,
   `v1`) to the same commit. Never move it to an untested commit.
10. Verify the exact release tag and major alias resolve to the intended
    commit, and update consumer examples/docs to demonstrate the chosen pinning
    style.

Do not create a release solely because a PR merged. Release readiness is a
separate decision from merge readiness.

## Release checklist

- [ ] Framework CI passes on the exact release commit.
- [ ] Independent Python consumer passes.
- [ ] Independent Node.js consumer passes.
- [ ] Independent container-only consumer passes.
- [ ] ECR OIDC path is validated if the release changes publisher behavior.
- [ ] Inputs, defaults, outputs, secrets, permissions, and artifact contracts reviewed.
- [ ] Third-party actions remain pinned to full commit SHAs.
- [ ] Security-impacting changes and migration notes documented.
- [ ] Semantic version selected and previous-release diff reviewed.
- [ ] Exact version tag protected and points to tested commit.
- [ ] GitHub Release notes published.
- [ ] Major alias points to the same tested compatible release commit.
- [ ] Consumer documentation shows immutable SHA pinning as the strict option.

## Current release readiness

The reusable workflows and copyable consumer fixtures are present. However,
the examples are not yet confirmed as executed from independent repositories.
Therefore, the framework should not yet advertise a stable `v1` release.
Complete the external-consumer acceptance test first, then cut the initial
`v1.0.0` release from a reviewed commit.
