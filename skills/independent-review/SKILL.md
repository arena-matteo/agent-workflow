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

Each review step has its own folder. A second review step of the same task (after a replan, for example) uses another one: add `--dir review-r<N>` to the commands, with the revision of its plan.

**Change path** (`skills/change-assurance/SKILL.md`): declare the step with the role `change` (it may correct the work) and place it after the other `change` steps and before `verify` and `post`. Its folder is `change/review-r<N>` (`--dir change/review-r<N>`), and it reviews the files of the change only: if the delivered work is still on the same branch, not integrated yet, give `--base` the commit the change started from instead of the branch. Run `check --open` for the task's folder at that commit, before the change begins, and for the folder of the change before the integration: together they cover everything. The certifier needs nothing else. If the delivered plan had a review step, that step is reopened like every step that touches the affected paths; its own criterion still passes, because a closed review is history (see below), so the `verify` step can cover it.

## Who reviews

A review tool, an agent in a fresh session, or a person. Whoever it is:

- did not write the work, and starts from the difference and the approved criteria, not from the author's explanation;
- looks for wrong results on concrete input, broken existing behavior, missing cases and checks that cannot fail;
- reports each finding with the place and an example that shows it, and corrects nothing.

The Executor does not invoke another agent: when the reviewer is one, the human launches it. If no independent reviewer is available, the step is BLOCKED, not PASS.

## Procedure

1. `python skills/independent-review/check_review.py start <slug> --base <branch the work goes into>` writes `review.r1.json` with the files to review and their digests. Run it while the review step is active (`wf step start`), so that the record names the step; during an ordinary work step it refuses.
2. Review every listed file. Move to `excluded`, with a reason, only what cannot be read usefully (generated or binary files). Say in `compared` what was read and in `limits` what was not verified.
3. Write every finding with its own id (`start` prints the ids already in use; the same id always keeps the same summary) and a severity: `important` (wrong result, lost data, security, broken behavior or an unmet criterion) or `minor`. Leave its status `open`.
4. Reproduce each important finding before correcting it, when possible with a check that fails. Tell the human about the confirmed ones.
5. Correct, then run `start` again (no `--base`: it stays the same): round 2 lists only the files whose content was not reviewed yet and the findings still open. Review the corrections and set each finding to `fixed` (with the `check` that proves it), `rejected` (with the `reason`) or `accepted`.
6. Repeat while a round brings important findings. After three rounds stop and let the human decide: corrections that keep bringing defects usually mean that the approach is wrong.
7. `check` gives the verdict; run it through `wf check` and write the report of the step. Commit, and right before the integration run `check <slug> --open` once more (with the `--dir` of the review, if it has one): it considers what changed after the report and fails on anything that is not committed, because the integration takes the commit and not the folder. If it fails (a conflict solved in the integration step, for example), run `start` again for the same folder and review what it lists.

Rounds are never edited once the next one exists, nor removed. The example is in [review-record.example.json](./review-record.example.json).

## What has to be reviewed

Contents are compared, not commits: rewriting or squashing commits changes nothing, changing a file does.

| Project | The work |
| --- | --- |
| With git | What the branch would bring into the branch named by `--base` now: every file that differs from their common commit, committed or not, and every untracked file that is not ignored. Files that others changed there do not count |
| Without git (or before the first commit) | The paths named by the step reports since `--from-revision` and those the active step changes. The verdict says that the check is less strict: a file that no report names is not noticed |

`WORKFLOW_HANDOFFS/`, the state of the guard hooks and untracked `__pycache__` folders are never part of the work. If you work directly on the integration branch, give `--base` the commit the work started from.

**Closed review.** Once the review step has a PASS report (against the plan of the last round or a later revision), `check` judges the recorded rounds only and says so: later tasks may change the same files. With `--open` it considers them again.

## Verdict

| Verdict | Exit | Meaning |
| --- | --- | --- |
| `PASS` | 0 | Every file of the work reviewed with its present content; no important finding open |
| `PASS_WITH_RESERVATIONS` | 0 | As above, but a named human accepted an important finding (`accepted`, with `reason` and `accepted_by`), files not reviewed in their last form (`"reviewed": false`), or a work made only of excluded files (both with `acceptance` `{accepted_by, statement}` in the round) |
| `FAIL` | 1 | No review, no work to review, a changed file missing from it, a file changed since, or an important finding not settled |
| `BLOCKED` | 2 | An incomplete or malformed record, or git cannot tell what the work is (unknown branch, shallow clone) |

Only a human accepts: an agent never writes an acceptance that the human did not state. Report every reservation and note with the verdict.

The check proves that a review is recorded, complete and current. It does not prove that the review was good, nor who did it.

## Done when

`check` passes on the files that will be integrated, the human knows the important findings, and the round files are committed with the task.
