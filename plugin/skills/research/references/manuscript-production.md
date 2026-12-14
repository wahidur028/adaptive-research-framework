# Manuscript production and PDF review

Use the relevant parts for a manuscript, revision or PDF. Start with the confirmed brief, the current evidence and the researcher's format choices. Keep a local revision focused on the passage and affected evidence. Use a progress report when a planned experiment is unfinished, or write a clearly labeled pilot or protocol article if the recorded work supports that form and the researcher requests it.

## Contents

- Prepare the venue profile
- Plan the manuscript
- Write a review
- Write an experimental paper
- Revise the whole paper
- Produce and inspect the exact deliverable
- Return or block
- Checklist

## Prepare the venue profile

For a named submission, confirm the exact article type and use the [venue profile form](../assets/venue-profile.md). Check the current official template, section and length rules, reference style, anonymization and declarations. Use the [published papers guide](publication-model-papers.md) to inspect the relevant sections of a comparable article. Apply its editorial technique to the current study's evidence. For a general article, use the recorded choice of a venue-neutral format. For a revision, follow the document's existing conventions.

## Plan the manuscript

Identify the reader, the question and the strongest warranted contribution in one sentence. Draft a descriptive title and, when useful, a second that emphasizes the method or population. Choose wording that fits the evidence scope and article type. Use source counts in the title only when they clearly describe included material and matter to the reader. Revisit the title after writing.

Outline from the current evidence. Use [the claims and evidence map](paper-writing.md#the-claims-and-evidence-map) to track the anchor for each result. Choose the following path for the requested paper and adapt section names and order to the discipline and venue. The [worked choices](../examples/publication-paths.md) show when to use a shorter path.

## Write a review

Start with `arf template manuscript --review` for a general-format article. Use the scope and methods actually carried out to choose the label. A focused narrative review can make a bounded synthesis. Use the [systematic review guide](systematic-review.md) for protocol-led reporting. Use [PRISMA-ScR](https://www.prisma-statement.org/scoping) for applicable scoping reviews or [PRISMA 2020](https://www.prisma-statement.org/prisma-2020) for applicable systematic reviews, with the design- and venue-appropriate extensions. If a planned search or selection is incomplete, report the extent reached and what remains.

1. **Introduction and question.** Define the phenomenon and scope. Explain why a synthesis is needed, what the closest reviews cover and what this article adds. Use verified citations.
2. **Search and selection.** Give the sources, dates, queries or a supplement, eligibility criteria, screening, extraction and appraisal as applicable. Distinguish records found, records screened, included sources and the depth of reading. Explain what absences can be interpreted and which parts of the literature the review did not cover.
3. **Thematic synthesis.** Group evidence around review questions, mechanisms or a reasoned taxonomy. Within each theme compare settings, assumptions, measurements, results and limitations. Explain agreement or conflict. Attribute quantities to their sources and compare outcomes where the measures permit it. Label missing evidence and tentative gaps. Absence in the checked set supports a statement about that set.
4. **Discussion and conclusion.** State what the evidence can resolve, what remains uncertain and why that matters. Distinguish limits of the review from limits of the studies. Tie each future question to the synthesis. Close with the bounded answer to the review question.
5. **Abstract.** State the purpose, the scope and method actually used, the main synthesis and its implication or material limit. Use the headings and length required by the venue.

## Write an experimental paper

Start with `arf template manuscript` for a general-format article. Confirm that result claims have checked analyses and current run evidence. Follow the frozen analysis and the applicable confirmation requirements of the study.

1. **Introduction and related work.** State a testable question and the contribution actually evaluated. Compare with the closest published methods and baselines. Define the task, scope and hypothesis where applicable.
2. **Methods and experimental setup.** Explain how the method works and what changed. Document data provenance and splits, eligibility or preprocessing, leakage controls, the fair baseline and tuning procedure, metrics and their direction, sample sizes, runs and seeds, software and model versions, hardware and compute where relevant. Describe planned analyses and any departures that affect interpretation.
3. **Results.** Start with the primary comparison. Give denominators or run counts, effect estimates, units and uncertainty under the approved analysis. Include material null, negative or inconclusive findings. Explain secondary analyses, ablations, failure cases and robustness when performed. Label exploratory and pilot evidence and distinguish it from confirmation.
4. **Discussion and conclusion.** Interpret the result against alternatives and prior work. Explain validity threats and the scope of generalization. End with what was supported under which conditions. Use the actual findings and their uncertainty.
5. **Abstract.** Summarize the question, design, primary comparison and bounded conclusion. Include the principal result and applicable uncertainty in the units used in the paper.

## Revise the whole paper

1. Read the article alone. The title, abstract, introduction and conclusion should express the same question and contribution. Place the main point first in each results paragraph, cite the evidence and explain how it answers the question. Define terms and notation on first use. Use headings that name the scientific content. Put gate IDs, approval history and open decisions in the project report or evidence map.
2. Check the evidence map against the body and every display. A comparison table needs clear denominators, comparable units and sources. A graph or diagram needs legible labels and a caption that explains its purpose. Verify that every display is introduced and interpreted in the text.
3. Verify every citation against the actual version and official bibliographic record when available. Match in-text citations to the reference list both ways. Use confirmed acknowledgment, contribution, funding, disclosure, ethics, data and code details where required. Report missing items in the handoff for the researcher to resolve before submitting. Include only confirmed declarations in the delivered article.

## Produce and inspect the exact deliverable

1. Use the [publication tools and fallbacks](publication-tools.md) for the applicable checks. Check a targeted revision and its dependencies. For a complete or newly rendered PDF, inspect every page at readable zoom. Check for clipped text, broken words, browser print headers, margins, table continuation and units, graph scales, legends, labels, captions, references and final page contents. For a venue submission, compare the final files with the actual template and author rules.
2. Verify each substantive result against its current evidence. Report which sources and rendered pages were checked and the exact PDF checksum when available. State what is still open if there is no final PDF or an output could be inspected only in part.
3. When the study requires contribution review, give the Contribution Panel the current source, evidence map and PDF if supplied. The panel records its own findings and verdict. After a repair, rerun the material checks and any affected approval before delivery.

## Return or block

Return each existing path and its stage/artifact kind, the corresponding clickable study-page download, the checks performed and their outcomes, and any blocked checks with their reason. Export files outside an artifact kind go under `outputs/`. Keep the Research Lead available in the study conversation for questions and revisions. The accepted study controls whether follow-up scientific work needs a new decision.

## Checklist

- [ ] Format and venue reflect the researcher's recorded choice. For a venue submission, the applicable official requirements and sections of the selected example were checked.
- [ ] The title, abstract and conclusion fit the article type, contribution and evidence. A review compares studies by theme. An experimental paper reports the recorded primary comparison, its uncertainty and its limits.
- [ ] Every result and claim links to the evidence of the current study. Open, negative and blocked outcomes retain their status.
- [ ] The citations resolve and the article includes the applicable verified references and confirmed declarations.
- [ ] For a delivered PDF, the source and PDF match and the handoff lists the inspected pages and open checks.
- [ ] Every delivered output exists and has a named download. Open checks have an owner. The Writing Team reports its own checks and the Contribution Panel records its independent review.
