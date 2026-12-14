# Freeze, confirmation and claim audit (stage 6)

Use this when you write `analysis-freeze`, `confirmation-result` and `claim-audit`. Templates: `arf template analysis-freeze`, `arf template confirmation-result`, `arf template claim-audit`. Example: `arf example claim-audit`. Test the audit: `arf check claim-audit audit.md`.

## Contents

- Why there is a freeze
- What is frozen
- The confirmation run
- If confirmation disagrees
- The claim audit
- Studies without a confirmation run
- Check before you register

## Why there is a freeze

During stage 5 the team looks at results and makes choices: settings, checkpoints, prompts, which analysis to show. Each choice fits the data a little. A result that was chosen because it looked good will look less good on new data. The freeze separates the search from the test: first fix everything, then test once on data that took no part in any choice.

## What is frozen

Write into `analysis-freeze`, before any confirmation data is touched:

- the candidate: the exact method, its settings, the checkpoint or its hash;
- the claims, by id, as registered;
- the confirmation data: what it is, and the proof that nothing has used it (when it was set aside, where it is, its checksum);
- the procedure: the commands and configs that will run;
- the analysis: the measure, the comparison, the number of runs, the `arf stats` input layout, and the rule that turns the numbers into supported, refuted or inconclusive.

After registration the kernel knows the hash of this file. A change after this point is a change request, and the confirmation then needs fresh data.

### Linked evidence

For a brief with `evidence_policy: linked-v1`, add these fields to `analysis-freeze`:

- **Split manifest**: a study-relative UTF-8 JSON path with `train`, `validation`, and `test` lists of stable sampling or group IDs. Use the same IDs across candidate revisions. Add an optional `order` object mapping every ID to an integer time position for a chronological study. The kernel checks overlap and supplied chronology.
- **Confirmation experiments**: comma-separated IDs from the current protocol. Predeclare the entire confirmation matrix.
- **Frozen inputs**: a JSON array of study-relative file paths for the runnable candidate, config and evaluator manifest.
- **Decision rule**: the primary metric, comparator, practical margin if relevant, and supported/refuted/inconclusive rule.

Reserve each declared confirmation run with `--confirmation --experiment E01` (using its own ID). Include any additional known inputs with `--input`. Put planned repeated seeds for the same experiment in one approved command. Add **Run IDs** to `confirmation-result` as comma-separated settled job IDs with recorded results. A changed freeze cannot release test units already used by an older freeze. A started linked confirmation consumes the planned attempt even when it fails. After a technical failure, retain the failed run and get a separately approved freeze and fresh evidence before another confirmatory test. Use an exploratory label or report inconclusive if independent evidence is unavailable.

The manifest checks declared IDs and file hashes. Keep holdout outcomes in separately controlled storage until authorized release. Verify the provenance, grouping, actual chronology, and input custody against the real study. An agent that can read files directly is not isolated by these checks alone.

## The confirmation run

Run the frozen procedure once. Record every number with `arf job result`. Compute with `arf stats`. Write `confirmation-result` with the numbers as they came out, the rule applied to them, and the verdict for each claim.

Do not look at the confirmation data before the freeze, not even at its size by class. Do not rerun because the result disappoints. A crash for a technical reason may be rerun; record the crash.

## If confirmation disagrees

A confirmation that does not support the claim is a result. Report it.

| What you see | What it means | What to write |
|---|---|---|
| The difference is smaller than in stage 5 but the rule is still met | The usual shrinkage | Supported, with the confirmed size |
| The interval includes 0 | The stage 5 result was not confirmed | Inconclusive |
| The difference has the other sign and the interval excludes 0 | The claim is wrong under these conditions | Refuted |

Then say what is known about why: selection during stage 5, a difference between the data sets, too few runs. A new analysis that rescues the claim is exploratory and is labelled so.

## The claim audit

The audit lists every claim that the final text will make and gives each its final status. The kernel checks the form; the evidence verifier checks the content.

| Status | Use it when |
|---|---|
| supported | The frozen rule was met on confirmation evidence |
| refuted | The frozen rule shows the opposite |
| inconclusive | The evidence does not decide |
| exploratory | Found by search, not confirmed; a pattern to test in a later study |
| untested | No evidence was collected (always the case in a blueprint) |

For every supported or refuted claim, name the evidence basis (which runs, which data) and the proof (the file and the place in it where the numbers are). A claim that is in the paper and not in the audit is a finding.

Check the wording against the status. "Improves" needs "supported". "May improve" and "we observe" are for exploratory claims, and the text must say that they are exploratory.

For linked supported or refuted claims add **Evidence artifacts** as comma-separated registered kinds. Use `confirmation-result` for an experiment, `results` for exploratory work, `evidence-table` for a review, `proof` for theory, or `source-record` for qualitative work. For empirical claims also add **Run IDs**. The kernel verifies these run IDs refer to successful jobs with recorded results and protocol tests for the claim. Keep the real numbers, units and reasoning in Evidence basis and Proof. The verifier checks what those records support.

## Studies without a confirmation run

Exploratory, review, theory and qualitative studies go straight to the audit. The audit then says how each claim was reached: how patterns were searched and selected, which rows of the evidence table support a statement, which proof and assumptions, which sources. Rival explanations are listed beside each exploratory claim.

## Check before you register

- [ ] The freeze was registered before the confirmation data was opened.
- [ ] The freeze names the candidate, the data, the procedure, the analysis and the decision rule.
- [ ] The confirmation ran once; every number is recorded.
- [ ] `arf check claim-audit audit.md` says "Valid".
- [ ] Every claim of the final text is in the audit, with a status that matches its wording.
- [ ] A result against the hypothesis is reported with the same weight as one for it.
