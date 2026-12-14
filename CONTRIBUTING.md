# Contributing to Agent Workflow

This file describes how **this repository** (the method template itself) is developed: setup, commits, branches, pull requests and releases. To *use* the method in your own project, read [docs/USER_GUIDE.md](docs/USER_GUIDE.md) instead.

## Setup after cloning

```sh
git clone https://github.com/arena-matteo/agent-workflow.git
cd agent-workflow
git config core.hooksPath .githooks
git config --local user.name  "<your name>"
git config --local user.email "<id>+<user>@users.noreply.github.com"
python -m pip install -r requirements.txt
python skills/agent-workflow/wf.py selftest
```

On GitHub, turn on **Settings → Emails → "Keep my email addresses private"** and **"Block command line pushes that expose my email"**.

## Public repository

The repository is public: anyone can read, clone, download and fork it. For now only the owner changes it:

- the owner is the only collaborator, so nobody else can push;
- interactions are limited to collaborators (renewed every six months): others cannot open issues or pull requests, or comment;
- workflows started by pull requests from forks wait for the owner's approval;
- secret scanning and push protection are on;
- commits, merges and pushes keep the owner's no-reply address, enforced by `.githooks/pre-push`.

Forks are welcome under the [MIT License](LICENSE).

## Commit convention

The subject follows [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/). The `.githooks/commit-msg` hook enforces it:

```text
<type>[(scope)][!]: <imperative subject, at most 72 characters, no trailing period>
```

- Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `build`, `ci`, `perf`.
- Scope: optional, lowercase (for example `wf`, `install`, `validator`, `certifier`, `skills`, `agents`, `docs`, `repo`).
- Write the subject in the imperative: "add", not "added" or "adds". Count the length with every suffix included (for example ` [skip ci]`).
- One logical change per commit.
- `[skip ci]` only on intermediate commits: the last commit of a pull request must run CI. GitHub reads the marker in the body too, and a squash merge copies every commit message into its body, so write the squash message yourself.

## Identity and pushing

- Every commit must use a GitHub no-reply email (`*@users.noreply.github.com`), as author and as committer.
- The `.githooks/pre-push` hook refuses any push that contains another email.
- No force-push and no history rewrite on shared branches without explicit confirmation from the owner.
- Chain dependent git commands with `&&` (or `set -e`), never with `;`: a refused commit must stop the push.

## Branches

Two long-lived branches:

| Branch | Role | Receives |
| --- | --- | --- |
| `main` | **PROD**: what is released; the only branch that gets version tags (`v*`) | promotions from `env/dev` and hotfixes, by pull request only |
| `env/dev` | **SYST TEST**: finished tasks integrated and tested together; the default branch on GitHub | task branches, by pull request only |

```text
feat/<slug> ─┐
fix/<slug>  ─┼─(PR, squash)──► env/dev ──(PR "release: promote…", merge commit)──► main ──► tag vX.Y.Z
chore/<slug>─┘                    ▲                                                   │
                                  └──────────── fast-forward after promotion ─────────┘
```

- Work happens on short-lived branches cut from an up-to-date `env/dev`:
  - `feat/<task-slug>`: new features of the method or the tooling;
  - `fix/<task-slug>`: fixes;
  - `chore/<task-slug>`: tooling, docs, CI, maintenance.
- **Task pull requests** target `env/dev` (the default) and are merged by **squash**, after green CI and the owner's approval. The pull request lists the task's acceptance criteria as a checklist, with evidence for each (see `.github/PULL_REQUEST_TEMPLATE.md`).
- Merge only at the exact commit that was checked: compare the pull request's head with the local commit and merge with that SHA (`gh api -X PUT repos/<owner>/agent-workflow/pulls/<n>/merge -f sha=<sha> -f merge_method=squash`).
- **Promotion to PROD**, when the owner decides: a pull request `env/dev` → `main` titled `release: promote env/dev to main (<date>)`, listing the tasks it brings, merged with a **merge commit** (`gh pr merge --merge`), never squash, so both branches keep one history. Then fast-forward `env/dev` to `main`:

  ```sh
  git fetch origin && AW_PROTECTED_PUSH=1 git push origin origin/main:refs/heads/env/dev
  ```

- **Hotfix**: `fix/<task-slug>` from `main`, pull request into `main` (`--base main`, squash), then a pull request `main` → `env/dev` merged with a merge commit to bring the fix back.
- **No direct pushes** to `main` or `env/dev`. GitHub protects both (pull request required, no force push, no deletion; administrators are not enforced, for the fast-forward after a promotion), and `.githooks/pre-push` refuses any push that updates them, unless `AW_PROTECTED_PUSH=1` is set for that one command; even then it refuses a push that is not a fast-forward. The only uses are creating `env/dev` and the fast-forward after a promotion.
- The repository bootstrap commits were the only direct commits to `main`.

## Releasing a version

1. On a `chore/release-<version>` branch: update `VERSION`, the `CHANGELOG.md` entry, `history/known-versions.json` if earlier files must be recognised, then regenerate the manifest:

   ```sh
   python skills/agent-workflow/wf.py manifest --write
   python skills/agent-workflow/wf.py selftest
   ```

2. Pull request into `env/dev`, squash merge.
3. Promote `env/dev` to `main` (above).
4. Tag the merge commit on `main`: `git tag -a v<version> -m "Agent Workflow <version>" && git push origin v<version>`.

## What every change must keep true

- `wf selftest` passes on Linux and Windows, Python 3.9 to 3.15 (3.9 on Windows only; the CI matrix in `.github/workflows/ci.yml`).
- `MANIFEST.json` is current: any change to a release file (agents, instructions, skills, root docs, `VERSION`, `requirements.txt`, `.gitignore`, CI, `history/`) needs `wf manifest --write`.
- The frozen schema 1.0 (`skills/agent-workflow/handoff.schema.json`) and its example stay byte-identical; legacy parity tests must keep passing.
- The `wf` command line stays standard library only; jsonschema stays optional and limited to validation.
- Documentation links and referenced paths resolve (checked by `wf selftest`).
- Agents, skills and instructions stay generic: no stack-, vendor- or project-specific residues.

## Files that are not part of the method release

`CONTRIBUTING.md`, `SECURITY.md`, `LICENSE`, `docs/`, `.githooks/` and `.github/PULL_REQUEST_TEMPLATE.md` belong to this repository only. They are not listed in `MANIFEST.json` and `wf adopt` never installs them in a target project.
