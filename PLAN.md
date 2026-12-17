# Implementation status

This records repository-level status. It does not prove account-level settings are enabled or that the framework has passed independent consumer validation.

| Area | Status | Notes |
|---|---|---|
| Secret scanning | Implemented | Gitleaks and TruffleHog |
| Dependency and filesystem scanning | Implemented | Trivy and Dependency Review |
| Package policy | Implemented | Checks declared Node.js and Python packages |
| Python dependency locking | Implemented | \`uv.lock\` validated with \`uv sync --locked\` |
| Node.js dependency locking | Incomplete | No committed lockfile in sample |
| Static analysis | Implemented | CodeQL for JavaScript and Python |
| Container build and scan | Implemented | Trivy blocks configured HIGH/CRITICAL findings |
| Image SBOM and handoff | Implemented | CycloneDX artifact; publisher verifies image ID |
| Source SBOM | Implemented | CycloneDX artifact; release attachment in caller |
| AWS OIDC and ECR publishing | Optional workflow implemented | Requires consumer-specific IAM and ECR configuration |
| Consumer examples | Added | Python, Node.js, and container-only; independent execution required |
| Action pinning | Implemented | Full commit SHAs; review periodically |
| Runner egress enforcement | Not implemented | harden-runner uses audit mode |
| Image signing/provenance verification | Not implemented | Image ID comparison is not signing or provenance |
| Branch protection | External configuration | Enable and verify in GitHub settings |
| CODEOWNERS | Needs configuration | Replace \`@security-team\` placeholder |
| Application tests | Incomplete | Node.js test command is a placeholder |
| Reproducible container base | Incomplete | Base image tag is not digest-pinned |
| License | Missing | No repository license file |

## Release gate

Do not publish a stable major release until Python, Node.js, and container-only examples have run from independent consumer repositories using immutable framework references. Record successful runs and verify documented permissions and inputs.

This is a reusable CI/CD reference framework, not a complete production deployment platform.
