# Optional editing response patterns

Select only the pattern that fits the request. Do not print every field for a simple correction. Bracketed text is instructional scaffolding, not manuscript content. Replace it with supported information or omit the field; never let a placeholder silently become a fact.

## Meaning and necessity

Use this order for “What does this mean, and why do we need it?”

```text
Meaning: [Explain the stated operation or claim in concrete language.]
Purpose here: [Explain what misunderstanding the information prevents.]
Recommendation: [Keep, clarify, shorten, move, or remove, with one reason.]
Suggested wording: [Include only when a replacement is requested or useful.]
```

Separate an unclear label from the procedure it names. Do not infer an exact algorithm from a generic term. If the procedure is unspecified, explain the ambiguity and request only the missing definition needed to resolve it.

## Correctness assessment

```text
[Direct judgment: correct, incorrect, or not determinable from the excerpt.]
[Necessary assumptions or the specific error.]
[Presentation problem, if distinct from correctness.]
[Smallest justified correction or clearer formulation.]
```

For mathematics, distinguish a valid characterization from a complete algorithm. Check whether the expression specifies ties, ordering, cardinality, and object types only when these matter to the question. Do not call valid notation incorrect because a simpler form is available. Show a short derivation or counterexample when it settles the issue.

## Exact manual patch

```text
Location: [Section or label, plus a unique quoted phrase.]
Replace:
[Exact source text.]
With:
[Complete replacement text.]
Reason: [Specific effect on correctness, interpretation, or readability.]
Related change: [Only an actual dependency, if one exists.]
```

Use an exact quoted anchor when no line number or section label is available. Do not invent locations. For a typo-location question, the location and corrected phrase are sufficient; do not reopen the surrounding review.

## Complete LaTeX replacement

Return one fenced `latex` block containing the entire requested unit. Preserve its sectioning command, labels, established macros, equations, citations, and included environments unless the requested change requires otherwise. Keep supplied content that remains valid. Use no ellipses or “rest unchanged” inside a requested full replacement.

Resolve supported edits in the block. Put a necessary unresolved author query outside it rather than inserting guessed values, citations, or supplement numbers. If the user requests revised text only, omit commentary except a material issue that prevents a defensible revision. Do not claim to have compiled a block unless compilation occurred.

## Concise revision explanation

After the requested text, explain only material decisions:

```text
Changed [specific passage] because [interpretive or structural reason].
Kept [potentially confusing detail] because [necessary distinction].
Check [specific unresolved source fact] before applying [dependent change].
```

Do not report unchanged content or routine style fixes unless the user asks. Do not present optional wording preferences as scientific requirements.

## Continuing a revision sequence

Name the next agreed issue, give its location, and resolve it. Preserve accepted choices and the remaining queue. If a new material issue blocks the current edit, explain the dependency briefly. Do not replace an agreed sequence with another full audit after every “next.”
