# THINK: review-rules, revision 7 (change path)

Contingencies: K1..K12 apply as written in change-assurance

Decisions 20-29 stay. C1-C8 of revision 6 are PASS, the review is PASS_WITH_RESERVATIONS at round 25 and `check_review.py pending` prints none.

## Why

C9-CERT of revision 6 is BLOCKED: gate G7 fails, the other seven pass. The change record names five checks as `Class.test`, the suite writes them as `Class::test`. They exist and pass before and after the change. On a copy with the names corrected the verdict is CERTIFIED. The record is an indexed artifact, so it is not corrected in place (K5): a new revision with a new record.

Two texts of `wf adopt` found by the review are still wrong. The owner had decided to correct them in the next work; as a new revision is needed, they are corrected here (owner, 2026-12-22).

## Decisions

30. **The certificate covers the whole change**, C1 to D5: the frozen baseline is `baseline.r6.json`, recorded before the first change of the code, and the run after is a new one. D1-BASE changes nothing: it proves that the baseline is there, that every check of it still exists and none is worse, and that the checks named by the record are in it and PASS.
31. **The last line of a refused adoption gives no advice of its own** (R72): it sends to the finding above it, which names the section of ADOPTION_GUIDE.md.
32. **The finding does not name a version** (R117): with two copies it could be the one of the other copy. `wf detect` gives it.
33. C9-CERT is removed: its command reads the record of revision 6. REG3 is kept, with the new record, as the criterion of D6-CERT.
34. The review continues in `review/` from round 26, on the files of D2-TEXT.
