# THINK: review-rules, revision 1

## Evidence (the trial of 2.1.0)

- E1. Rounds kept finding defects: 5, 2, 1, 1, 3, 1, 3, 3, 1 important findings in rounds 1-10 (round 7 was opened by mistake and not reviewed). Of them, R6, R8, R10, R11, R12 were caused by corrections; R9, R13-R20 existed before (edge cases of a date model).
- E2. The skill says "after three rounds stop and let the human decide"; the owner wants a rule instead: from round 3 a defect caused by a correction means changing the approach.
- E3. There is no honest status for a real defect that is left for later: `rejected` means "not a defect", `accepted` hides it and some projects forbid it.
- E4. Procedure step 1 says "if the reviewer reads commits, commit the work first", and the limits say "files committed before the report of their step are not noticed": the new files of the review step disappeared from the round and from the report.
- E5. A review tool run without a target compared the branch with the production branch and reviewed other work.
- E6. A round opened before the correction's tests passed recorded a content that changed right after (a round "not reviewed").
- E7. The review sat after the human trial: corrections from the review changed what the human had already checked.
- E8. The criterion regex `REVIEW: PASS` is applied with `re.search` (scf_check.py): it also matches `REVIEW: PASS_WITH_RESERVATIONS`.
- E9. `wf report --cycles` allows 0-5 (frozen schema, `correction_cycles` maximum 5), while a review step may take more rounds.
- E10. A reviewer found that `wf adopt --apply` writes the second copy of the method before saying it would (inst_plan.py `_warn_about_another_copy` only adds a finding; install.py applies the plan regardless).

## Decisions

1. **Origin of a finding.** From record version 1.1 (written by `start` from 2.2.0) every finding has `origin`: `correction` (caused by the correction of another finding: `from` names it) or `pre-existing` (in the work before the review, or found in parts the corrections did not touch). Rounds of version 1.0 stay valid as they are; their findings count as `pre-existing`.
2. **Rule 1, from round 3: change the approach.** When a round numbered 3 or more records an important finding with origin `correction`, patching stops: the next round must carry `approach_change` `{summary, approved_by}` describing a different implementation that removes the source of the defects; `approved_by` names the human when the change alters what the human already checked or the plan's scope (else null). Without it the check fails. This replaces "after three rounds stop and let the human decide". In rounds 1-2 such findings are corrected as usual.
3. **Rounds 3-5:** pre-existing findings are corrected as usual.
4. **Rule 2, from round 6 (counted per task folder): defer.** An important finding with origin `pre-existing` that does not block the use of the feature may get status `deferred`, only from round 6, with `issue` (the tracker reference, for example `owner/repo#12`), `reason` and `decided_by` (the human). A deferred finding lets the review pass: the check prints it as `DEFERRED` and `close` lists it in the closing record. A finding of origin `correction`, a minor finding, or one before round 6 cannot be deferred.
5. **Promotion gate.** New command `check_review.py pending`: lists every deferred finding of every task folder that a later round has not marked `fixed`, with its issue; exit 1 when there is any. Before promoting a branch to the next environment (for example `env/dev` to `main`) it must print none. The fix is a change on the same task, in the same review folder: further rounds follow the same rules.
6. **Statuses** become `open`, `fixed`, `rejected` (not a defect, with a reason), `accepted` (a named human, a reservation; projects may forbid it) and `deferred` (4).
7. **Procedure corrections (E4-E7):** the work of the review step is committed after its report; the reviewer gets the round's files as explicit targets, never a default comparison; a round is opened only when the corrections pass their checks; the review step goes after the work steps and before the human trial, and corrections from the trial get a further round before closing.
8. **Criterion (E8):** `match` `{"exit_code": 0, "regex": "REVIEW: PASS(?![A-Z_])"}` everywhere the method shows it.
9. **Rounds and cycles (E9):** the frozen schema stays; the skill says that rounds are counted by the records, and that the review step's report counts only the reruns of its criterion (0-5).
10. **Adopt (E10):** with that finding `--apply` refuses and changes nothing (exit 1); a test seen failing first.
11. **Release 2.2.0:** VERSION, CHANGELOG, guides, manifest; frozen files byte-identical; selftest; trials on copies, among them the review folder of the trial and of this repository's earlier task under the new checker.
12. **Review of this work** with the rules it introduces (folder `review`), before the CI and the merge into `env/dev`. Promotion to `main` and tag `v2.2.0` only when the owner says.

## Risk

HIGH: more than 10 files; release of a new version of the method. Rollback: revert the squash commit on `env/dev`; projects upgraded to 2.2.0 go back with `wf rollback`. No frozen file changes; plans and rounds written earlier stay valid.

## Addendum (owner's question: upgrade and adopt to 2.2.0, no regressions)

13. **Upgrade paths.** A project installed with `wf` (state file and base archive in `.agent-workflow/`) upgrades from 2.1.0 by a three-way merge, as today. A copy of 2.1.0 made by hand is recognised only from `history/`: S4 adds `history/legacy-2.1.0.zip` and the 2.1.0 entry of `history/known-versions.json`, as 2.1.0 did for 2.0.0. 2.0.0, 1.5.2 and older stay as they are. Adoption on a project without the method is unchanged; on a project that already has the method it now refuses (decision 10) and points to `wf upgrade`: a deliberate change, written in the changelog.
14. **No regressions.** Frozen files byte-identical (AC5); every existing test passes unchanged, except the checker tests that pin a rule this plan changes ("stop after three rounds" becomes decision 2, the adopt test of decision 10), each named in the report; the full selftest with the legacy-parity tests; rounds, closings and plans written earlier stay valid, including criteria with the old regex; the trials of S5 run every upgrade path with rollback.
15. **Versions older than 1.5.2** (owner's question). Unchanged by 2.2.0: `wf upgrade` finds them in any of the usual folders; files that match no known version are `legacy-replace` (replaced after a backup in `.agent-workflow/backup/`, differences listed in the report), removed features are listed as obsolete, and artifacts that no schema validates stay as read-only history. `wf adopt` on such a project now refuses and points to `wf upgrade` (decision 10). S5 tries both on a copy older than 1.5.2.
