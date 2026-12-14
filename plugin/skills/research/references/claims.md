# Claims (stage 2)

Use this when you write `claims` and `exposure-score`. Templates: `arf template claims`, `arf template exposure-score`. Example: `arf example claims`. Test the file: `arf check claims claims.md`.

## Contents

- What a claim is
- Four kinds of claim in ML work
- Writing the falsification criteria
- Sizing a claim
- Facing the attack
- The Exposure Score
- Check before you register

## What a claim is

A claim is one sentence that the final paper wants to state as true, written before the work is done, together with the result that would show it to be false. If no result could show it to be false, it is not a claim. It is a hope.

Three to six claims are enough for most studies. One main claim, the claims it depends on, and the claims about why the method works.

## Four kinds of claim in ML work

| Kind | Example | What it needs |
|---|---|---|
| Comparison | "Method A reaches a higher exact-match score than baseline B on dataset D." | A named baseline, tuned with the same care; the same data and budget for both |
| Mechanism | "The gain comes from component C." | An ablation that removes C and nothing else |
| Scope | "The gain holds from 1,000 to 100,000 training examples." | Runs at the edges of the range, not only in the middle |
| Cost | "A needs no more than twice the compute of B." | Measured cost on the same hardware |

A paper that claims a comparison and implies a mechanism has two claims. Write both.

## Writing the falsification criteria

Write the result that would refute the claim, as a direction and a margin that matters.

- Good: "Refuted if the mean difference in exact match over five paired seeds is below 1 point, or if its 95% interval includes 0."
- Weak: "Refuted if A is not better." Better by how much, measured how, over how many runs?
- Wrong: "Refuted if the experiment fails." A crash refutes nothing.

Choose the margin from the use that the researcher named in the interview: the smallest difference that would change their decision. Do not choose it after seeing results.

Say what "inconclusive" means as well: for example, the interval includes both 0 and the margin. An inconclusive ending is honest and allowed.

## Sizing a claim

- **Name the conditions.** Model, data, language, scale, hardware. A claim holds where it was tested.
- **Fit the computer.** A claim that needs more than `arf machine` showed is a claim for a blueprint, or for a smaller setting. Say which.
- **One measure per claim.** If two measures can disagree, write two claims or name the primary one.
- **No exact numbers as expectations.** A direction and a margin. An expected exact number invites tuning toward it.

## Facing the attack

The red team and the devil's advocate will try to break each claim. Help them: list the assumptions under each claim yourself. Typical attacks:

- The baseline is weak or untuned.
- The test data leaked into training or into the choice of settings.
- The gain is inside the run-to-run noise.
- The measure does not capture what the user cares about.
- The comparison gives the new method more data, more compute or more tuning.
- A simpler explanation fits the same result.
- The claim is already known.

Answer each objection in one of four ways: evidence from a source, a narrower claim, a concession written into the limits, or a test added to the protocol. More argument is not an answer.

## The Exposure Score

After the attack, fill the exposure record: `arf exposure template > exposure.json`, then `arf exposure check exposure.json`. Rate what is still unresolved, not how good the idea feels. Use "U" where nothing was assessed. A wide interval is an honest result of stage 2.

## Check before you register

- [ ] `arf check claims claims.md` says "Valid".
- [ ] Every claim names its conditions and one measure.
- [ ] Every falsification criterion has a direction, a margin and a way to measure it.
- [ ] The margin comes from the use, and was written before any result.
- [ ] Mechanism claims are separate from comparison claims.
- [ ] The assumptions under each claim are listed.
