# Find and screen published work

## Contents

- Start the search when the questions are clear
- Discover in scholarly indexes and venue records
- Verify the publication and its venue
- Synthesize what the evidence supports
- Check the work

## Start the search when the questions are clear

Use the interview to establish the problem, time window, discipline, links to the existing brief, and the questions the evidence needs to answer. Split broad questions into searchable facets such as the method, the baseline, the dataset or population, and a known failure mode. Once the intent and subquestions are clear, perform ordinary read-only literature searches in scope without asking for another approval at each query. Use public query terms. Use the study's approval process for paid access, new programs or services, changes of scope and research runs.

## Discover in scholarly indexes and venue records

- Start with journal and proceedings candidates from `arf literature search "PUBLIC QUERY"`. The command queries Crossref and DBLP by default. Use `--source crossref-journals` or `--source crossref-proceedings` to focus a query. Use `--venue` with a verified venue name to target an outlet. Different wording, dates and sources test different coverage. Save the query, provider, date, screened count and unavailable sources. A bounded search result is a discovery list.
- Follow promising leads to the publisher or the venue's official proceedings. Search the closest A* computer-science conferences in the field, relevant Q1 journals, and established specialist journals. For ML, use the official proceedings, OpenReview decisions where applicable, ACL Anthology, or ACM and IEEE records. Use independent indexes available to the discipline when a service fails. Use arXiv to follow early work or locate an author copy, and look for a peer-reviewed version of the same work.
- Keep metadata and evidence distinct. An index record can identify a paper. Open the actual sections that support a pivotal statement. Group preprints and published versions of the same study under one identity. Label an unpublished version `[Preprint]`, and keep its claims exploratory. Check that they are the same work before transferring a finding between versions.

[Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) and [DBLP search API](https://dblp.org/faq/13501473.html)

## Verify the publication and its venue

1. **Apply the publisher exclusion first.** Exclude MDPI-published and MDPI-hosted material from the study evidence, even when indexed elsewhere or hosted in a mirror. Check the authoritative publisher and DOI before opening full text. ARF screens known publisher names, the MDPI DOI prefix, and its publication hosts. Record a count or reason for exclusion and keep their facts and numbers out of the synthesis, including when they are quoted by another paper. If the publisher is unclear, verify it before using the candidate. Preserve old study records.
2. **Check the work and track.** Resolve the DOI or publisher/proceedings URL. Confirm the article type, edition, track, version and review status. A workshop, abstract, editorial, or preprint does not inherit the main conference's rank. Record whether you saw full text, an author version, only an abstract, or a blocked page.
3. **Check rank evidence.** For `A*`, record the exact conference series and applicable ICORE/CORE release, URL and checked edition/track. For `Q1`, record the journal, ISSN where available, ranking provider (JCR or SCImago), subject category, ranking year and URL. If a leading specialist journal has no applicable rank, explain its relevance and verify the journal's peer review and study methods. Use “rank unverified” when a record is unavailable. Rankings prioritize reading. Evidence strength depends on the actual methods and results.
4. **Make the screen reproducible.** For a structured list, `arf literature screen records.json` checks declared publisher, publication and rank fields, using the [screening example](../examples/literature-screen.json). Its output identifies ranked primary candidates, records needing verification and excluded publishers. The tool checks fields and links. Open the cited publication and ranking pages and verify the evidence before inclusion.

[ICORE conference rankings](https://portal.core.edu.au/) · [JCR category quartiles](https://supportcenter.clarivate.com/s/article/Journal-Citation-Reports-Quartile-rankings-and-other-metrics?language=en_US) · [SCImago journal rankings](https://www.scimagojr.com/journalrank.php)

## Synthesize what the evidence supports

Make a table of the closest work by question, core mechanism, data or population, baseline, metric and result, uncertainty, and failure or limitation. Give each material statement a checked source and version plus the section, result, figure, or dataset record. State which settings are comparable. Examine the strongest contrary evidence before stating a gap. If coverage or access remains thin, use a bounded claim about the search and describe a decisive follow-up. A proposed experiment follows the approved resources, methods and confirmation constraints.

## Check the work

- [ ] The search log includes independent discovery routes and identifies the routes that were inaccessible.
- [ ] The sources behind major statements were opened and assessed. Versions, publishing status, review status, rank provenance and access are recorded where applicable.
- [ ] The MDPI exclusion was applied to the evidence and the reported synthesis. Gaps distinguish search limits from what was established in the field.
