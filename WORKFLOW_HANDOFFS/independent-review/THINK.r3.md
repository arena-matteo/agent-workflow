# THINK: independent-review, revision 3

## Evidence

- Revision 2: S5 done (3c5b025). During S6 the trials passed (`evidence/S6.trials.txt`); review round 1 found H1-H7, corrected in 236bd7f; round 2 found J1-J9 (`review-r2/`), five of them a PASS that is not deserved. The rounds of the whole work found 6, 9, 7 and 9 important defects: the approach does not converge.
- Most of them come from two sources: the comparison with git (bases that move, conflicts, subfolders, uncommitted files) and the inference, from step ids and reports, that a review is closed.
- The method already records what each step changes: `wf report` computes `changed_paths` from the baseline taken at `wf step start`, with git or without.
- The owner chose to drop the comparison with git (2026-12-18).

## Options

1. Keep correcting the comparison with git. Rejected: no convergence.
2. Only the written rule, no checker. Rejected: nobody would notice a review that was skipped or made old by a later edit.
3. **Chosen:** the checker uses only what the method records, in the same way for every project.

## Decisions (they replace 11-17 of revision 2)

19. The work is the `changed_paths` of the reports of the task, whatever their status, plus what the active step has changed so far. Never part of it: `WORKFLOW_HANDOFFS/`, the state files of the guard hooks, `__pycache__`. The checker does not call git itself. `target`, `base`, `head`, `plan.step`, `--base` and `--open` disappear.
20. Every path of the work must be in the rounds with exactly its present digest, or excluded with a reason. If everything is excluded, a named human accepts it, as a reservation.
21. Closing is explicit and does not depend on step ids. `check_review.py close <slug>`, run after the last report and right before the integration, repeats the check and, only if it passes and no step is active, writes `close.r<N>.json` with the last round and the reports it covers. From then on those reports ask for nothing, so later tasks may change the same files.
22. One folder for the whole life of the task. Reports written after the closing (a replan, a later change) are new work: their paths, and only those, must be reviewed in their present form by a further round in the same folder. The criterion of the first review step stays valid when a change re-verifies it. `--dir` remains only to start a review over.
23. An id stands for one finding (H4 stays).
24. Limits, written in the skill and in the guide instead of handled in code: edits made outside a step, or committed before the report of their step, are not noticed; a reviewer that reads commits needs the work committed before `start`; with the guard hooks enabled the Executor's file tools cannot edit the created round, as already happens with report skeletons.
25. The earlier rounds stay in `review/` and `review-r2/` as history. The review of this work starts over in `review-r3`.

| Finding | Answer |
| --- | --- |
| J1, J2 closing by step | 21, 22: no step id is read |
| J3, J4, J5, J6 git | 19: no comparison with git |
| J7 bytecode without git | 19 |
| J8 uncommitted edits, J9 guard hooks | 24 |

F1-F6 and the parts of G and H that do not concern git keep their tests.

## Steps

S1-S4 stay. S5 and S6 of revision 2 are superseded; their report and evidence stay as history. S7 simplifies the checker, its tests and the texts. S8 repeats the trials, reviews, runs the CI and merges.

## When the last review is enough

Only a PASS that is not deserved in the documented normal use, or a defect that blocks that use, stops the merge. Rare cases become limits in the skill, as minor findings. If the review finds a blocking one that a small correction does not solve, the work stops and the owner decides whether to publish the written rule without the checker.

## Risk

HIGH, as before; same constraints and same rollback (revert of the squash commit).
