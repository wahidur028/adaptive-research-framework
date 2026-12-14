# Manuscript review before submission

Use this guide to review an author's own manuscript or a manuscript they are authorized to have reviewed internally. The [IEEE Author Center](https://journals.ieeeauthorcenter.ieee.org/submit-your-article-for-peer-review/about-the-peer-review-process/) supplies the seven review criteria. Use the target publication's current rules for its specific requirements.

## Contents

- Establish the review scope
- Apply the seven criteria
- Check the claims and evidence
- Set the priority of each finding
- Write the review report
- Check before returning the review

## Establish the review scope

- For a confidential manuscript assigned to the user as an IEEE reviewer, stop before opening or processing the manuscript. Direct the reviewer to IEEE's confidentiality and reviewer AI-use guidance. Apply this guide to authorized author-side preparation. [IEEE reviewer guidance](https://journals.ieeeauthorcenter.ieee.org/submit-your-article-for-peer-review/become-an-ieee-reviewer/)
- For a full manuscript review or a manuscript ticket, cover all seven criteria. For a requested check of one section outside a ticket, cover the affected criteria and state the scope. On a revision, compare the current files with the prior findings and check whether each correction is present and sufficient.
- Read the manuscript before the producer's interpretation. Identify its version, article type and intended reader. Use the confirmed brief or supplied venue profile. Check the named venue's official aims, article types, author instructions and current policies. Record the source and date. If the venue or a required source is unavailable, mark that check **Unspecified / Unverified** and assess what the materials support.
- Use the exact files associated with the task or ticket. Note missing sources, result records, figures or supplements. For a required rendered PDF, use the [manuscript production checks](manuscript-production.md) and inspect the actual pages. A checklist or claim from the Writing Team is an item to verify.

## Apply the seven criteria

| Criterion | What to check |
| --- | --- |
| **Scope** | Match the research question, article type and intended audience to the venue's published scope. Identify material sections that do not serve the question or the publication. |
| **Novelty** | State the claimed new contribution. Compare it with the closest checked work, including relevant prior versions. Explain which differences matter and which require more evidence. Ground any proposed references in their relevance to the paper. |
| **Validity** | Check assumptions, methods and whether the design can answer the question. For experiments, check fair baselines, controls, ablations where relevant, metric choice, data splits and leakage. For reviews, check selection and appraisal methods. Examine the plausible alternative explanations. |
| **Data** | Trace key values and claims across the abstract, body, tables, figures and supplement. Verify definitions, units, denominators and calculations against the source. Check uncertainty, effect size and failure cases as appropriate. Judge whether the interpretation stays within what the evidence can show. |
| **Clarity** | Follow the argument from motivation to conclusion. Check that headings, terms and notation guide the reader. Check figures, diagrams and tables for labels, legibility and consistency with the text. Point to the exact passage or display that needs revision. |
| **Compliance** | Check applicable venue rules for format, length, anonymity, disclosures, ethics, consent and permissions, privacy, licensing, and data or code availability. Use the study record for facts about funding, interests and use of AI. For an IEEE submission with AI-generated content, verify the acknowledgment, the system, the parts of the article affected and the extent of its use under current policy. Treat grammar assistance according to the guidance and the venue's rules. [IEEE submission policies](https://journals.ieeeauthorcenter.ieee.org/become-an-ieee-journal-author/publishing-ethics/guidelines-and-policies/submission-and-peer-review-policies/) |
| **Advancement** | Explain what the checked contribution changes for the field or for practice. Assess the importance of the effect, insight, synthesis or method in its actual setting. Identify which open questions materially limit the takeaway. |

For a full review, give one strong, plausible **Reviewer #2 question** for each of Novelty, Validity and Data. Use the questions to test the argument. Explain which checked evidence answers each one and what remains open. Record a finding when a question reveals a specific gap or defect. Keep critique fair, direct and specific. [IEEE review and revision guidance](https://journals.ieeeauthorcenter.ieee.org/submit-your-article-for-peer-review/become-an-ieee-reviewer/)

## Check the claims and evidence

Read each headline claim in the title, abstract, introduction and conclusion. Identify the supporting result, source passage, proof or source record. Record its exact location and check whether the conclusion matches the evidence and its uncertainty. Quote a short passage or paraphrase the relevant statement. Mark missing or ambiguous evidence **Unspecified / Unverified**. Report a contradiction when the files establish one.

- **Literature review or survey.** Check search sources and dates, eligibility, screening, extraction and reading depth. Keep candidate records and included studies distinct. Check whether the synthesis compares commensurate outcomes and gives a useful insight. Tie gaps to the literature actually examined. Verify claims of broad coverage against the search record.
- **Experimental paper.** Check key estimates against the current protocol, result files and applicable recorded runs. Check the frozen analysis where required. Distinguish primary, exploratory and pilot findings. Check the unit of analysis, measurement, uncertainty, exclusions and scope of generalization. Use `arf stats FILE` when it matches the recorded analysis. Check that important negative and inconclusive outcomes appear in the text.
- **Other research designs.** Check proof assumptions and derivations or the source record as appropriate. For a blueprint, use the existing blueprint review and check that each proposed claim is marked untested or unproved.

Example of a review finding. The abstract claims an improvement, and Table 2 gives a primary interval that spans zero. The approved interpretation requires an interval above zero. In the abstract and conclusion, report the estimate and interval and describe the result as inconclusive. Close the finding when both passages agree with Table 2 and the claim audit.

## Set the priority of each finding

| Priority | ARF severity | When to use it |
| --- | --- | --- |
| P0 | `critical` | A verified defect defeats a core claim or a confirmed requirement prevents submission until addressed. |
| P1 | `major` | A material issue with evidence, method, argument or a required check needs a substantive repair. |
| P2 | `minor` | A local presentation or reporting issue can be fixed without changing the scientific conclusion. |

Use ARF's existing severity words on a ticket. Open critical and major findings block the stage. For each finding, name the manuscript location, observation, consequence, repair and evidence that would close it. A missing item can be material. Distinguish information absent from the supplied files from an actual contradiction. Use [review procedure](reviewing.md) for recording findings and decisions.

## Write the review report

Use the four numbered headings below in this order for a full review. For a narrow check, give the affected findings and omit a verdict on the whole manuscript.

1. **Executive Verdict & Readiness Summary.** Give one of **Ready for Submission**, **Minor Revisions Needed**, **Major Revisions Needed** or **Review Incomplete**. List up to three grounded strengths and up to three blockers. Explain the scope and any material checks still open. Readiness applies to the requested scope. When no target is known, report technical readiness for the general draft and mark venue-specific readiness unverified.
2. **Criterion-by-Criterion Audit.** Use the seven criteria in the order above. For each, give a qualitative rating, evidence-based assessment, key objection or risk, and the repair when needed. Use **Strong**, **Adequate**, **Needs Work**, **Weak**, or **Unspecified / Unverified**. Mark any inapplicable check as such. Explain the three skeptical questions here. Assess the strongest evidence and the most serious unresolved issues without combining ratings into a score.
3. **Prioritized Action Plan.** List findings in P0 to P2 order. Use the columns **Priority**, **Criterion**, **Target Location**, **Issue**, and **Concrete Fix**. Include the check that would show the fix works in the last column.
4. **Claims vs. Evidence Check.** For each key headline claim, give the manuscript location, exact evidence pointer, current support and any wording change needed. Omit this section only when the material reviewed makes no substantive claim.

Use **Major Revisions Needed** for a critical or major defect the review establishes. Report **Review Incomplete** when missing information prevents a required check and the observed defects require at most minor fixes. Use **Minor Revisions Needed** when local fixes remain after the required checks. Use **Ready for Submission** when those checks are complete and the draft is ready within the agreed scope.

The readiness report serves the researcher. For an ARF ticket, record the findings and the existing gate verdict under the Contribution Panel role. Keep a ticket pending when a material check cannot be completed, unless another verified defect warrants rejection. A general draft can be reviewed to its agreed scope while venue-specific checks remain open. The target publication makes its own editorial decision.

## Check before returning the review

- [ ] I identified the article type, files and scope. I named any required file or check I could not access.
- [ ] I covered all seven criteria for a full manuscript review and checked the headline claims at their sources.
- [ ] Each finding has a location, evidence or missing item, consequence, repair and check for closure.
- [ ] I used `critical`, `major` and `minor` for ARF findings and applied only verified venue rules.
- [ ] For a revision, I verified the changed artifacts before closing any finding.
- [ ] For a ticket, I recorded only my own verdict and left material unverified work pending.
