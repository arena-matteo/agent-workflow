# THINK: review-rules, revision 3

Revisions 1 and 2 (THINK.md, THINK.r2.md, decisions 1-16) stay, except decision 8, replaced by decision 17. S1-S5 are done.

## Why

Review rounds 7-9 (`review/`) found that decision 8, a criterion that refuses every review with reservations, cannot work:

- R28: the regex also matches the words of the verdict inside a note. Its corrections (an anchored regex, then `check --strict`) brought R31, R32 and R35.
- R36: after a closing with a reservation, the criterion fails for every later change of the same task.
- R37: a plan that changes no project file (a deployment) can never pass: its best verdict is `PASS_WITH_RESERVATIONS`.
- R38: `close` accepts what the criterion refuses.

## Owner (2026-12-22)

Asked how to go on, the owner chose "accept the signed reservations": remove `--strict` and the match on the text; the criterion is the exit code 0 only, and the report of the step lists the reservations. For R39 the owner chose: correct the texts, an issue for the code.

## Decisions

17. **The criterion of a review step is the exit code alone** (replaces decision 8): `match` `{"exit_code": 0}` on `check_review.py check <slug>`. A reservation exists only when a named human accepted it: without the name `check` fails. So the criterion accepts what a person has accepted, and the report of the step lists every reservation. A project that forbids reservations says so in its context file, and the reviewer then leaves the finding open. `--strict` is removed. No test reads the wording of the skill.
18. **`wf adopt` and a second copy** (R39): the texts say that only a leftover skills folder is noticed and send to `wf detect`; the complete check goes to an issue (rule 2).

Plans approved earlier with a regex on the text stay valid.

## Steps

S1-S5 unchanged and done. S6 applies decisions 17 and 18 within its paths, and its own criterion follows decision 17. S7 unchanged.
