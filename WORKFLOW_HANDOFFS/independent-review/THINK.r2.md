# THINK: independent-review, revision 2

## Evidence

- S1 to S4 are done. The trials of S5 on nine copies of projects pass (`evidence/S5.trials.txt`).
- Review round 1 found six important defects (F1-F6), corrected with tests. Round 2 found nine more (G1-G9), nearly all in the comparison with git added for F3. By the rule of the skill itself the corrections stopped and the owner chose the approach (2026-12-17): the range of the work taken from git; without git, the paths declared by the step reports, said in a note.

## Options for "what had to be reviewed"

1. Difference from a fixed commit: what round 2 rejected.
2. Range between two commits, with rules for what comes after the second: needs to tell the commits of the task from those of others after a squash, a rebase or a merge.
3. **Chosen:** compare contents, not commits. With git, the work is what the branch would bring into its integration branch now: the files that differ between their merge base and the project folder, plus untracked files that are not ignored. Each must have been reviewed with exactly its present content. The start and the end of the range are written in the round as information.

## Decisions (they replace decision 5 of revision 1 and the one-folder rule)

11. A round records `target` (the branch, or a commit, given with `start --base`), `base` (the merge base) and `head`. `--base` is mandatory in the first round of a project with git; all rounds of a folder have the same target, or the record is BLOCKED. The target is resolved again at each `check`.
12. While the review is open, every file of the work must be in the rounds with its present digest, or excluded with a reason. A new commit, an uncommitted edit and an untracked file all count, because contents are compared. Files that no longer differ from the integration branch do not matter; nor do files that others changed there. `WORKFLOW_HANDOFFS/` is never part of the work.
13. A round records the active step (`plan`, `step`). The review is closed when that step has a PASS report: from then on `check` judges the recorded rounds only and says so in a note, so a finished task, and a later change that re-verifies it, stay valid. `check --open` ignores the closing report: it is the last command before the integration.
14. Each review has its own folder: `review` for the task, `change/review-r<N>` for a change. A later change reviews only its own files.
15. Without git (or before the first commit): the paths of all step reports since `from_revision` and of the active step, with a note that the check is less strict. If git appears later, the next round needs `--base`.
16. If everything is excluded, the check passes only with a named human's acceptance, as a reservation.
17. Paths are taken as git gives them; the only refusal is a path that leaves the project. A symbolic link is compared by its destination.
18. The rounds written with the earlier format stay in `review/` as history; the review of this work starts again in `review-r2`.

| Finding | Answer |
| --- | --- |
| G1 untracked files | 12 |
| G2 tip instead of merge base | 11 |
| G3 everything excluded | 16 |
| G4 finished task turns red | 13 |
| G5 base moved between rounds | 11 |
| G6 files of other tasks in a later change | 14 |
| G7 `--base` missing in the text | 11 |
| G8 unusual file names | 17 |
| G9 git appears later | 15 |

## Steps

S1-S4 stay. S5 becomes the new comparison with its tests and text; S6 is the old S5: trials again, review, CI, merge.

## Contingency

If the review of S6 finds again important defects in the comparison with git, the work stops and the owner decides between a simpler check and no git comparison.

## Risk

HIGH, as in revision 1; same constraints and same rollback.
