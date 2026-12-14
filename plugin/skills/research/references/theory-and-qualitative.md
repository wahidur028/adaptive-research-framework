# Theory studies and qualitative studies

Use the first half for a `theory` study (`protocol`, `proof`, `results`) and the second half for a `qualitative` study (`protocol`, `source-record`, `results`). Templates: `arf template proof`, `arf template source-record`.

## Contents

- Theory: the proof plan
- Theory: writing the proof
- Theory: trying to break it
- Theory in ML papers: special care
- Qualitative: the protocol
- Qualitative: the source record
- Qualitative: interpretation
- Check before you register

## Theory: the proof plan

In a theory protocol each `## E01` block is one proof obligation: Verifies (the claim), Setup (definitions and assumptions), Procedure (the proof strategy and the lemmas it needs), Metrics (what counts as done: a complete proof, a formal check), Expected outcome (holds, or holds under a stronger assumption), Baselines (the nearest known results).

- State every definition and every assumption before the first theorem. An assumption that appears in the middle of a proof is a finding.
- Draw the dependency order: which lemma needs which.
- Name the nearest known results and say exactly how the statement differs: weaker assumptions, a tighter bound, a new setting.

## Theory: writing the proof

- One step, one reason. Name the definition, lemma or known theorem that each step uses.
- Mark every step that is not proved yet with "NOT PROVED". A gap that is marked is honest; a gap that is hidden is a false claim.
- A numerical example, a plot or a simulation is not a proof. It may be reported as support for a conjecture, labelled so.
- Say where each assumption is used. An assumption that is never used should be removed; an assumption that is used and not stated must be added.
- Constants and rates: say what they depend on. "For some constant C" hides the dimension, the horizon or the condition number more often than not.

## Theory: trying to break it

For each statement, try in this order and record what was tried:

1. The edge cases: dimension 1, empty sets, zero, infinity, equality in each inequality.
2. Each assumption removed in turn. If the statement survives, the assumption was not needed; if it fails, you have a counterexample that shows why it is needed.
3. A small numerical search for a counterexample.
4. A symbolic check of the algebra, or a formal proof assistant, where one fits. `arf skills find sympy` may help.

A statement that survived these is reported with the assumptions under which it holds. A statement that did not is reported as a conjecture or is withdrawn.

## Theory in ML papers: special care

Say plainly how far the theory reaches into practice: the assumptions (convexity, bounded gradients, infinite width, independent data) and whether the experiments meet them. A theorem about a simplified model does not prove the behaviour of the real one.

## Qualitative: the protocol

State the tradition (for example thematic analysis, case study, document analysis), the sampling or the corpus boundary, how material is collected, how it is interpreted, how negative cases and rival readings are handled, and the approvals and consent when people take part. Research with people needs the approval that the researcher's institution asks for; the lead asks the researcher about it and records the answer. Without it, no collection starts.

## Qualitative: the source record

One entry for each source or participant record: an id, what it is, where and when it was obtained, its context, what is missing, and any restriction on its use. Quotations carry the id of their source. Never invent a participant, a quotation or a source, and never fill a gap in the material with a guess.

## Qualitative: interpretation

Give each interpretation with the material that supports it, the cases that do not fit, and the other readings that were considered. Mark each statement that rests on a single source. State the position of the analyst and how it may shape the reading. Do not turn material into numbers that it does not hold.

## Check before you register

- [ ] Theory: every definition and assumption is stated before it is used.
- [ ] Theory: every unproved step is marked.
- [ ] Theory: the counterexample search is recorded, with what was tried.
- [ ] Qualitative: approvals and consent are recorded where people are involved.
- [ ] Qualitative: every quotation and statement carries a source id.
- [ ] Qualitative: negative cases and rival readings are in the results.
