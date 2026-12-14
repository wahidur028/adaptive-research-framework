# Check references in a manuscript

Use this guide for a saved review, survey, experimental paper or other manuscript. Match the depth of the review to the question and the evidence. Check the full bibliography for a submission. For a targeted revision, recheck the changed entries and the claims that cite them.

## Contents

- Start from the exact draft
- Review three questions
- Optional FastTrack lookup
- Check the handoff

## Start from the exact draft

In the study, select **Reports and downloads → Check references → Start check**. An author-side team can also run `arf references check` from the study folder for the registered Markdown manuscript. To work on a draft before registration, pass its path and, if necessary, `--bibliography FILE.bib`. Use `arf references status` to find the saved report and see if it covers the current file. Read the report at its printed path. Each check saves a separate file under `outputs/` with the input checksums and the lookup routes.

The check reads bracketed numbers and ranges, explicit bracketed keys, and Pandoc citation keys. For an inline bibliography, use a References, Bibliography or Works Cited heading. A plain entry with a DOI can be looked up. Quoted titles and common IEEE fields support more comparisons. For a linked BibTeX file, use a plain relative path in the Markdown front matter, for example `bibliography: references.bib`. Use a manual citation map for author–year prose and unsupported reference formats. The report marks unparsed links and fields for review.

## Review three questions

1. **Did we find the cited work?** Check every entry, including entries with no citation marker. Compare the draft and returned record side by side. Resolve ambiguity with the official byline, proceedings, registry or standards body. A DOI result covers its registry. Check alternate registries or official records when necessary. A high search relevance score is a lead. Different online and issue years can both be correct. A missing DOI is common for some legitimate sources. Use **unresolved** or **lookup unavailable** until evidence settles the issue.
2. **What does the work support?** For each substantive use, open the paper version and find the exact passage, figure, equation or table. Compare the statement, design, sample, units, denominator and conditions. A source can be real and its use in a sentence wrong. If an abstract is available, use it to identify what to check. Where it settles only part of a claim, record what still needs the full text. Keep key evidence pointers in the existing evidence map. For a synthesis table, confirm that each row's values came from that row's source. For an experimental paper, audit so-called published baselines and methods against those sources, and check the study's own results against its recorded runs.
3. **Does the publication meet the study criteria?** Apply the [literature discovery policy](literature-discovery.md). Check the publication type, version, peer review, venue and applicable rank. Honor the MDPI evidence exclusion. Open any flagged correction or retraction notice on the official record. Check a reported concern through the relevant sources.

The Writing Team reconciles the bibliography with the available evidence and narrows or corrects the claim where needed. The Evidence Verifier independently checks source fidelity and records unresolved material findings. The Contribution Panel receives the current audit and uses the [manuscript review](manuscript-review.md) procedure. Each existing role makes its own judgment.

## Optional FastTrack lookup

The normal route checks Crossref and can try DBLP for unresolved title searches. The **Online lookup options** in **Check references** let the researcher enable FastTrack for that study. An enabled check can ask FastTrack for reference records, search candidates or an abstract excerpt. Only the DOI or selected bibliographic fields go to the connector. The service says it retains submitted reference text for about seven days. A connector outage leaves a fallback route and an explicit lookup status. **Check citation links only** performs local parsing.

Procedure reference: [FastTrack Reference Audit and Literature Connector](https://www.researchfasttrack.com/skill) · [FastTrack privacy policy](https://publish.researchfasttrack.com/privacy/).

## Check the handoff

- [ ] The saved draft and its bibliography match the audit checksums.
- [ ] The report gives unresolved entries and citation locations. Use the saved manuscript for the complete wording of an excerpted line.
- [ ] The evidence map gives the exact source passages for substantive claims, with limits and unresolved checks.
- [ ] The Contribution Panel receives the current report path and the Evidence Verifier's findings.
