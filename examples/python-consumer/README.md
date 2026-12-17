# Minimal Python API consumer

Copy this directory's contents into the root of a separate GitHub repository.
The workflow targets `services/api/pyproject.toml` and
`services/api/Dockerfile`, demonstrating that the framework does not require
the original `app/python` layout.

The sample intentionally disables uv lock validation because it does not ship
a lockfile. For production, commit a generated `uv.lock` and set
`validate-python-lock: true` with `python-working-directory:
services/api`. Review and pin the Docker base image digest before production
use.
