# Minimal Node.js consumer

Copy this directory's contents into the root of a separate GitHub repository.
The workflow targets `services/web/package.json` and
`services/web/Dockerfile`, and sets the Python manifest path to an empty
string to demonstrate a Node-only policy check.

The sample uses Node.js built-in HTTP modules and has no third-party runtime
dependencies or lockfile. Add a committed package lock and use a reproducible
install command when introducing dependencies. Review and pin the Docker base
image digest before production use.
