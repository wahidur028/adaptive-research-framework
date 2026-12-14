# Mathematical correctness and presentation

Use this guide for equations, definitions, notation changes, and reviewer
complaints that a mathematically valid expression is confusing.

## Separate three judgments

1. **Correctness:** Determine whether the expression follows from the stated
   assumptions. Check domains, quantifiers, units, constraints, and edge cases.
2. **Procedure:** Determine whether it describes the supplied algorithm,
   including ordering, ties, truncation, and stopping rules. Do not claim
   implementation fidelity without inspecting the relevant implementation.
3. **Readability:** Determine whether the notation clarifies the operation at
   this point in the manuscript. A valid expression can still be too abstract.

Give the judgment first. Do not invent an error to agree with a reviewer.
Explain the specific source of confusion and give one recommended alternative.

## Record the mathematical objects

Identify each symbol's meaning and type: scalar, set, ordered sequence,
function, score, probability, or family of optimizing objects. Check nearby
definitions and downstream uses before changing a symbol or its type.

In particular:

- A set does not encode the order in which evidence is presented.
- An argmax usually denotes the set of maximizing objects; membership may be
  correct when the selected object is one maximizing set.
- An exact cardinality constraint differs from an upper bound. If scores may
  be negative, the upper-bound version can select fewer items.
- Ties can leave several optima. Prose may specify a deterministic tie rule;
  the optimization characterization need not encode that rule itself.
- Maximizing a sum of fixed individual scores does not establish joint
  reasoning quality, coverage of required evidence, or causal relevance.

Do not add statistical independence assumptions to an algebraic claim unless
the argument actually requires them.

## Simplify without changing the method

For ordinary ranking, consider defining an ordered list of candidates and
then selecting its first allowed number of elements. Specify sorting direction
and tie-breaking. Preserve the selected object as a set if later equations
use set union, difference, or membership.

Keep the maximum budget distinct from the actual count available for a query.
Account for an empty pool or a pool smaller than the budget when these are in
scope. Preserve the original treatment of duplicate candidate identities.

Use the shortest argument that resolves the issue. For a sum of fixed scores
at fixed cardinality, replacing a selected lower-scoring item with an
unselected higher-scoring item explains why the top items maximize the sum.
A simulation is not needed to justify that elementary equivalence.

Keep equation labels and macros unless the user asks to change them. If a new
definition changes later notation or removes a referenced equation, identify
the actual dependent edits. Do not silently impose a global notation rewrite.

## Explain assumptions at the right location

State each necessary assumption where its scope is clear. Do not repeat the
same assumption in every sentence of a paragraph. If simplifying an equation
removes a condition that matters, restore it in the adjacent definition.

Distinguish a mathematical characterization from an algorithmic novelty claim.
Do not present a routine top-k operation as a new optimization contribution.
When the evidence is incomplete, preserve the supplied formula and identify
the precise missing definition rather than guessing.
