---
name: independent-review
description: Review the delivered work before it is integrated, by someone or something that did not write it, and record the outcome so that a command can check it. Use when planning or executing the review step of a MEDIUM or HIGH risk plan, or when a project asks for a review of every change.
---

# Independent Review

Checks written together with the work share its wrong assumptions: they pass because the same idea is in both. A review looks for what the checks do not foresee. It is an ordinary plan step: no new stage, role or schema field.

## When

The risk level comes from `skills/approval-gate/SKILL.md`.

| Risk of the plan | Review step |
| --- | --- |
| LOW | Optional |
| MEDIUM | By default. The Planner may leave it out only when the plan changes documentation alone, or for another reason written in `payload.summary`: the approver reads it before approving |
| HIGH | Always |

The project context file may ask for more (for example a review of every change), never for less on HIGH. The rule applies to plans written since method 2.1.0: a plan approved earlier stays valid as it is.

## Where in the plan

After the steps that do the work and after the human's own trial, if the plan has one; before the last full check and the integration (merge, release, hand-over).

- The step's `paths` are the paths of the work (corrections happen here) plus the review folder, `WORKFLOW_HANDOFFS/<slug>/review`.
- Its criterion is the command below, with `match` `{"exit_code": 0, "regex": "REVIEW: PASS"}`:

```text
python skills/independent-review/check_review.py check <slug>
```

**Change path** (`skills/change-assurance/SKILL.md`): declare the step with the role `change` (it may correct the work) and place it after the other `change` steps and before `verify` and `post`. The certifier needs nothing else. A task has one review folder for its whole life:

- The task was already reviewed: continue in the same folder with the next round, `start <slug> --base <commit the change starts from>`. The earlier review step is reopened like every step that touches the affected paths, and its own criterion passes again after the new round: the `verify` step covers it. List the review folder in `expected_collateral`.
- The task was never reviewed: use `--dir change/review` in both commands, and `--from-revision <N>` with the revision of the change, so that the earlier work is not required.

## Who reviews

A review tool, an agent in a fresh session, or a person. Whoever it is:

- did not write the work, and starts from the difference and the approved criteria, not from the author's explanation;
- looks for wrong results on concrete input, broken existing behavior, missing cases and checks that cannot fail;
- reports each finding with the place and an example that shows it, and corrects nothing.

The Executor does not invoke another agent: when the reviewer is one, the human launches it. If no independent reviewer is available, the step is BLOCKED, not PASS.

## Procedure

1. `python skills/independent-review/check_review.py start <slug> --base <branch or commit the work started from>` writes `review.r1.json`: the files that differ from the base or that a step changed, with their digests. Without `--base` it records the present commit, which finds only what is committed from now on; without git only the step reports count.
2. Review every listed file. Move to `excluded`, with a reason, only what cannot be read usefully (generated or binary files). Say in `compared` what was read and in `limits` what was not verified.
3. Write every finding with a severity: `important` (wrong result, lost data, security, broken behavior or an unmet criterion) or `minor`. Leave its status `open`.
4. Reproduce each important finding before correcting it, when possible with a check that fails. Tell the human about the confirmed ones.
5. Correct, then run `start` again: round 2 lists only the files that changed since and the findings still open. Review the corrections and set each finding to `fixed` (with the `check` that proves it), `rejected` (with the `reason`) or `accepted`.
6. Repeat while a round brings important findings. After three rounds stop and let the human decide: corrections that keep bringing defects usually mean that the approach is wrong.
7. `check` gives the verdict. Any later change to a reviewed file makes it fail: run the review last, or review again.

Rounds are never edited once the next one exists, nor removed. The example is in [review-record.example.json](./review-record.example.json).

## Verdict

| Verdict | Exit | Meaning |
| --- | --- | --- |
| `PASS` | 0 | Every changed file reviewed in its present form; no important finding open |
| `PASS_WITH_RESERVATIONS` | 0 | As above, but a named human accepted an important finding (`accepted`, with `reason` and `accepted_by`) or files not reviewed in their last form (`"reviewed": false`, with `acceptance` `{accepted_by, statement}`) |
| `FAIL` | 1 | No review or no reviewed file, a changed file missing from it, a file changed since, or an important finding not settled |
| `BLOCKED` | 2 | A missing, incomplete or malformed record |

Only a human accepts: an agent never writes an acceptance that the human did not state. Report every reservation and note with the verdict.

The check proves that a review is recorded, complete and current. It does not prove that the review was good, nor who did it.

## Done when

`check` passes on the files that will be integrated, the human knows the important findings, and the round files are committed with the task.
