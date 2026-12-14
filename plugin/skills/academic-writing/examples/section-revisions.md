# Worked examples: section structure and page limits

These cases illustrate editorial decisions from supplied manuscript material.
Example findings remain conditional on that material. They are not evidence
for another manuscript and do not prescribe one structure for every article.

## 1. Allocate information before adding another figure

**Context and intent.** A Results subsection already presents accuracy and
resource measurements in several figures. Discussion has a nearly identical
heading. The author requests clearer presentation under a strict page limit.

**Flawed response.** Add another scatterplot and a paragraph that repeats its
values. Rename the Discussion heading with synonyms while retaining the same
content.

**Better decision.** Identify the question answered by each component first.
Keep measured trade-offs in Results. Use Discussion to explain implications,
limitations, and policy choices. Preserve distinct comparisons: conditional
repair versus other repairs is different from conditional repair versus
uniform reading. Merge or remove figures only when they duplicate a question;
do not erase different execution origins or horizontal-axis definitions.

If the author requires the Results heading “Accuracy--Resource Trade-offs,”
retain it. A Discussion heading such as “Implications for Repair Policy
Design” is appropriate only if its content performs that role. Detailed
resource breakdowns can move to the supplement with a direct pointer:

```latex
We report detailed resource and timing measurements (Supplement S9).
```

**Transferable rule.** Edit the allocation of information, not just wording.
A caption explains how to read the figure; it need not repeat the discussion.

## 2. Write a conclusion rather than another results inventory

**Context and intent.** The supplied results distinguish a matched selection
comparison from a common-reader accuracy--cost comparison. An always-on study
is still in progress. The author supplies journal conclusions as style examples.

**Flawed response.** Repeat every result and procedural detail, borrow claims
such as “works with any LLM,” or describe the unfinished experiment as evidence.
Adding future work merely because a sample conclusion contains it also changes
the author's commitments.

**Better response.** A compact conclusion excerpt, when supported, could read:

```latex
We propose \LER{}, a training-free policy that repairs abstentions
by adding evidence from the existing candidate pool.
In the controlled comparison, \LER{} achieved higher $F_1$ than
question-only expansion under the same addition limit and
repair-reader protocol.
Under a common reader protocol, it achieved higher $F_1$ than
uniform Top-6 and Top-8 reading, but used more reader tokens
and calls.
Its repairs depend on relevant evidence being available in
the candidate pool.
```

This is an example of contribution, evidence, and scope, not a mandatory
four-sentence template. Retain other essential conclusions when warranted.

**Transferable rule.** Learn a journal example's rhetorical structure without
importing its novelty, generality, or future-work claims.

## 3. Disclose the selection method without a compulsory warning phrase

**Context and intent.** A 900-question comparison uses a mixture of random
sampling and selection by question ID. The author asks to remove “Sampling
was not fully random.” Supplement S2 describes the method.

**Flawed response.** Insist that this exact warning must appear in the main
text, or delete all disclosure and imply that balanced counts prove randomness.

**Better decision.** Where the main text needs the procedure, write it directly:

```latex
Selection combined random sampling and selection by question ID
(Supplement S2).
```

If the concise study description and supplement reference already make the
scope clear, do not repeat the method solely as a warning. Check any claims
about representativeness before moving detail. Preserve valid comparisons on
the selected questions while limiting broader generalizations.

**Transferable rule.** Preserve scientifically necessary disclosure. The exact
wording and placement are editorial choices, not universal compliance rules.
