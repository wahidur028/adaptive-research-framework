# Evidence, comparisons, and numerical consistency

## Contents

- [Result provenance](#establish-what-each-result-belongs-to)
- [Numbers and statistics](#preserve-numbers-and-statistical-meaning)
- [Resource quantities](#define-resource-quantities-before-interpreting-them)
- [Supported claims](#match-claims-and-explanations-to-the-design)
- [Attribution and artifacts](#preserve-attribution-and-artifact-identity)

Use this guide when editing results, resources, statistical summaries, or
linked claims across studies. Perform an editorial consistency check against
the available evidence. Do not imply that this replaces independent validation.

## Establish what each result belongs to

For each comparison that matters to the edit, identify:

- The study and recorded execution set.
- The population, sample size, shared initial outputs, and intervention.
- The model and protocol, including retries and acceptance rules when relevant.
- The metric, aggregation, unit, denominator, and measurement boundary.
- The uncertainty measure and source location.

Use a small internal evidence map for complex sections. Skip it for simple
punctuation edits. Treat an author-reported calculation as supplied evidence;
reserve "verified" for a calculation or source actually checked.

The same questions do not imply the same generated responses. Reused initial
answers do not imply reused repair responses. Multiple cohorts do not establish
multiple executions on each question. Identify these distinctions at the first
comparison and in a standalone display when needed. Avoid repeating provenance
in every sentence once its scope is clear.

Keep each result with its matched comparator. Do not attach an accuracy value
from one execution set to a cost or recovery count from another. If a mixed
figure is justified, label the sources and show or identify the matched
comparison needed for the claim. Do not draw a pooled ranking or trade-off
frontier that the design cannot support.

## Preserve numbers and statistical meaning

Use supplied unrounded records for new differences, ratios, and percentages
when available. Otherwise retain authoritative reported values and identify
any material uncertainty. Independently rounded components need not sum to a
rounded total. A difference between displayed means need not equal a contrast
computed before rounding. Do not silently "correct" these quantities.

Investigate a discrepancy through source, execution, population, aggregation,
and rounding before changing it. If it remains unresolved, identify the
specific value to check. Never fabricate a reconciliation.

Preserve the estimand, pairing, resampling unit, strata, treatment of repeated
executions, interval level, and comparison family. Keep these distinctions:

- Cohort SD describes dispersion; a paired CI concerns a contrast.
- Question-sampling uncertainty conditional on recorded outputs does not
  measure all model-execution variability.
- An interval containing zero does not establish no difference or equivalence.
- A higher point estimate is not automatically a supported superiority claim.
- Aggregate evidence need not hold within every subgroup or cohort.
- Removing displayed contrasts does not retrospectively change the tested
  family or justify a new multiplicity correction.

Do not repeat all statistical machinery at every result. Retain the decisive
estimate and its uncertainty where necessary for interpretation; locate the
procedure and full contrasts once with a precise reference.

## Define resource quantities before interpreting them

Distinguish input from output, repair-stage from full-policy totals, and per
trigger from per evaluated question. Treat thinking tokens as a component of
output when the logging convention says so, not as another amount to add.
Do not label all generated output as hidden reasoning without evidence.

Keep reader tokens, reader calls, scorer pairs, monetary cost, and elapsed time
separate. Specify whether time is summed request latency, measured policy time,
or end-to-end elapsed time. Preserve included and excluded stages.

A pooled mean of additional scoring pairs is not a fixed candidate count for
every dataset. A ratio of total repair resources to new exact answers includes
resources spent on failed repairs if its numerator includes those attempts.
It describes an aggregate efficiency measure, not the cost of each successful
case or a guaranteed saving for the next question.

## Match claims and explanations to the design

Ask which component changes between arms and which components stay fixed.
A complete-policy gain cannot isolate every component's contribution.
A comparison with uniform expansion does not isolate a conditional trigger
when the selection rule or reader protocol also differs.

Use scoped statements such as "the fewest recorded reader tokens among these
policies." Do not turn token savings into general computational efficiency
when scoring, calls, or timing favor another method. Preserve accuracy losses
and costs that qualify the contribution.

Describe observed retries or passage limits as possible explanations unless
the records support a stronger attribution. Do not infer that output dominates
cost merely from an output-token count; consider the actual comparison and
cost definition. Do not make ongoing experiments into completed evidence.

When a paragraph promises comparison with two controls, make the presentation
parallel or narrow the statement. A table can supply the parallel detail;
the prose does not need to repeat every cell.

## Preserve attribution and artifact identity

Keep citations attached to supported claims after splitting sentences. A
software or model footnote may identify an artifact when venue rules permit;
it does not replace a paper citation supporting a scientific claim.
Do not infer an exact model build, source, or checkpoint from the serving tool.
Preserve identifiers and source versions needed for the stated comparison.
Verify new URLs or bibliographic corrections before calling them verified.
