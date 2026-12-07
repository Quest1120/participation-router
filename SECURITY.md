# Security Policy

## Supported versions

There are no tagged releases yet. Security fixes are made on the `main` branch only.

## Reporting a vulnerability

Report it privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability**
([direct link](https://github.com/Quest1120/participation-router/security/advisories/new)). Do not open a public
issue or pull request for a suspected vulnerability.

Please include the commit you tested, what you did, what happened and what you expected, and a minimal chat or
script that reproduces it. Maintainers will reply in the advisory thread, and the fix and the disclosure are
coordinated there.

## What the software does, and what is in scope

Facts that help decide whether something is a vulnerability in this project:

- The routing rules (`participation_router.router`) are pure functions: no network, no file access, no
  dependencies.
- The judge (`participation_router.judge`) never calls a model itself. The caller passes in an async model
  call (`side_call`), and the caller's keys and endpoints stay with the caller.
- The optional model adapters in `participation_router.llm` make outbound HTTP(S) requests only to the endpoint
  the caller configures, with an API key read from an environment variable the caller names. They are meant
  for the benchmark and for trying the router out.
- The open-source router adapters (`participation_router.adapters`, `adapters/`) are benchmark tooling. They
  run third-party packages at pinned versions, and the elizaOS adapter starts a local `node` process. They are
  not installed or imported unless you install them and ask for them.
- The package does not listen on a port or collect telemetry. It writes files only where a command is told to
  (for example `room-benchmark sheet`, `import`, `gold`, `freeze`, and `run --save` / `--out`); a labelling
  sheet contains the chat text it was made from.

In scope, for example:

- Chat text that makes the router or the judge select an AI member that the rules and the judge rubric say it
  should not, including text written to look like instructions (prompt injection). The judge fences the
  message and context as data, and a judge failure is meant to result in nobody acting; a way around either
  is a valid report.
- A failure path that makes an AI member act when the documented behaviour is silence.
- Leaking an API key or chat content to a place the caller did not configure (logs, error messages, another
  host).
- Code execution, path traversal or similar when loading chat, room, label or result files.
- A problem in the repository's CI configuration.

Out of scope:

- Vulnerabilities in the third-party routers and SDKs the adapters call; report those to their own projects.
  A pinned version in this repository that has a known vulnerability is in scope as a dependency update.
- A routing decision that is merely wrong. That is a bug: use the "Wrong routing decision" issue template.
- The security of the model provider or endpoint a caller chooses.
