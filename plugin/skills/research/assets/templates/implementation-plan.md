# Implementation plan

Guide: `arf guide reproducibility`.

## Phases

Each phase is small enough to be reviewed by itself, and ends with something that runs.

| Phase | What is built | Done when | Tests | Reviewed by |
|---|---|---|---|---|
| 1 | *Data loading and splits* | | | code-validation |
| 2 | *Evaluation and measures* | | | code-validation |
| 3 | *Baseline through the whole pipeline (baseline check)* | | | code-validation |
| 4 | *The method* | | | code-validation |
| 5 | *Analysis, tables, figures* | | | code-validation |

## Order and reasons

*Why this order. The evaluation and the baseline come before the new method.*

## Tests that must exist before any result is trusted

- *The measure, on hand-made inputs with known answers.*
- *The split: no overlap between train, validation, test and confirmation data.*
- *The whole pipeline on a tiny sample, in under a minute.*

## What will not be built

*And why not.*
