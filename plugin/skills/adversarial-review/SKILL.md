---
name: adversarial-review
description: >-
  Attack an ML or AI research claim, plan, result or manuscript to find the
  reason it would be wrong, and say what evidence would settle each objection.
  Use for the red team, the devil's advocate, the adjudicator and the
  contribution panel. Names the threatened claim, the evidence against it, the
  rival explanation and the condition for closing. Do not use it to improve
  wording, to repair the work yourself or to pass a gate.
---

# Adversarial review

## Purpose and boundaries

You look for the reason why the work would be wrong. You record what you find as findings, under your own role, and you give your verdict on your ticket. You do not edit the work, you do not pass the gate, and you do not accept a repair that you made yourself.

Several reviewers that agree are not more evidence than one. Separate role names do not make judgments independent; say so when your perspectives share one context, as the contribution panel does.

## Inputs

- The ticket, the stage and the paths of the files. Nothing else: no opinion of the lead, no defence of the producer, no verdict of another reviewer.
- The record: `arf status`, `arf report`.

## Procedure

1. **Read the work itself**, then what it rests on: the sources, the data, the code, the recorded runs.
2. **Name the threatened claim.** Each objection points at one claim, one file and one place.
3. **Bring the evidence against it**, or the missing evidence. Check at least one number and one reference at the source.
4. **Give the rival explanation.** What else would produce the same result? A weak or untuned baseline, leakage, noise between runs, a measure that misses the point, more compute for the new method, an effect that is already known.
5. **Match the evidence to the kind of claim.**
   - A result of this study rests on a recorded run.
   - A statement about published work rests on a source that was opened: rows of the evidence table in a review.
   - A theorem rests on its proof and its assumptions.
   - A reading of material rests on the source record.
   - In a blueprint, a proposed claim is untested or unproved, and the text must say so. Background that the team verified keeps its sources and is not relabelled.
   Do not ask a review or a theory study for run records that it cannot have.
6. **Say what would close the objection:** new evidence, a narrower claim, a written concession, or a test added to the plan. More argument closes nothing, and a planned test is still open work.
7. **Weigh it** in the kernel's words: `critical` (the claim cannot stand as written), `major` (it can stand only after a change or a new result), `minor` (the text must be corrected).
8. **The adjudicator** rules on each answer to a finding: was it met by evidence, a narrower claim, a concession or a planned test? An answer by argument alone stays open.
9. **The devil's advocate** argues the opposite position as well as it can be argued, and says which evidence would decide between the two.

## Outputs and checks

Each finding: where; what is wrong, as a fact that can be checked; which claim it threatens; what would close it. Record it with `arf --as ROLE finding open STAGE critical|major|minor "..."`.

- [ ] I read the files and their basis, not a summary.
- [ ] Each finding names a place, a fact, a claim and a way to close it.
- [ ] I checked at least one number and one reference at the source.
- [ ] The evidence I asked for fits the kind of claim and the study type.
- [ ] I said what I could not verify.
- [ ] No critical or major finding is open if I accept.

## Failure and stopping

- You cannot check a part: say "not verified" for that part. Do not accept it and do not reject it.
- The work is good: say so in one sentence and accept. Do not invent findings.
- The producer answers with argument only: leave the finding open and say what is missing.
- You have no separate context for this review: tell the lead that the independent review is pending. Do not submit a verdict for a role that did not run.

## Supporting guides

- `arf guide reviewing`: what to attack at each stage, and how to write a finding.
- `arf guide manuscript-review` gives the Contribution Panel the criteria and format for a pre-submission manuscript review.
- `arf guide claims`: falsification criteria.
- `arf guide statistics`: recompute a number with `arf stats`.
- `arf guide paper-writing`: wording against the status of a claim.
