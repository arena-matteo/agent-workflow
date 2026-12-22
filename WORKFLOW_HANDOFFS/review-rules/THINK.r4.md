# THINK: review-rules, revision 4

Revisions 1-3 (decisions 1-18) stay; decision 17 loses its sentence on projects that forbid reservations, replaced by decision 19. S1-S5 are done.

## Why

Round 10 found R41, caused by the correction of R35: the skill says that the check fails where the project forbids reservations, but the command does not know that rule and passes. A finding caused by a correction from round 3 asks for a different approach (rule 1) and cannot be deferred.

## Owner (2026-12-22)

Asked how to solve R41, the owner chose "let the command check it", not a text that leaves the prohibition to people. For R40, R42, R43 and R44 (pre-existing) the owner chose: defer all four, two issues.

## Decision

19. **A project setting that the command reads.** Optional file `.agent-workflow/review.json`, written by the project like `detectors.json`: `{"forbid_reservations": true}`. Without the file, or with `false`, nothing changes (decision 17).
    - With `true`, `check` and `close` fail on a reservation that a person could have avoided: an important finding `accepted`, or a file accepted without a review of its last form.
    - Not forbidden, because no better verdict exists (R37): work that changes no project file, or only excluded files. They stay reservations signed by a named human.
    - What a closing already covers is not judged again (R36): only findings whose last round came after the last closing, and only files of the work still open.
    - `check` and `close` use the same function, so they cannot disagree (R38). `start` and `pending` do not read the file.
    - A malformed file, an unknown key or a value that is not true or false is BLOCKED (exit 2): a prohibition is never ignored in silence.
    - The criterion of a review step stays the exit code 0 of `check <slug>`: no option, no match on the text.

## Rollback

Remove the function and the paragraph; no record or schema changes, and projects without the file never notice.

## Steps

S1-S5 unchanged and done. S6 applies decision 19 within its paths, tests first. S7 unchanged. This is the second revision for S6, the last one the method allows for a step.
