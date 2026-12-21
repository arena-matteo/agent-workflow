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

The project context file may ask for more (for example a review of every change), never for less on HIGH. The rule applies to plans written since method 2.1.0: a plan approved earlier stays valid as it is. The rounds rules below (origin, approach change, deferral) apply to rounds of record version 1.1, written by `start` since method 2.2.0; rounds of 1.0 keep their meaning.

## Where in the plan

After the steps that do the work and **before** the human's own trial, if the plan has one, so that the human tries the reviewed version once; before the last full check and the integration (merge, release, hand-over). Corrections asked for by the human's trial get a further round before the closing.

- The step's `paths` are the paths of the work (corrections happen here) plus the review folder, `WORKFLOW_HANDOFFS/<slug>/review`.
- Its criterion is the command below, with `match` `{"exit_code": 0, "regex": "REVIEW: PASS(?![A-Z_])"}`: the regex is searched, so a plain `REVIEW: PASS` would also match `REVIEW: PASS_WITH_RESERVATIONS`. Use the plain form only when the plan accepts reservations, and say so in `payload.summary`:

```text
python skills/independent-review/check_review.py check <slug>
```

The folder serves the whole life of the task: a second review step (after a replan, for example) adds rounds to it, for the new work only. Give another folder (`--dir review-2` in every command) only to start a review over.

**Change path** (`skills/change-assurance/SKILL.md`): declare the step with the role `change` (it may correct the work) and place it after the other `change` steps and before `verify` and `post`. Use the same folder and command as the task, and list the folder in `impact.expected_collateral` of the change record. If the delivered work was closed (see below), only the files of the change are reviewed. If the delivered plan had a review step, that step is reopened like every step that touches the affected paths; its criterion is the same command, so the `verify` step can cover it.

## Who reviews

A review tool, an agent in a fresh session, or a person. Whoever it is:

- did not write the work, and starts from the difference and the approved criteria, not from the author's explanation;
- looks for wrong results on concrete input, broken existing behavior, missing cases and checks that cannot fail;
- reports each finding with the place and an example that shows it, and corrects nothing.

The Executor does not invoke another agent: when the reviewer is one, the human launches it. If no independent reviewer is available, the step is BLOCKED, not PASS.

## Procedure

1. `python skills/independent-review/check_review.py start <slug>` writes `review.r1.json` with the files to review and their digests. The digests are those of the files as they are in the project folder: do not commit the work of the step before its report (see Limits). Give the reviewer the listed files as explicit targets (their paths, or their difference from the last reviewed version); never let a review tool choose its own default comparison, such as the branch against the main branch, which may read other work.
2. Review every listed file. Move to `excluded`, with a reason, only what cannot be read usefully (generated or binary files). Say in `compared` what was read and in `limits` what was not verified.
3. Write every finding with its own id (`start` prints the ids already in use; the same id always keeps the same summary), a severity: `important` (wrong result, lost data, security, broken behavior or an unmet criterion) or `minor`, and an `origin`: `correction` when the correction of another finding caused it (`from` names that finding), else `pre-existing`. The origin is required from round 3 and never changes. Leave its status `open`.
4. Reproduce each important finding before correcting it, when possible with a check that fails. Tell the human about the confirmed ones.
5. Correct, run the checks of the corrections, and only when they pass run `start` again: a round opened while a correction is still changing records a content that is about to change. The next round lists only the files whose content was not reviewed yet and the findings still open. Review the corrections and set each finding to a status (below).
6. Repeat while a round brings important findings, following the rules of the rounds below.
7. `check` gives the verdict; run it through `wf check` and write the report of the step.
8. After the last report of the task, with no step active, run `check_review.py close <slug>`: it repeats the check and, if it passes, writes `close.r<N>.json`. Commit it with the task. If a file changed in the meantime (a conflict solved during the integration, for example), it fails: add a round for what it lists.

Rounds and closings are never edited once the next one exists, nor removed. The example is in [review-record.example.json](./review-record.example.json).

### Statuses of a finding

| Status | When | Needs |
| --- | --- | --- |
| `open` | Not settled | |
| `fixed` | Corrected | `check`: the check that proves it |
| `rejected` | Not a defect | `reason`. Never for a real defect left for later: that is `deferred` |
| `accepted` | A named human takes the risk; a reservation. A project may forbid it | `reason`, `accepted_by` |
| `deferred` | Rule 2 below | `issue`, `reason`, `decided_by` |

## Rules of the rounds

Corrections that keep bringing defects usually mean that the approach is wrong; edge cases that keep appearing in a sound approach should not hold the work back for ever. Rounds are counted per review folder.

| Rounds | Important finding caused by a correction | Important pre-existing finding |
| --- | --- | --- |
| 1-2 | Correct it | Correct it |
| From 3 | **Rule 1: change the approach** | Correct it |
| From 6 | Rule 1 | Correct it, or **rule 2: defer it** |

**Rule 1, change the approach.** From round 3, a finding caused by a correction and important in any round stops the patching. Before correcting, design a different implementation that removes the cause of the defects (not only this one) and write it in the next round (or, if that round missed it, in any later one) as `approach_change` `{summary, approved_by, findings}`, where `findings` lists the ids it answers. `approved_by` names the human when the new approach changes what the human has already tried or the scope of the plan (then ask first); otherwise it is `null`. Without it `check` fails. A finding never corrected and then rejected as not a defect, or accepted by a named human, asks for nothing; lowering it to minor, or rejecting it after a patch, does not avoid the rule. If the new approach does not fit the approved plan, the step is BLOCKED and the plan is revised.

**Rule 2, defer to an issue.** From round 6, an important pre-existing finding that does not stop the feature from being used may be deferred, only when the human decides it: open an issue in the project's tracker, linked to the branch of the work, and set the status `deferred` with `issue` (for example `owner/repo#12`), `reason` and `decided_by`. A finding caused by a correction, a minor finding (it stays `open`, as a note) or a finding before round 6 cannot be deferred. The review passes and lists it as `DEFERRED`; the closing records it. Only a fix with its `check` settles a deferred finding: a later round that marks it `rejected` or `accepted` fails, and the promotion gate keeps listing it, with its issue, until a round marks it `fixed` with a check. A deferral outside these rules fails the check and stops the gate until a later round corrects it.

**Promotion gate.** Before promoting the work to the next environment (for example from `env/dev` to `main`), run:

```text
python skills/independent-review/check_review.py pending
```

It lists, for every task, the deferred findings that no later round marked `fixed` with a check, and the deferrals that break rule 2 (exit 1), or prints `PENDING: none` (exit 0). Do not promote while it lists any. The fix is a later change of the same task, in the same review folder: further rounds follow the same rules, so new findings are corrected or, from round 6, deferred again.

**Rounds and correction cycles.** The report of the review step counts in `--cycles` only the reruns of its criterion (0-5); the rounds are counted by the records, whatever their number.

## What has to be reviewed

The work is what the steps of the task changed: the `changed_paths` of every report, also of steps that failed, and what the active step has changed so far. It is the same with and without git. `--from-revision <N>` starts from a later plan revision, for a task whose first part was finished before this rule.

- Contents are compared, not commits: rewriting or squashing commits changes nothing, changing a file does.
- `WORKFLOW_HANDOFFS/`, the state of the guard hooks and `__pycache__` folders are never part of it.
- **Until the closing** every later change to a reviewed file makes `check` fail, whoever made it. **After it** other tasks may change the same files; only what new steps of this task change must be reviewed, with at least one new round (also when they change no file). Without a closing, a later change of the task asks again for every file that others changed since.

**Limits.** Not noticed: an edit made outside a step, a file committed before the report of its step, and a file outside the project folder. So edit only inside steps, and commit after the report. With the guard hooks enabled, the Executor's file tools may not edit the round that `start` created, as for report skeletons: complete it from the terminal, or let the human do it.

## Verdict

| Verdict | Exit | Meaning |
| --- | --- | --- |
| `PASS` | 0 | Every file of the work reviewed with its present content; no important finding open; deferred findings are listed as `DEFERRED` |
| `PASS_WITH_RESERVATIONS` | 0 | As above, but a named human accepted an important finding (`accepted`, with `reason` and `accepted_by`), files not reviewed in their last form (`"reviewed": false`), a work made only of excluded files, or one that changed no project file, such as a deployment whose runbook was reviewed (all with `acceptance` `{accepted_by, statement}` in the round) |
| `FAIL` | 1 | No review, no work to review and nobody accepted it, a changed file missing from it, a file changed since, an important finding not settled, a missing approach change (rule 1) or a deferral outside rule 2 |
| `BLOCKED` | 2 | An incomplete or malformed record, or `close` while a step is active |

Only a human accepts: an agent never writes an acceptance that the human did not state. Report every reservation and note with the verdict.

The check proves that a review is recorded, complete and current. It does not prove that the review was good, nor who did it.

## Done when

`check` passes on the files that will be integrated, the human knows the important and the deferred findings, each deferred finding has its issue, and the round files are committed with the task.
