# THINK: review-rules, revision 5 (change path)

Contingencies: K1..K12 apply as written in change-assurance

Decisions 1-19 stay. S1-S7 are done and merged into `env/dev` (pull request 14, 90286f6); the review is closed at round 15 with ten deferred findings.

## Owner (2026-12-22)

"Before bringing agent-workflow 2.2.0 to other projects, let us fix the issues still pending. We correct those, bring them to env/dev, then to main, and finally bring everything to the other projects" (translated). Eight issues are open, 6 to 13; they hold the ten deferred findings and `check_review.py pending` lists the same ten.

## Evidence

- Issues 6, 7 and 13 (R23, R24, R42, R44) have one cause: rule 1 looks at the round where a finding was born, not at the rounds where it asks for an answer, and it reads rounds of 1.0 with the fields of 1.1. The rule of decision 20, tried on the examples of the issues, catches each one; on the 15 real rounds of this task it asks 21 answers and finds all of them.
- Issues 8, 9, 10 and 12 (R29, R30, R34, R40, R43) concern what the promotion gate reads. They depend on each other: `independent-review/review` and `review-r2` of this repository, left as history by decision 25 of that task, end with 9 open important findings each. Listing open findings (issue 9) without a way to declare a replaced folder (issue 10) would block every promotion here.
- Issue 11 (R39): `detect_legacy` already finds the three folders of the method; `_warn_about_another_copy` reads `skills` alone.

## Options for issue 10

1. A field `replaces` in the first round of the new folder. Rejected: rounds are never edited, so folders already started over could not be declared.
2. The last folder by name or by date wins. Rejected: it guesses, and could hide a deferral.
3. **Chosen:** one file per task, signed by a human, that names the replaced folder and the one that replaces it.

## Decisions

20. **Rule 1 looks at the rounds that ask for an answer** (issues 6, 7, 13). A finding caused by a correction asks for an approach change in a round of 1.1, from round 3, when it is important there and it appears, is raised from minor, or is open while no earlier request for it is still running. A request runs while the finding stays open; it is answered by an `approach_change` naming the finding in a later round. So a reopened finding asks again, and one found in round 2 and fixed in round 3 asks nothing. In rounds of 1.0 `origin`, `from` and `approach_change` are ignored, whatever they contain.
21. **A closing proves its rounds** (issue 8). A closing whose `last_round` is greater than the rounds present is BLOCKED for `start`, `check`, `close` and `pending`.
22. **The gate lists important findings still open** (issue 9), as open and not as deferred, exit 1. The count of the first line includes them.
23. **Replaced folders are declared** (issue 10): optional file `WORKFLOW_HANDOFFS/<slug>/review-folders.json`, `{"replaced": [{"folder", "by", "reason", "decided_by"}]}`. `pending` does not judge a replaced folder and prints one `NOTE` line for each, with who decided. BLOCKED when the file is malformed, a field is missing, `folder` holds no round, or `by` holds no completed round, is the same folder, or is itself replaced in a circle. Only a human decides it; `check` does not read the file.
24. **One definition of the review folders of a task** (issue 12): every folder under the task folder that holds a `review.r*.json`, except the record folders of the method, `evidence/` and `change/` at the top of the task, where a copy is not a review; `--dir` refuses those two. Links to folders are followed once. A folder that cannot be read is BLOCKED and named, and does not hide the findings of the others.
25. **`wf adopt --apply` refuses for any of the three folders** (issue 11): `skills`, `agents` or `instructions` recognised by `wf detect` in a place other than the one of the adoption. The finding names every one.
26. **The two folders of `independent-review`** are declared replaced: `review` by `review-r2`, `review-r2` by `review-r3`, for the reason written in decision 25 of that task. Approving this plan is the owner's decision recorded in `decided_by`.
27. The version stays 2.2.0: it is not on `main` yet and no project has it. The changelog entry is corrected in place, and the limits that the guides state for these defects are removed.

## Limits kept

- An `executor.agent.md` or `create-prompt.instructions.md` written by the project itself, in a usual folder other than the one adopted, is taken for an earlier copy, as `wf detect` already does. The refusal says which folder.
- The gate reads the present checkout: it must be the branch to promote.

## Risk

HIGH: the gate of every promotion and the entry of the method in a project. Rollback: revert the squash commit on `env/dev`; no schema, validator or certifier file changes.

## Review

Same folder `review`, from round 16. Rule 1 and rule 2 both apply from the first round. A finding deferred again would block the promotion again, so the aim is to correct.

## Steps

C1-BASE runs the suite on the unchanged code. C2-RULE1, C3-GATE and C4-ADOPT correct the code, each with tests seen failing first. C5-TEXTS updates the guides and declares the two folders. C6-REVIEW marks the ten findings fixed with their checks and reviews the change. C7-VERIFY repeats the criteria of the reopened steps. C8-POST and C9-CERT compare the suite and certify.

After the certificate, outside the plan because the certifier wants it last: pull request into `env/dev`, CI green, `check_review.py close`, squash-merge at the checked commit; then `check_review.py pending` with exit code 0 on `env/dev`, and the promotion to `main` with its own pull request when the owner confirms it.
