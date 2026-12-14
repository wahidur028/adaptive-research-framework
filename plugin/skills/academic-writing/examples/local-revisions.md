# Worked examples: local revisions

Use this file for a sentence-level edit, an explanation of a term, or an
exact-location question. These examples illustrate decisions from a supplied
manuscript conversation. They are not independent verification of its methods.
Load only the example relevant to the current request.

## 1. Shorten a sentence without repeating its assumptions

**Context and intent.** The surrounding paragraph defines token-overlap F1 and
EM, assigns zero to abstentions, and states that each experiment shares scoring
rules and references. E2E scores include all evaluated questions. The author
asks whether this sentence is too long:

> For a repair policy that preserves initially admitted answers, neither
> metric can decrease relative to its initial pipeline under the same scoring
> rules.

**Flawed response.** Split every clause into a separate sentence, repeat the
scoring rules, or replace the statement with “Repair always improves accuracy.”
The first response wastes space; the last changes a non-decrease property into
a strict improvement claim.

**Better response.** With the surrounding assumptions retained:

```latex
If repair preserves initially admitted answers, neither E2E metric
can decrease relative to the initial pipeline.
```

Explain only if needed: the original problem is clause density, not a breach
of a mandatory sentence-length limit. This property concerns the stated
nonnegative metrics on a fixed evaluated population. It does not establish
that new admissions are correct or that the policy has no practical downside.

**Transferable rule.** Read adjacent sentences before shortening a condition.
Keep essential assumptions nearby without repeating them mechanically.

## 2. Explain a technical term without inventing its implementation

**Context and intent.** The author asks what “lexical admission rule” means.
The supplied excerpt names the rule but does not provide its exact tests.

**Flawed response.** “The rule accepts only answers supported by the evidence.”
This changes a text-based check into an entailment or correctness guarantee.
Inventing substring conditions, exception lists, or retry behavior is also
unacceptable when the supplied protocol does not establish them.

**Better response.** Explain the distinction first:

> “Lexical” refers to checks on the answer text. The phrase alone does not
> specify the matching test or establish whether the answer is correct.

Then inspect the supplied rule definition. If it defines normalized matching,
describe that operation and preserve its documented exceptions. If the
definition is unavailable, retain the existing cross-reference and identify
the missing condition instead of writing a fictional procedure.

**Transferable rule.** Replace opaque terminology with verified operations.
A clearer label, such as “answer-acceptance rule,” does not replace a definition.

## 3. Answer an exact-location question locally

**Context and intent.** After accepting the table, the author asks where its
caption typo occurs. The caption contains “reusing initial answers from in
Fig.” and has the label `tab:conditional-expansion`.

**Flawed response.** Rewrite the entire subsection, reopen the table-design
decision, or list unrelated issues.

**Better response.** Identify the caption and replace only:

```latex
reusing initial answers from in Fig.~\ref{fig:main}
```

with:

```latex
reusing initial answers from Fig.~\ref{fig:main}
```

**Transferable rule.** Match the response to the requested edit. An accepted
decision remains accepted unless new evidence reveals a material problem.
