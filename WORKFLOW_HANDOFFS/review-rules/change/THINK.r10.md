# THINK: review-rules, revision 10 (change path)

Contingencies: K1..K12 apply as written in change-assurance

Decisions 20-37, 40 and 41 stay. F1, F2 and F3 of revision 9 are PASS. F4-REVIEW is BLOCKED: round 29 found R120, and the owner changed the version to release.

## Owner (2026-12-22)

"If we close issue 15 I want us to move officially to version 2.2.1. Update the tag where needed" (translated).

## Evidence

- R120, caused by the correction of R118: `wf adopt` and `wf upgrade` rewrite the paths inside the skills for the folders of the project, so the files that they installed differ from the released ones. Next to a linked main skill, 13 skills of 2.1.0 installed in `.claude/` give only a warning; before F2 they were refused.
- Comparing with the content rendered for one layout is not enough: the paths written in a skill also depend on the folders of the agents, of the instructions and of the context at the time of that install, which are not known.
- Measured on the 95 released files of the skills, all versions, rendered for three layouts and also with 50 lines added: at least 81% of the lines of the release are still there. Between two different skills of the method at most 17%; a skill of a project with the same name, 5%.

## Decisions

43. **The text is compared, not the digest** (it replaces the comparison of decision 38). Next to a linked main skill, a file is of the method when it holds at least half of the lines of one of its releases, whatever the paths and the lines added. It is refused. Any other file gives a warning.
44. **Decision 39 falls:** an old skill of the method that was edited is refused again. What stays a warning is a file that no longer holds half of any release.
45. **The version is 2.2.1** (it replaces decision 42). 2.2.0 is on `main` without a tag. CHANGELOG.md has an entry 2.2.1 with issue 15 and the guide; `history/` knows 2.2.0, so that `wf upgrade` recognises a copy of it made by hand.
46. The tag to create, after the promotion and when the owner says, is `v2.2.1` alone.
47. F4 to F7 are removed and replaced by G4 to G7: one review, one verification and one certificate for issue 15, the guide and the version. The baseline stays `baseline.r9.json`, taken before the first change.
