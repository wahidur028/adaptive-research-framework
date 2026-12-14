# Worked examples: mathematical clarity

Use this file when mathematical writing is called confusing or when a simpler
definition is proposed. The examples concern the supplied selection procedure;
they do not verify implementation code or establish another method's behavior.

## 1. Distinguish a correct characterization from a clear procedure

**Context and intent.** A finite candidate pool has fixed real-valued scores
\(\rho(q,d)\). The procedure ranks passages by descending score, breaks ties
using original pool order, and retains exactly
\(m_q=\min\{m,|\Pool(q)|\}\) passages, with nonnegative integer \(m\).
The author asks whether this expression is wrong:

```latex
\E_0(q) \in
\operatorname*{arg\,max}_{\E\subseteq\Pool(q),\;|\E|=m_q}
\sum_{d\in\E}\rho(q,d).
```

**Flawed response.** Declare it incorrect because tie-breaking is absent from
the objective, replace `\in` with `=`, or claim that the pipeline must search
all subsets to implement it.

**Better decision.** The expression is correct under the stated conditions.
Selecting the highest scores maximizes their sum at the fixed cardinality.
If a selected passage scored below an omitted passage, exchanging them would
increase the objective. Boundary ties can produce several maximizing sets;
the prose specifies which set the implementation chooses. The expression
characterizes the output, not the search procedure.

For a Methods section that needs a direct procedural definition, use:

```latex
For each question, let $m_q=\min\{m,|\Pool(q)|\}$.
We rank candidate passages by descending score $\rho(q,d)$.
We use their original pool order to break ties.
Let $d_{(i)}$ denote the passage at rank $i$.
The initial evidence set is
\begin{equation}\label{eq:select}
\E_0(q)=\{d_{(i)}:1\le i\le m_q\}.
\end{equation}
```

Preserve the existing equation label. Check whether later arguments rely on
the optimization characterization before replacing it. No statistical
independence assumption is required for this fixed-score equivalence.

**Transferable rule.** Assess correctness, implementation fidelity, and
readability separately. A reviewer finding an equation confusing does not
establish a mathematical error.

## 2. Preserve constraints, object types, and function scope

**Context and intent.** The author wants the notation simplified. Later
sections use set difference and union on the selected evidence. The same
text--passage scorer also accepts evidence-conditioned text during repair.

**Flawed response.** Replace the selected set with an ordered tuple, weaken
`|\E|=m_q` to `|\E|\le m_q`, or redefine the scorer globally as accepting only
the original question.

**Better decision.** Keep the selected evidence as a set. If downstream reader
order matters and is documented, specify that order separately or introduce
a distinct sequence without changing existing set operations. Keep exact
cardinality: allowing fewer passages changes the optimization when scores
can be negative. For example, at a required size of one and scores \(-1,-2\),
the exact-size optimum selects the score \(-1\); an at-most-one constraint
instead permits the empty set with sum zero.

Describe the initial call as scoring candidates against the question alone.
Do not restrict the function's global input domain if repair uses a question
plus an evidence digest. If that contract is unclear, flag it rather than
inventing a new function definition.

**Transferable rule.** A notation change must preserve constraints, types,
ordering semantics, and downstream uses. Simpler typography is not sufficient.
