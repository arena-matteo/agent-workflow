# THINK: review-rules, revision 2

Revision 1 (THINK.md, decisions 1-15) stays. S1-S3 are done (4a8fad6, bf7486d, 1fa76a7).

## Owner (2026-12-21)

> per versioni antecedenti alla 1.5.x potremmo anche introdurre un metodo differente. Ad esempio; rendere un prompt, ottimizzato dal promptizer, tutta la pianificazione fatta fin oa quel punto. Poi eliminare le cartelle di riferimento del agent workflow pregresso e fare un adopt da 0 dell'ultima verisone per poi riapplicare da quel momento in poi la nuova versione dell'agent workflow

## Decision

16. **Clean restart for versions older than 1.5.x.** For them `wf upgrade` cannot tell customized files from the originals: it replaces them after a backup (`legacy-replace`) and the customizations must be carried over by hand. The guides offer a second, recommended path for these versions, written only as a procedure (no new command):
    1. The Prompter (`skills/prompter`, formerly promptizer) writes one prompt with the state of the planning so far: goals, decisions, tasks done and open, project rules that lived in the old method files.
    2. Commit the project: the restore point (the deletion below is undone with git, not with `wf rollback`).
    3. Delete only the folders and files of the old method (agents, instructions, skills of the method, as `wf detect` lists them). Keep `WORKFLOW_HANDOFFS/` (read-only history) and the project context file.
    4. `wf adopt` of the latest version: with the old copy gone, decision 10 does not refuse it.
    5. The Planner starts from the prompt of point 1 with the new version.
    `wf upgrade` stays the ordinary path and the only one for 1.5.x and later. S5 tries the clean restart on a copy older than 1.5.2.

## Steps

S1-S3 unchanged and done. S4 adds the procedure to UPGRADE_GUIDE.md, ADOPTION_GUIDE.md and the adoption-upgrade skill; S5 adds its trial. S6, S7 unchanged.
