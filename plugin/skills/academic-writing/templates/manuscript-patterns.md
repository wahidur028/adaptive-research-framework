# Optional manuscript patterns

Adapt these patterns to the evidence, section role, and page budget. They are drafting aids, not mandatory paragraph structures. Bracketed text marks fields to fill from supplied evidence. Never invent a value, mechanism, comparison, citation, or supplement destination to complete a pattern. Retain the manuscript's established notation and LaTeX macros.

## Method or implementation paragraph

Organize around the procedure and the distinction needed to interpret its results:

```text
[Procedure] uses [input] to [defined action].
[Selection or decision rule] determines [output].
[Relevant limit or exception] applies when [condition].
We provide [implementation details or exact protocol] (Supplement [identifier]).
```

Include a difference between protocols when it changes what a comparison isolates. Move incidental settings only if they remain documented. Explain technical labels through operations, without replacing a precise established term with a broader synonym.

## Metrics and statistical analysis

Define the score and its denominator before interpreting a gain. State reference handling, abstention treatment, aggregation, repeated-execution handling, and uncertainty only as relevant to the study. Avoid repeating definitions already established in the same paragraph.

```text
We report [metrics] over [evaluated population].
[Scoring condition] applies to [specified outcomes].
[Aggregation rule] combines [units].
We estimated [contrast] using [specified uncertainty procedure].
We report [additional analysis details] (Supplement [identifier]).
```

Keep sampling units distinct from repeated executions. Do not insert this whole pattern when the request concerns one sentence.

## Controlled comparison

Lead with the question answered by the comparison, then identify its matching conditions and principal result:

```text
We compared [methods] to assess [specific contribution].
The comparison held [relevant conditions] constant.
[Method] achieved [reported outcome] under this protocol.
Its difference from [comparator] was [reported contrast and relevant uncertainty].
[Material exception or bounded interpretation, if needed.]
```

Use the uncertainty information already supplied; do not manufacture intervals or imply that a control isolates factors it changes. Refer to a table for parallel secondary comparisons when that is clearer than another numerical inventory.

## Accuracy and resource comparison

Define the resource boundary, report the observed trade-off, then explain only mechanisms supported by the evidence:

```text
We measured [resource] over [population or stage].
The measure includes [included work] and excludes [material excluded work].
[Method] achieved [accuracy outcome] with [resource use].
[Comparator] achieved [corresponding outcomes].
We report [resource breakdowns] (Supplement [identifier]).
```

For several comparators, consider a compact table or parallel absolute means. Do not derive exact differences from rounded values when reported contrasts exist. Keep repair-stage, per-question, per-trigger, and per-success quantities clearly identified. Lower reader-token use alone does not establish lower total computation or latency.

## Discussion and conclusion

For Discussion, connect an observation to its implication and remaining uncertainty. Do not repeat the complete Results paragraph or supply an untested causal explanation.

For Conclusion, use only the elements needed to close the paper:

```text
We introduced [contribution] for [defined problem].
[Core mechanism in one concise statement.]
[Principal evidence, with the scope needed to interpret it.]
[Resulting insight or central boundary.]
```

Omit implementation inventories and minor comparisons. Include future work only when a relevant plan is supplied or requested. Use published examples for structure and tone, not as permission to import their novelty or generality claims.

## Supplement pointer

Prefer a specific sentence such as “We report [dataset results and admission outcomes] (Supplement [identifier]).” Replace the bracketed description with the actual content. Use one pointer where it covers the relevant details without making its scope ambiguous.
