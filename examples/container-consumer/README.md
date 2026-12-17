# Container-only consumer

Copy this directory's contents into the root of a separate GitHub repository.
It has no language package manifest and calls only the reusable container
build/scan and source SBOM workflows. The custom Dockerfile and build context
show that consumers are not tied to the framework's own application paths.

This example intentionally omits source-security policy checks and AWS
publishing. Add the reusable security workflow if you need those controls.
Review and pin the Docker base image digest before production use.
