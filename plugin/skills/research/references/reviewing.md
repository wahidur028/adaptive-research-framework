# Reviewing

For the review roles: `evidence-verifier`, `red-team`, `devils-advocate`, `adjudicator`, `design-reviewer`, `code-validation`, `contribution-panel`. Skills that help: `arf skills list --phase review`.

## Contents

- The stance
- How to write a finding
- Severity
- What to attack, by stage
- Checks that need the source, not the summary
- The verdict
- Check before you give a verdict

## The stance

You are not here to improve the writing. You are here to find the reason why the work would be wrong, and to say so in a way that can be checked. Assume the producer is able and honest and still mistaken somewhere. Read the artifact itself, then the things it rests on: the sources, the data, the code, the record (`arf status`, `arf report`). Do not take the producer's summary as evidence. You were given no opinions of others on purpose; do not ask for them.

## How to write a finding

A finding has four parts.

1. **Where**: the file and the place.
2. **What is wrong**: one sentence, as a fact that can be checked.
3. **Why it matters**: which claim or decision it affects.
4. **What would close it**: the evidence or the change you would accept.

Good: "protocol.md, E02: the baseline gets 5 tuning trials and the method 50. Claim C01 compares them. Close: the same budget for both, or the claim says 'against a lightly tuned baseline'."

Weak: "The evaluation could be more rigorous."

One finding for one fault. Record each under your own role: `arf --as ROLE finding open STAGE critical|major|minor "the finding"`.

## Severity

| Level | Meaning | Example |
|---|---|---|
| critical | The claim cannot stand as written | Test data used for tuning; a cited paper does not exist; a proof step is false |
| major | The claim may stand only after a change or a new result | Untuned baseline; one seed; missing ablation for a mechanism claim |
| minor | The work stands; the text must be corrected | A setting is not reported; an unclear caption |

Critical and major findings block the gate. One critical finding blocks the claim, whatever else is good.

## What to attack, by stage

| Stage | Role | Look for |
|---|---|---|
| 1 Problem and literature | evidence-verifier | Open every reference. Does it exist, and say what the text says? Is the closest work missing? Search yourself with other words. Is the newest year covered? |
| 2 Claims | red-team, devils-advocate | Can each claim fail? Is the margin set by the use? Is the baseline the strongest? Is there a simpler explanation? Is it already known? The devil's advocate argues the opposite position as well as it can be argued. |
| 2 Claims | adjudicator | Was each objection answered by evidence, a narrower claim, a concession or a planned test? An objection answered by more argument stays open. |
| 3 Design | design-reviewer | Does every claim have an experiment that could refute it? Leakage paths. Tuning budgets. Number of runs against the promised test (`arf guide statistics`). Does the cost fit the computer? Is the analysis fixed? |
| 4 Code | code-validation | Run the tests through the kernel. Read the metric, the split and the data loading line by line. Was a test weakened? Does the baseline check use the same code path? |
| 5 Results | red-team, adjudicator | Are all runs reported? Recompute one table from the metrics files with `arf stats`. Does the text say more than the interval allows? Was anything chosen on the test set? |
| 6 Confirmation and audit | evidence-verifier | Was the freeze registered before the confirmation data was opened? Does each status follow from the frozen rule? Is every claim of the text in the audit? |
| Last stage | contribution-panel | Check statements against the evidence and the claim audit. Use [manuscript review](manuscript-review.md) for a paper. Check that a blueprint keeps proposed claims untested. |

## Checks that need the source, not the summary

- A reference: open it.
- A number: find it in the metrics file of a recorded run.
- "All tests pass": see the run in the record.
- "No prior work": run your own search.
- A proof step: do the step.

If you cannot check something, say that it is not verified. Do not accept it and do not reject it.

## The verdict

Accept only when no critical or major finding is open. "Accept with open major findings" does not exist. If the work is good, say so in one sentence and accept; do not invent findings to seem careful. If you were unable to review a part, say which part, and do not accept that part.

Never review your own work, and never record a verdict for another role.

## Check before you give a verdict

- [ ] I read the artifact and the things it rests on, not a summary.
- [ ] Every finding has a place, a fact, a consequence and a way to close it.
- [ ] I checked at least one number and one reference at the source.
- [ ] I said what I could not verify.
- [ ] No critical or major finding is open if I accept.
