# Reusable CI/CD Framework Migration

## Purpose

Evolve this repository from a single-application reference pipeline into a reusable GitHub Actions security and container-delivery framework. The migration must preserve the current pipeline's security boundaries while making application paths, supported languages, container build settings, and publication targets configurable.

This document defines the target architecture and migration sequence. The architecture baseline and package-policy generalization are merged, and the reusable security workflow is merged. The reusable container workflow is being extracted in PR #28; the remaining SBOM, publishing, consumer-example, versioning, and adoption phases are pending.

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

The exact input schemas will be finalized in the implementation PRs. The initial public contracts should be deliberately small.

### Security workflow

Candidate file: `.github/workflows/reusable-security.yml`

Responsibilities:
- Secret scanning.
- Dependency and filesystem scanning.
- Static analysis for explicitly selected languages.
- Optional package-policy enforcement when a policy and supported manifests are supplied.

Candidate inputs:
- `languages`: explicit language list for static analysis.
- `scan-path`: source root, default `.`.
- `python-project`: optional Python project path.
- `node-project`: optional Node.js project path.
- `package-policy`: optional policy file path.

Security gates must not be silently bypassed by empty or malformed inputs. If a requested language or manifest is unsupported, fail with an actionable error rather than silently skipping the check.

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
- `image-name`: required or derived from a documented safe default.
- `image-tag`: default to the source commit SHA.
- `severity`: safe default `HIGH,CRITICAL`; consumers must not lower the gate without an explicit documented policy override.

The publisher must consume the artifact produced by this workflow, not rebuild the image independently.

### SBOM workflow

Candidate file: `.github/workflows/reusable-sbom.yml`

Responsibilities:
- Generate a source SBOM from a configurable source root.
- Optionally generate an image SBOM from an already-built image.
- Upload artifacts with explicit names and retention.
- Keep release attachment permissions in a release-only job.

The initial format should remain CycloneDX to preserve compatibility with the existing implementation.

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
| 1. Architecture baseline | Record target architecture, contracts, invariants, and migration sequence | Documentation matches the current implementation and does not claim unfinished capabilities |
| 2. Policy checker generalization | Add explicit CLI paths and schema validation; preserve the existing invocation as a compatibility wrapper | **Merged in PR #26**; configurable manifests and fail-closed validation added |
| 3. Reusable security workflow | Extract source security checks behind typed inputs | **Merged in PR #27**; existing repo calls it with least-privilege permissions |
| 4. Reusable container workflow | Extract configurable build, scan, SBOM, and image artifact handoff | In progress in PR #28; caller passes image ID/ref/artifact outputs to publisher for verification |
| 5. Reusable SBOM workflow | Generalize source and image SBOM generation | Push, schedule, and release behaviour is retained; write permission remains release-only |
| 6. Reusable ECR publisher | Extract OIDC/ECR publication as an opt-in workflow | No AWS credentials in validation jobs; exact trust and image identity checks remain |
| 7. Consumer examples | Add independent minimal Python, Node.js, and container consumers | Examples work without depending on framework-local app paths |
| 8. Versioning and releases | Document stable workflow references and compatibility policy | Consumers can pin a released version or immutable commit SHA |
| 9. Adoption documentation | Document inputs, permissions, secrets, trust policies, migration, and troubleshooting | A new consumer can adopt the framework from docs alone |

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

- The package policy checker currently assumes `app/node/package.json` and `app/python/pyproject.toml`.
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
