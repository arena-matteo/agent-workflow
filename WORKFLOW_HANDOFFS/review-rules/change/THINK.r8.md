# THINK: review-rules, revision 8 (change path)

Contingencies: K1..K12 apply as written in change-assurance

Decisions 20-34 stay. Revision 7 is CERTIFIED and its review is closed at round 26.

## Why

The CI of pull request 16 is green on Linux and red on Windows, on every version of Python, for one test: `PromotionGateTests.test_a_link_to_a_file_is_ignored`. The helper `link()` of the tests always asks for a link to a folder, also when the target is a file. Windows makes such a link and it leads nowhere, so the gate is right to call it broken. macOS and Linux ignore the argument, so the local suite could not show it. The checker is correct and does not change.

## Decisions

35. The helper asks for a link to a folder unless the target is a file. No product file changes.
36. The CI, which runs on Windows too, is a criterion of the change, checked before the certificate and not only before the merge.
37. The certificate still covers the whole change against `baseline.r6.json`. The review continues from round 27, on the test file.
