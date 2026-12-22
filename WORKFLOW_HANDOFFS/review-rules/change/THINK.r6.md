# THINK: review-rules, revision 6 (change path)

Decisions 20-27 of THINK.r5.md stay, with the same steps, paths and scope. No product file was changed under revision 5.

## Why

C1-BASE of revision 5 is BLOCKED by a defect of the plan. `wf check` runs the command of the criterion, and the command of REG1 read only the run after the change, which cannot exist at the baseline step. C9-CERT referred to REG1 too, so no criterion checked the verdict of the certificate.

## Decision

28. REG1 reads the runs recorded so far: the baseline must exist, and no recorded run may hold a failed check. The certifier compares the two runs check by check (gate G6).
29. REG3 is the verdict of the certifier, and is the criterion of C9-CERT.

The baseline is run again for this revision. The baseline plan of the change stays revision 4, the last one with PASS reports.
