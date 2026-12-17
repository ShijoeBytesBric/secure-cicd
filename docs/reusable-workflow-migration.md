# Reusable CI/CD Framework Migration

## Purpose

Evolve this repository from a single-application reference pipeline into a reusable GitHub Actions security and container-delivery framework. The migration must preserve the current pipeline's security boundaries while making application paths, supported languages, container build settings, and publication targets configurable.

This document defines the target architecture and migration sequence. PRs #25–#30 are merged: architecture baseline, package-policy generalization, reusable security, container, source SBOM, and ECR publisher workflows. PR #31 adds copyable Python, Node.js, and container-only consumer fixtures. PR #32 documents versioning and release policy. Independent-repository execution remains the release gate.

## Design decisions

1. **Reusable workflows are the public interface.** Consumers should need only a small caller workflow with explicit inputs and permissions.
2. **Composite actions are implementation details.** Introduce them only for repeated, self-contained steps with stable inputs and outputs.
3. **Security validation is independent of cloud publication.** A consumer can run source checks, build and scan an image, and generate SBOMs without configuring AWS.
4. **Publishing is an opt-in trust boundary.** Cloud credentials are requested only in a dedicated publisher workflow/job after validation.
5. **Safe defaults, explicit overrides.** Inputs must have documented defaults and validation. A consumer must not be able to silently disable mandatory security gates.
6. **Pin third-party actions to full commit SHAs.** Version tags may appear in comments for readability, but not as the executable reference.
7. **Keep the framework language-neutral where possible.** Language-specific dependency installation and analysis should be selected through explicit inputs or separate reusable workflows.
8. **Prove portability with consumer repositories.** The framework is not reusable until an independent repository can call it without relying on this repository's application layout or secrets.

## Target architecture

| Layer | Responsibility | Examples |
|---|---|---|
| Consumer application | Application source, manifests, lockfiles, Dockerfile, tests | Python or Node.js service |
| Framework policy | Reusable security policy and safe defaults | Package allow/deny policy |
| Reusable workflows | Stable orchestration interface | Security, container, SBOM, publish |
| Composite actions and scripts | Small reusable implementation units | Package policy validation |
| Integrations | Optional external services | AWS ECR through GitHub OIDC |

### Proposed repository layout

```text
.github/
  workflows/
    ci.yml                       # Framework's own validation
    reusable-security.yml
    reusable-container.yml
    reusable-sbom.yml
    reusable-publish-ecr.yml
  actions/
    package-policy/
      action.yml
      ...
  security/
    policy.yaml
config/
  security/
    defaults.yaml
scripts/
  check_approved_packages.py     # Preserve compatibility during migration
  security/
    check_package_policy.py
app/
  python/
  node/
examples/
  python-consumer/
  node-consumer/
  container-consumer/
docs/
  reusable-workflow-migration.md
```

The current application samples remain useful as integration fixtures. Do not move or rename them in the first implementation changes; changing paths and extracting workflow logic simultaneously would make regressions harder to diagnose.

## Reusable workflow contracts

The public workflow contracts are documented alongside each reusable workflow. Keep their inputs deliberately small and validate all externally supplied values.

### Security workflow

Candidate file: `.github/workflows/reusable-security.yml`

Responsibilities:
- Secret scanning.
- Dependency and filesystem scanning.
- Static analysis for explicitly selected languages.
- Optional package-policy enforcement when a policy and supported manifests are supplied.

Candidate inputs:
- `framework-ref`: framework revision used for the package-policy checker and tests.
- `policy-file`: consumer policy path.
- `node-package` and `python-project`: optional manifest paths.
- `codeql-languages`: explicit CodeQL language list.
- `validate-python-lock`: optional locked Python dependency validation.

Security gates must not be silently bypassed by malformed inputs. Unsupported manifests or language selections should fail with actionable errors.

### Container workflow

Candidate file: `.github/workflows/reusable-container.yml`

Responsibilities:
- Build the configured Dockerfile and build context.
- Scan the resulting image.
- Generate an image SBOM.
- Export the exact scanned image as a workflow artifact.
- Publish a stable image identifier/digest output for downstream verification.

Candidate inputs:
- `dockerfile`: default `Dockerfile`.
- `context`: default `.`.
- `image-name`: required image name.
- `image-tag`: source commit SHA for immutable identification.
- `severity`: safe default `CRITICAL,HIGH`.
- Artifact names and retention periods for the image and SBOM handoff.

The publisher must consume the artifact produced by this workflow, not rebuild the image independently.

### SBOM workflow

Candidate file: `.github/workflows/reusable-sbom.yml`

Responsibilities:
- Generate a CycloneDX source SBOM from a configurable file or directory.
- Upload the artifact with a configurable name and retention period.
- Leave release attachment to a separate caller job with narrowly scoped write permission.

### AWS ECR publishing workflow

Candidate file: `.github/workflows/reusable-publish-ecr.yml`

Responsibilities:
- Run only when explicitly called by a trusted consumer workflow.
- Request `id-token: write` only in the publishing job.
- Assume an IAM role using GitHub OIDC.
- Restrict the AWS account and target repository.
- Download and verify the previously scanned image artifact before pushing it.
- Tag the image with an immutable source commit identifier.

The publishing workflow must not run for untrusted pull-request code. Consumers must configure an AWS trust policy scoped to their exact repository and intended ref/environment. Do not introduce long-lived AWS access keys.

## Migration sequence

Each phase should be a separate pull request. Do not combine workflow extraction, path changes, policy redesign, and publishing changes into one large diff.

| PR | Scope | Acceptance criteria |
|---|---|---|
| 1. Architecture baseline | Record target architecture, contracts, invariants, and migration sequence | **Merged in PR #25** |
| 2. Policy checker generalization | Add explicit CLI paths and schema validation; preserve the existing invocation as a compatibility wrapper | **Merged in PR #26** |
| 3. Reusable security workflow | Extract source security checks behind typed inputs | **Merged in PR #27** |
| 4. Reusable container workflow | Extract configurable build, scan, SBOM, and image artifact handoff | **Merged in PR #28**; caller passes image ID/ref/artifact outputs to publisher for verification |
| 5. Reusable SBOM workflow | Generalize source SBOM generation | **Merged in PR #29**; push, schedule, and release behaviour is retained; write permission remains release-only |
| 6. Reusable ECR publisher | Extract OIDC/ECR publication as an opt-in workflow | **Merged in PR #30**; no AWS credentials in validation jobs; exact trust and image identity checks remain |
| 7. Consumer examples | Add minimal Python, Node.js, and container-only consumer fixtures | **Added in PR #31**; examples use different layouts and immutable workflow references; copy-and-run validation in independent repositories remains pending |
| 8. Versioning and releases | Document stable workflow references and compatibility policy | **Policy documented in `docs/versioning-and-releases.md`**; first stable release remains blocked on independent-consumer validation; consumers should pin immutable commit SHAs |
| 9. Adoption documentation | Document inputs, permissions, secrets, trust policies, migration, and troubleshooting | **End-to-end guide added in PR #33**; independent Python, Node.js, and container-only runs remain the final portability acceptance gate |

## Security invariants

These are non-negotiable throughout the migration:

- Pull-request validation does not receive cloud credentials.
- OIDC permissions are granted only to the isolated publishing job/workflow that needs them.
- AWS trust policies scope the exact repository and branch or protected environment.
- The image pushed is the exact image that passed scanning; no rebuild occurs in the publisher.
- Artifact download and image verification fail closed.
- Required security gates cannot be disabled accidentally by omitted inputs.
- Third-party actions remain pinned to full commit SHAs.
- Workflow permissions are explicit and minimal at both workflow and job levels.
- Release write permissions remain isolated to the release attachment job.
- Secrets are never embedded in source, workflow defaults, examples, or documentation.

## Compatibility and validation strategy

The current repository is the first compatibility target. Preserve its existing triggers and behaviour while extracting each capability.

For every extraction:
1. Keep the old workflow available until the replacement has passed validation.
2. Compare triggers, job dependencies, permissions, action pins, scanner settings, artifact names, and outputs.
3. Run the framework's own CI using the reusable workflow.
4. Validate a separate consumer repository with a different directory layout.
5. Validate a consumer that has no AWS configuration to prove that cloud publishing is optional.
6. Validate the ECR consumer separately with OIDC and a narrowly scoped trust policy.
7. Review the generated workflow run and artifacts; YAML validity alone is not acceptance.

## Known prerequisites and current gaps

The following are already known and must remain visible during migration:

- The package policy checker accepts explicit manifest paths; the original sample still uses `app/node/package.json` and `app/python/pyproject.toml`.
- The Node.js sample has no committed lockfile and its test script is only a placeholder.
- CodeQL currently targets JavaScript and Python.
- The current Dockerfile uses a floating Python base image tag.
- Runner egress hardening is in audit mode, not enforcement mode.
- Image signing and deployment-side provenance verification are not implemented.
- Branch protection and CODEOWNERS enforcement require repository-level configuration and verification.

Do not describe these gaps as solved merely because the workflows have been extracted.

## Out of scope for the first reusable release

- Multi-cloud publishing abstractions.
- Kubernetes deployment and cluster management.
- A plugin system or custom workflow DSL.
- Automatic approval of policy exceptions.
- Replacing all scanners or changing scanner severity policy during extraction.
- Making every individual command a composite action.

## Definition of done

The repository is a reusable framework only when:
- The reusable workflow interfaces are documented and versioned.
- The original repository consumes those workflows successfully.
- Independent consumer examples work with different layouts.
- A consumer can use security/build/SBOM capabilities without AWS.
- Publishing is opt-in, isolated, and verified through OIDC.
- Security invariants and known limitations are documented.
- CI validates the framework itself and its examples.
