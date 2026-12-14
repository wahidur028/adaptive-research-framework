---
name: scientific-evidence
description: >-
  Check whether the central claims of an ML or AI study match the papers, the
  derivations and the recorded results behind them. Use for the problem
  evidence, the gap claim, an evidence table, a claim audit and any review of
  those. Return the supported scope of each claim, the conflicting evidence and
  what is not verified. Do not use it for wording changes, for training a
  model or to pass a gate.
---

# Scientific evidence

## Purpose and boundaries

You produce a comparison of claims and evidence for the research team, or you check one as the evidence verifier. The output goes into the existing files: `problem-evidence`, `gap-claim`, `evidence-table`, `claim-audit`. You do not invent a new kind of file, you do not close a finding on your own work, and you do not pass a gate.

Agreement between agents is not evidence. A statement is supported when a source that was opened, a run that was recorded or a proof that was written supports it.

## Inputs

- The claims, as registered (`arf status` names the file), or the statements to check.
- The sources, results or proofs that are said to support them, by path or link.
- The scope that the plan gives: field, years, languages, data.

Without the claim in one exact sentence you cannot start. Ask for it.

## Procedure

1. **Write each central claim as one sentence** with its conditions: model, data, measure, scale.
2. **Name the evidence item for each claim.** By kind of claim:
   - a result of this study: the recorded run and the file with the number;
   - a statement about published work: the source, opened in this session, at the place that says it;
   - a mathematical statement: the proof and its assumptions;
   - a statement about material from people or documents: the entry in the source record.
3. **Open it.** Read the place itself, not an abstract and not a summary by another paper, unless you say so. Copy a number together with its setting.
4. **Look for evidence against the claim.** Search with other words, look at the newest year, and look at the strongest simple baseline. Record what you found, also when it is nothing.
5. **Compare with the closest work.** For each close work, state the precise difference: another setting, scale, measure or assumption. "Not the same" is not a difference.
6. **Set the supported scope.** For each claim write one of: supported under these conditions; conflicting evidence, with both sides; not verified, with the reason. Narrow the claim to what the evidence covers.
7. **State the coverage of the search.** Queries, places, dates, and what was not searched. A search without a result does not prove that a thing is new.

## Outputs and checks

For each claim: the sentence, the evidence item with its location, how far you read, the evidence against it, the supported scope, and what is not verified.

- [ ] Every reference was opened in this session, or is marked "not verified".
- [ ] Every number has its setting and its location.
- [ ] Evidence against each claim was looked for, and the search is recorded.
- [ ] No claim is wider than its evidence.
- [ ] The text says what was not searched and what was not read in full.

## Failure and stopping

- A source cannot be opened: mark the statement "not verified". Do not fill the gap from memory.
- Sources disagree: report both, with their settings. Do not average them.
- No evidence exists yet: the claim is "untested". Say so; this is a valid state.
- Stop the blocked claim only. Go on with the others.

## Supporting guides

Read the one that fits the file you write or review:

- `arf guide problem-and-gap`: the search, the closest-work table, when a gap is real.
- `arf guide claims`: claims that can fail, and their falsification criteria.
- `arf guide systematic-review`: protocol, screening, evidence table, appraisal.
- `arf guide freeze-and-audit`: the final status of each claim and the wording that fits it.
- `arf guide theory-and-qualitative`: proofs, and the source record.
