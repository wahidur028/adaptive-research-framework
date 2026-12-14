# Problem and gap (stage 1)

Use this when you write `problem-evidence` and `gap-claim`. Templates: `arf template problem-evidence`, `arf template gap-claim`. Example: `arf example gap-claim`.

## Contents

- What the two files must show
- How to search
- The closest-work table
- When a gap is real
- Common faults that the evidence verifier will find
- Check before you register

## What the two files must show

`problem-evidence` answers: is this problem real, for whom, and how is it handled today? `gap-claim` answers: what exactly is missing in the published work, and how do we know?

Both rest on sources that you opened in this session. A source that you remember but did not open is marked "not verified" and cannot carry a statement.

## How to search

Search in rounds. Write each round down as you go; the record of the search goes into the file.

1. **Name the problem in three ways.** The words of the researcher, the words of the field, and the words of a neighbouring field. A method is often known under another name in another community.
2. **Search each wording** through the relevant scholarly indexes and official venues. Use [published-work discovery](literature-discovery.md) for the search route, publication checks, ranking evidence, and publisher exclusion. Record the query, date, screened count, and inaccessible routes.
3. **Follow citations in both directions** from the two or three closest papers: what they cite, and who cites them. The closest work is more often found this way than by keywords.
4. **Look for the plain solution.** Search for a strong simple baseline, a library function, a benchmark leaderboard, a survey. A problem that a well-tuned baseline already solves is no gap.
5. **Look at the newest work last.** Sort by date for the last twelve months. Preprints count as prior work.
6. **Stop** when a new round brings no new close paper. Write that down as well.

For skills that do part of this: `arf skills find literature`, `arf skills find paper lookup`, `arf skills find citation`.

## The closest-work table

List the five to ten closest works. For each one give: the reference with a link you opened, what it does, on what data, the result it reports, and the precise difference from this study. "Not the same" is not a difference. A difference is a named thing: another setting, another scale, another measure, a missing ablation, an assumption that does not hold here.

Say for each row how far you read: full text, or abstract only. A claim about what a paper does not do needs the full text.

## When a gap is real

A gap claim has three parts, and each needs its own evidence.

| Part | Question | Evidence |
|---|---|---|
| Absence | Has nobody done this? | The search record and the closest-work table |
| Relevance | Does it matter that it is missing? | The problem evidence: who needs it and what goes wrong today |
| Reach | Can this study close it with the resources in the brief? | `arf machine`, the budget, the data that exists |

State the gap narrowly. "No work evaluates X on Y under Z" can be checked. "X is under-explored" cannot.

State what would show that the gap is not real: a paper that does X on Y under Z. If a reviewer finds one, the gap claim falls and the study changes. That is a good outcome of stage 1.

## Common faults that the evidence verifier will find

- One search with no result, presented as "no prior work".
- A reference that does not exist, or exists and does not say what the text says.
- The closest work is missing because it uses other words.
- The newest year is missing.
- A survey is cited for a detail it does not contain.
- A benchmark number is copied without the setting it was measured in.
- The gap is the absence of the proposed method itself. Every new method has that gap; it says nothing.

## Check before you register

- [ ] Every reference was opened in this session, or is marked "not verified".
- [ ] The search record names queries, places, dates and counts.
- [ ] The closest-work table has a precise difference in every row.
- [ ] The simplest existing solution is on the list.
- [ ] The gap is one sentence that a single paper could refute.
- [ ] The file says what was not searched.
