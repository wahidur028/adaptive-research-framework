# Writing the paper and the report (last stage)

Use this for the `manuscript` and `report` artifacts. Follow [manuscript production](manuscript-production.md) for the full writing and publication workflow. Check `arf skills list --phase write` when a method or venue calls for a specialist reference.

## Contents

- Write from the record
- The claims and evidence map
- Choose the article form
- Tables and figures
- Words that match the evidence
- References
- Limits and the statements at the end
- The project report
- Check before you register

## Write from the record

Read the confirmed brief, applicable protocol, latest claim audit and the evidence needed for the work order. For a review this includes the evidence table, search and selection record and the relevant passages of the sources. For a completed experiment this includes the actual methods and the checked run and result files. Base each substantive claim on the relevant evidence and carry the audit status into its scientific wording.

## The claims and evidence map

Start with a working table. Save it as a supporting file under `outputs/` and link its exact path in the handoff to the Contribution Panel. Put internal decisions and findings in the project report. Include a reader-facing supplement only where it helps interpret or reproduce the work.

| Claim | Status in the audit | Where in the paper | Evidence: file and place | Runs behind it |
|---|---|---|---|---|
| C01 | supported | Abstract, results, table 2 | `docs/confirmation-result.md`, table 1 | J7 to J16 |

Record for a review the evidence row, version and page, figure or table. For original empirical results include the recorded run IDs and the applicable result artifacts. If evidence is missing, obtain it through the existing workflow or narrow the claim to the supported scope before delivery.

## Choose the article form

- For a survey or review, use `arf template manuscript --review`. Choose the label and reporting practice that fit the approved question and the methods actually completed.
- For a completed experiment, use `arf template manuscript`. Preserve the recorded difference between planned, executed and exploratory analyses.
- For a named venue, apply its official article format and section requirements. For a theory or qualitative study, adapt the text and evidence to the proof or source record, following the approved design.
- For a blocked study or internal handoff, use `arf template report` and record which work remains open. A local edit follows the existing manuscript's form.

## Tables and figures

- Link the source for each table, figure and graph. For empirical visuals, use the saved analysis and figure-generation script when available, and record its inputs. In a literature comparison, identify the source and study settings for each row.
- Report the summary, unit, denominator, uncertainty and sample or run count when applicable. Define what ± means. Establish any claimed ranking with the appropriate comparison.
- Axes have labels and units. Error bars are explained in the caption. A figure can be read without the text.
- Choose axes and ranges that make the comparison interpretable and disclose breaks or transformed scales.
- For plots, consult `arf skills find matplotlib` or `arf skills find scientific visualization` if needed.

## Words that match the evidence

| Status | Words that fit | Words that do not |
|---|---|---|
| supported | State the result with its direction, conditions and applicable uncertainty | "always", "significantly" without a test, "state of the art" without the comparison |
| inconclusive | "the estimate is imprecise", "the reviewed evidence leaves the question unresolved" | "equivalent", "on par", or a claim of no effect |
| refuted | Describe the failed claim and the observed result with its scope and uncertainty | Omitting the outcome or claiming a stronger null than the evidence supports |
| exploratory | "we observe", "this suggests", with "exploratory" stated | "we show", "we demonstrate" |
| untested | "we propose", "we expect" | any statement of result |

Give material negative and inconclusive findings space in the abstract and main results.

## References

Verify authors, full title, year, publication venue and DOI or stable link against the official publication record where available. Verify the cited version and the passage supporting the sentence. Label preprints and limited access accurately. Apply the study's source eligibility rules. Resolve citation keys in both directions and use the venue's style. Track unverified items in the working notes and report omissions that affect the argument. `arf skills find citation` can help.

## Limits and the statements at the end

Explain which conclusions could change because of the search or study design, evidence quality, generalizability or measurement choices. Use the current venue rules and confirmed author information for funding, acknowledgments, contributions, competing interests, ethics, data and code availability and AI use. Record unresolved author decisions in the handoff.

## The project report

`report` is for the researcher and for anyone who audits the study. It is not the paper. It holds: the plan as confirmed, what was done at each stage, each review and its findings and how they were closed, every change request and decision, the budget used, the Exposure Score, each claim with its final status, what could not be verified, and the limits of the framework's own protection as `arf report` states them. Copy these from `arf report`; do not paraphrase a gate or a verdict.

## Check before you register

- [ ] The claims and evidence map covers every substantive result and is available to the reviewer.
- [ ] Quantities match their evidence, denominators, scope and definitions.
- [ ] The wording of each claim fits its status in the audit.
- [ ] Each reference and relevant source passage was verified, and all citation keys resolve.
- [ ] Negative and inconclusive results are in the main text.
- [ ] The limits section names the conditions that were not tested.
- [ ] The reproducibility statement is written from the record.

For a study with linked evidence, verify every claimed support or refutation against the registered claim audit, its run IDs and evidence artifacts. If the expected evidence is missing or the reported units, denominator or metric changed, return the claim to the verifier before wording it as a result. State the report format, venue or template the researcher selected in the work order.

## Venue profile and PDF production

Use [Manuscript production and PDF review](manuscript-production.md) with the Writing Team and Contribution Panel. It covers the official venue template, published examples, article structure, saved proof checks, and review of the exact final file. `arf guide manuscript-production` prints the same procedure. Use the Research Framework layout for an internal proof and verify the target venue’s own template for submission.
