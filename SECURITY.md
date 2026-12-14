# Security Policy

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.

Report it privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability** (private vulnerability reporting). Only the maintainer sees the report.

Include, when you can:

- the version (`VERSION`, or the commit) and your platform and Python version;
- the command or file involved and the exact steps to reproduce;
- the impact you expect (for example: a handoff that passes validation when it should not, an approval that can be forged, a path that escapes the project, a command executed without approval);
- any proof of concept, with secrets and personal data removed.

You will get an acknowledgement on a best-effort basis. Fixes are released through the normal branch flow (`fix/` branch, pull request, promotion to `main`) and noted in `CHANGELOG.md`; the advisory is published once a fix is available.

## Supported versions

| Version | Supported |
| --- | --- |
| 2.0.x (latest `main`) | yes |
| older releases | no: upgrade with `wf upgrade` (see `UPGRADE_GUIDE.md`) |

## Scope

In scope: the `wf` command line and its libraries, the handoff validator and schemas, the change certifier, the guard hooks, the install engine, and the agent, instruction and skill files as shipped.

Out of scope: the behaviour of the language models and AI tools that load the method, and the security of the projects it is installed into. Approvals record a name bound to exact content but do not authenticate people: this is a documented limit, not a vulnerability.
