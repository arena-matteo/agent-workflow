# Resume point: review-rules (method 2.2.0)

Paused on 2026-12-21 at the owner's request, after review round 6. Step S6 is reported BLOCKED (report.S6.r1.json).

## State

- Plan r2 approved (token 1b7cb172). S1-S5 done. S6 (independent review) BLOCKED: `check_review.py check review-rules` fails.
- Rounds in `review/`: r1 R1-R5; r2 R6-R13 (R11 rejected); r3 R14; r4 approach change 1 (one definition of a valid deferral) and R15; r5 approach change 2 (one list of outstanding deferrals) and R16-R20; r6 approach change 3, approved by the owner (the rules are judged from the whole history of each finding), and R21, R22.
- Open: **R21** and **R22**, both caused by the correction of R20. The exemption of rule 1 for a finding "never corrected and then rejected or accepted" can still be avoided (accepted without `accepted_by` after lowering to minor; rejected after a round marked it fixed without a check).

## Next

1. Rule 1 asks for an approach change for R21 and R22 (round 6 >= 3). Proposal: remove that exemption altogether, so rule 1 applies to every finding caused by a correction and important in any round from round 3, whatever its later status. Update SKILL.md and CHANGELOG.md to match. Ask the owner first: it reverses the corrections of R2 and R12.
2. Tests first (seen failing), then the change; record `approach_change` with `findings: ["R21", "R22"]` in round 7, then review round 7 with explicit file targets.
3. R21 and R22 come from corrections: rule 2 cannot defer them.
4. When the check passes: run `wf step start` on S6 again, `wf check` S6, write the S6 report, finish the step, commit; then S7 (push, pull request into env/dev, CI on three systems, report, `check_review.py close`, squash-merge).
5. Afterwards: upgrade the projects that use the method to 2.2.0 (one plan each), then resume the paused trial task with a plan revision.
