# Worked examples: results and resource claims

The LER values below are historical illustrations supplied in the conversation.
They are not independently verified evidence, universal defaults, or a source
for future manuscript results. Use the current manuscript's records when editing.

## 1. Different executions can produce different valid values

**Context and intent.** An author asks whether 885 and 888 added reader tokens
contradict each other. The supplied study descriptions distinguish these rows:

| Execution set | Policy | E2E macro F1 | Added reader tokens per question |
| --- | --- | ---: | ---: |
| Primary recovery study | LER | 0.6357 | 885 |
| Fresh four-policy study | LER | 0.6332 | 888 |
| Primary recovery study | Whole-pool rereading | 0.6499 | 1,441 |

**Flawed response.** Standardize both LER values, use the fresh LER row as the
same-execution whole-pool comparator, or describe the difference as a changed
denominator without evidence.

**Better response.** Keep the execution distinction explicit where it matters:

```latex
In the four-policy comparison, \LER{} added 888 reader tokens
per question. In the separate primary recovery study, it added
885 tokens, compared with 1{,}441 for whole-pool rereading.
```

A figure that combines studies must distinguish their markers and identify
the appropriate LER comparator. The reported whole-pool gain-retention result
must stay attached to the primary-study scores from which it was calculated.

**Transferable rule.** Pair each number with its study and measurement
definition. Shared questions do not imply shared generated responses.

## 2. A pooled workload is not a fixed passage count

**Context and intent.** Candidate pools contain 10, 10, and 20 passages across
three datasets. Initial selection retains four. The author questions a claim
that LER scores “11 discarded passages per abstention.”

**Flawed response.** Explain that every pool has 15 passages, or infer the
triggered-question average from dataset pool sizes alone.

**Better response.** The respective discarded-candidate counts are 6, 6, and
16 under this configuration. An average over triggered questions is

\[
\bar D_{\mathrm{trigger}}
=\frac{\sum_j n_jD_j}{\sum_j n_j},
\]

where \(n_j\) counts triggered questions and \(D_j\) is the discarded count
for dataset \(j\). The value 11 requires the actual trigger distribution and
scoring behavior. Pool sizes alone do not verify it.

If the detailed average is unnecessary, use the supported distinction:

```latex
\LER{} requires additional passage scoring.
Reader-token counts exclude this computation.
We report scoring costs and timing measurements (Supplement S9).
```

**Transferable rule.** State the denominator and workload boundary. Preserve
the difference between per-question, per-trigger, and per-recovered-answer costs.

## 3. Preserve recorded totals and qualify resource rankings

**Context and intent.** A supplied table independently rounds mean input,
output, and total tokens to 1,341, 935, and 2,277. A separate resource study
reports summed request latency and scoring time from one execution per cohort.

**Flawed response.** Replace the total with 2,276, equate every output token
with hidden reasoning, or conclude that the arm with the lowest token mean is
the cheapest and fastest policy in general.

**Better response.** Retain the recorded total. Request unrounded records only
if a material inconsistency remains. If the records establish a lowest
reader-token mean, name that measure and its specific comparison. Report
scoring separately and preserve the stated timing boundary. Summed request
latency is not end-to-end wall-clock latency.

**Transferable rule.** Do not reconstruct precise totals from rounded displays
or turn one resource measure into a universal efficiency ranking.
