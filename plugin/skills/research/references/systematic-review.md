# Review studies

Use this for a `review` study: the `protocol` (stage 3), the `evidence-table` (stage 4), the `results` (stage 5) and the `claim-audit` (stage 6). Templates: `arf template protocol`, `arf template evidence-table`.

## Contents

- What makes a review a study
- The protocol
- Search
- Screening
- The evidence table
- Appraising a source
- Synthesis
- Reviews of ML results: special care
- Check before you register

## What makes a review a study

A review is research when another person could repeat it and reach the same set of sources and the same conclusions. That needs rules fixed before the reading: what is searched, what is included, how each source is judged, and how strong the evidence must be for each kind of statement. The protocol holds these rules. A reading list with opinions is not a review.

## The protocol

Fix, before reading for answers:

- **The questions.** One to four, each answerable from published evidence. For a comparison, name what is compared, on what, and by which measure.
- **Where you search.** Choose independent indexes and the relevant venue collections using [published-work discovery](literature-discovery.md). Follow citations from the key papers and record access limits and publisher exclusions.
- **The search strings**, one for each index, and the date range.
- **Inclusion and exclusion rules.** Language, years, kind of publication, whether preprints count, the minimum a source must report to be usable.
- **The appraisal form**: the questions asked of every source (see below).
- **The evidence rule**: how many sources of what quality a statement needs, and what you write when they disagree.
- **What is extracted** from each source: the columns of the evidence table.

In a review protocol each `## E01` block is one review question with its Verifies, Setup (the sources and search), Procedure (screening and extraction), Metrics (what is extracted), Expected outcome (a direction) and Baselines (the existing reviews that this one is compared with).

## Search

Run each search string, and record the index, the string, the date and the number of results. Save the result lists. Then chase citations forward and backward from the included papers and record how many more that found. If the search is narrowed afterwards, record the change and the reason as a change to the protocol.

## Screening

Screen in two steps, by the written rules: first title and abstract, then full text. Count at each step: found, duplicates removed, excluded by title and abstract, excluded at full text with the reason for each, included. Report these counts as a flow in the results. Keep the list of excluded sources and their reasons. When a rule turns out to be unclear, fix the rule, record the change, and apply it to all sources again.

## The evidence table

One row for each included source. The usual columns for ML work:

| Column | Content |
|---|---|
| Source | Reference and the link you opened |
| Read | Full text, or abstract only |
| Question | Which review question the row serves |
| Setting | Task, data and version, model, scale |
| Comparison | What was compared with what |
| Result | The number, with its spread and number of runs if reported |
| Quality | The answers of the appraisal form |
| Notes | Limits, conflicts of interest, what is missing |

Copy numbers with their setting. Never fill a cell from memory or from another paper's summary of the source. A cell that the source does not report is "not reported".

## Appraising a source

Ask the same questions of every source and write the answers into the table:

1. Is the baseline strong and tuned with the same care?
2. Are there repeated runs, and is the spread reported?
3. Is the test data separate from tuning? Could the model have seen it?
4. Are code and data available? Was the result reproduced by anyone else?
5. Was it peer reviewed, and where?
6. Do the authors have a stake in the result, for example their own product?

## Synthesis

Group the rows by question and by setting. For each statement say how many sources support it, of what quality, under which conditions, and which disagree. Where sources disagree, look for the reason in the setting before averaging. Do not pool numbers that were measured on different data or with different measures. Say where there is no evidence; "nobody has measured this" is a finding of a review.

## Reviews of ML results: special care

- Numbers on one benchmark across papers often differ in preprocessing, splits and metric variants. State the differences or do not compare.
- Later papers report earlier methods as baselines, often with less tuning. Prefer the number from the paper that introduced a method, and note both.
- Preprints change. Record the version and date.
- A leaderboard is a source like any other: record its date.
- Never cite a paper for something it does not say. The evidence verifier opens the sources.

## Check before you register

- [ ] The protocol was registered before the reading, with questions, search strings, rules and the appraisal form.
- [ ] Every search is recorded with string, index, date and count.
- [ ] The screening counts add up, and exclusions have reasons.
- [ ] Every row of the table has a link that was opened, and says how far it was read.
- [ ] Every statement of the synthesis names its rows.
- [ ] Disagreement and missing evidence are reported.
