# THINK: review-rules, revision 11 (change path)

Contingencies: K1..K12 apply as written in change-assurance

Decisions 40, 41, 45 and 46 stay. F1 to F3 and G1 to G3 are PASS. G4-REVIEW is BLOCKED by R124 (round 31).

## Evidence

- Telling a skill of the project from an old one of the method needed three rules in three rounds: the digest (R120: installed files differ), the lines (R121, R123: very old and UTF-16 files), the lines in doubt refused (R124: an old skill wrapped by an editor gives only a warning; 2.2.0 refused it).
- Each miss is of the worse kind: a second copy of the method left in place. The defect of issue 15 is of the milder kind: a refusal that writes nothing, with a way that works (`wf upgrade` with the folders named), tried on its example: the skill of the project is kept.
- The owner agreed before round 31 to stop here if it found important defects caused by the correction (2026-12-22): `wf adopt` refuses again as in 2.2.0 and the guide explains the case.

## Decisions

48. **`wf adopt --apply` refuses again next to skills with names of the method, whatever their text** (it replaces decisions 38, 39, 43 and 44). The code that compares texts is removed.
49. **The guide explains the case of issue 15:** the refusal may concern skills of the project; nothing was written; do not delete them; run `wf upgrade` with the folders named, which keeps them. A test runs that way from the start to the end.
50. **R122 stays corrected:** a folder is found by its main file also when that file is a link. 2.2.0 said nothing there.
51. **What is lost against 2.2.0:** nothing. What issue 15 asked, an adoption that goes on by itself there, is not done: it is closed with the explanation.
52. G4 to G7 are removed and replaced by H3 to H6. The baseline stays `baseline.r9.json`.
