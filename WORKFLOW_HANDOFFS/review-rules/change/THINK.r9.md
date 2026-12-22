# THINK: review-rules, revision 9 (change path)

Contingencies: K1..K12 apply as written in change-assurance

Decisions 20-37 stay. Revision 8 is CERTIFIED and merged: `env/dev` by pull request 16, `main` by pull request 17. The tag `v2.2.0` does not exist yet.

## Owner (2026-12-22)

"After point 4 let us deal with issue 15: I would like to close this and then make version 2.2.0 official", and one plan for issue 15 and for the explanation of the reviewer in the guide (translated).

## Evidence

- R118, issue 15: `wf adopt` recognises the skills of the method by their names alone. Next to a main skill that is a link to the adopted one, a skill of the project named `create-plan` looks like another copy, and `--apply` refuses.
- The idea of decision 38, tried in memory on six cases: a skill of the project gives a warning; an old skill of the method is still refused; an old skill that was edited gives a warning; a whole second copy is refused, also when edited; links alone say nothing.
- The user guide has one dense paragraph on the review. The owner asked how it works, and for that explanation in the documentation.

## Decisions

38. **When the main skill of a folder leads to the adopted one, the content decides** (issue 15). `wf adopt --apply` refuses if a file that does not lead to the adopted folder has the content of a released version of the method, and warns otherwise. When the main skill is another file, nothing changes: it refuses.
39. **What is lost:** next to a linked main skill, an old skill of the method that was edited gives a warning and no longer a refusal, because it cannot be told from a skill of the project. It never passes in silence.
40. **The explanation goes in `docs/USER_GUIDE.md`**, as a section on the review round by round: what it is for, who does what, the two rules, the verdicts, the gate, what it does not prove. The skill stays the reference; the guide does not add rules.
41. This is a change of delivered work: a new baseline is run before it. The certificate covers `inst_plan.py`. The tests that use links also run with links refused, and the CI on Windows is green before the certificate.
42. The version stays 2.2.0: it has no tag yet. Merge, promotion and tag follow the certificate, each when the owner says.
