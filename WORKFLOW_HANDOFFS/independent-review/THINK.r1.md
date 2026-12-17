# THINK: independent-review, revision 1 (method 2.1.0)

## Evidence

- The method has no review of the delivered work before it is integrated: the Executor verifies its own steps (`agents/executor.agent.md`, `skills/validate-output/SKILL.md`). In a project that added such a review, it found 17 and 9 defects in two deliveries whose tests all passed; three of them were introduced by corrections of earlier findings.
- The envelope schemas are closed (`additionalProperties: false`), the certifier knows a fixed set of roles, and the legacy parity tests pin both. A normal plan step with a `command` criterion needs no change there.
- Upgrade trials with a mock 2.1.0, 2026-12-17, on copies: 2.0.0 installed (root and `.github` layouts), 2.0.0 with a customized agent (kept, `.new` written), 1.5.2 (dry run), two real projects at about 1.0: all work and leave `WORKFLOW_HANDOFFS/` untouched. Adoption in a project without the method works, in preset and custom folders, and rolls back byte for byte.
- Two defects found: (a) a 2.0.0 copied by hand, without `install.json`, is labelled 1.5.0 and its customized files are replaced (backup kept) instead of becoming conflicts; (b) `wf adopt --layout X` on a project that has an earlier install in other folders adds a second copy without a finding.

## Options

1. A new field or stage in the schema: rejected, older validators would refuse new plans.
2. A new agent role in the chain: rejected, one more manual handoff for every task; the Evaluator of agent-loop already judges deliveries after the fact.
3. **Chosen:** a skill, a planning rule and a small deterministic checker; the review is an ordinary plan step.

## Decisions

1. New skill `skills/independent-review`: `SKILL.md`, `check_review.py` (standard library, Python 3.9+), `review-record.example.json`. The reviewer is a tool, an agent in a fresh context, or a person; it did not write the change, starts from the diff and the approved criteria, and corrects nothing.
2. Rule, by the risk level of `skills/approval-gate`: LOW optional; MEDIUM by default, may be left out only for a documentation-only plan or a reason written in the plan that the human reads before approving; HIGH always. A project context file may ask for more, never for less on HIGH. It applies to plans written from 2.1.0 on: plans approved earlier stay valid as they are.
3. Place: after the owner's own check if the plan has one, before the final checks and the integration. In the change path the review step has the role `change` and comes before `post`, with its record under `change/`: the certifier stays as it is.
4. Record `WORKFLOW_HANDOFFS/<slug>/review/review.r<N>.json`, one per round, never overwritten: task, plan, reviewer, limits, reviewed files with their digest (line endings folded), findings (`important` or `minor`; `fixed` with its check, `rejected` with the reason, `accepted` by a named human, or `open`).
5. `check_review.py start <slug>` writes a skeleton with the changed paths of the PASS reports and their digests; `check_review.py check <slug>` exits 0, 1 or 2 like the certifier. It fails when there is no record, an important finding is open, a fixed finding names no check, a path changed by an earlier step was not reviewed, or a reviewed file changed after the last round. Accepted important findings and a correction left without a new round pass only with a named human's written acceptance, as `PASS_WITH_RESERVATIONS`.
6. A correction needs a new round limited to it; after three rounds the human decides.
7. The check proves that a review is recorded, complete and current, not that it was good: the skill says so.
8. Install engine: 2.0.0 becomes a known version (`history/known-versions.json` and its archive, for the rendered layouts and merges); `wf adopt` reports a finding that names `wf upgrade` when an earlier install exists in other folders. No existing decision on files changes.
9. Guides: a table "which command do I need" (never had the method: adopt; any earlier version, also before 1.5.0: upgrade), and the notes for 2.0 to 2.1.
10. `VERSION` 2.1.0, changelog and manifest in the same pull request, instead of a separate release branch: the upgrade tests need the final version.

## Constraints

Schemas 1.0 and 2.0, `validate_handoff.py`, `certify_change.py`, approvals and digests stay byte-identical; every existing test passes unchanged; the files stay generic, without project names.

## Not included

Project copies (each is upgraded on its own, with its owner's command), the agent-loop extensions, a review of code that existed before.

## Risk

HIGH: more than 10 files; release of a new version. Rollback: revert the squash commit; a project goes back with `wf rollback --apply`.
