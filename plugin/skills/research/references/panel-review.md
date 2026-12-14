# Internal manuscript review

## Contents

- Choose the route
- Freeze the reviewed files
- Review independently
- Respond and reassess
- Make a decision
- Checklist

## Choose the route

Read `arf status` and `arf panel show`. Only the researcher changes this choice in Study settings. Standard review keeps the stage ticket. Blueprints keep their existing plan check. The other routes simulate internal review. Never send a draft to a venue or external reviewer. Check confidentiality, review restrictions, conflicts and the actual venue criteria with the researcher. If a conflict or missing requirement prevents a fair assessment, stop and explain.

## Freeze the reviewed files

The lead checks that previous gates are current and that the manuscript, report and supporting evidence are registered. Include the exact extra files for review, for example `arf panel open --include final.pdf --include appendix.md`. Repeat `--include` for each extra file, including the venue rubric when available. Open without that option when there are no extras. Check file paths, versions and fingerprints in `arf panel show`. Resume an existing round. A new registration or change to reviewed bytes requires another check. Do not drop supplements when revising.

## Review independently

Give three separate contexts the identical packet, target venue, scope and actual round ID. Do not pass along verdicts, summaries or implied scores before colleagues finish. Each reads `arf guide manuscript-review`. The novelty reviewer compares the closest work and venue fit. The methods reviewer tests validity, inference and reproducibility. The contribution panel checks the seven manuscript criteria, reporting, significance and claim support.

Each reviewer uses their own role, for example `arf --as methods-reviewer panel review P1 revise "strengths, limitations, questions, confidence and why" --evidence "Table 2, row 3 and the matching run"`. Use accept, revise or reject. Give exact locations and unresolved checks. The panel view withholds text until all three submit. Shared findings and host traces can reveal views. Reserve discussion for after submission. Record critical or major issues as findings with the exact stage, evidence and closure conditions using `arf guide reviewing`.

## Respond and reassess

The writing team reads all three reviews and replies once with `arf --as writing-team panel respond P1 "answer each concern with evidence and proposed corrections"`. Preserve the reviewed files during rebuttal. Each reviewer independently rechecks with their role, for example `arf --as methods-reviewer panel recheck P1 revise "issue resolved or still open and why" --evidence "response item and source"`. Use fresh evidence and acknowledge any change of mind. Close findings only when the evidence warrants it. A promised change is still pending.

## Make a decision

For a conference the area chair weighs all reports and the rebuttal against the track criteria, writes a meta-review and addresses dissent. For a journal the handling editor assesses scope and integrity and specifies the revisions and further review needed. Use the assigned role, for example `arf --as area-chair panel decide P1 revise "synthesis and required changes" --evidence "basis for weighing the disputed result"`. A majority alone cannot settle a substantive objection.

Ready permits the lead to attempt the final gate after all blocking findings are addressed. It conveys no outside acceptance. Revise and reject stop this round. For revisions, register changed files and repeat review on the new packet. Keep the old decision in `arf panel show --history`. If no viable change remains, explain that to the researcher and wait.

## Checklist

- [ ] Check the target, venue policy, conflicts and exact evidence.
- [ ] Record three separate reviews, one response and three follow-ups for one packet.
- [ ] Explain disagreement, disclose missing checks and resolve blocking findings on evidence.
- [ ] Verify the assigned decision and packet before the final gate.
