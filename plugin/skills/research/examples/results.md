# Results

> INVENTED EXAMPLE. No such study was run. The runs and numbers are made up. It shows the form of a results file, and an honest reading of five runs.

## What was run

| Experiment | Runs | Planned in the protocol | Done | Not done, and why |
|---|---|---|---|---|
| E01 | J4 to J18 | 6 seeds × 3 methods | 5 seeds × 3 methods | Seed 6 was not run: the budget was used up. See "Limits". |

## Results by claim

### C01: The dense retriever gives more correct answers than BM25

| Method | Runs | Mean exact match | Spread (sd) | 95% interval |
|---|---|---|---|---|
| BM25 (baseline) | 5 | 0.614 | 0.011 | 0.606 to 0.624 |
| Dense | 5 | 0.656 | 0.011 | 0.646 to 0.664 |
| No retrieval | 5 | 0.392 | 0.013 | 0.382 to 0.402 |

From `arf stats examples/numbers.json`, paired by seed:

- Dense minus BM25: 0.042, interval 0.026 to 0.058; higher in 5 of 5 pairs. Exact permutation test p = 0.0625, Holm-corrected 0.125.
- No retrieval minus BM25: -0.222, interval -0.228 to -0.216.

Reading for C01: the difference of 4.2 points is above the margin of 2 points and its interval excludes 0. So far the claim is supported in direction and size. The protocol promised six paired runs; with five, the exact test cannot go below 0.0625, so no statement of significance at 0.05 is made. The interval over five seeds is rough.

### C02: The gain comes from better retrieval, not from the reader

Recall at 5 over the 400 test questions: BM25 0.71, dense 0.74. Paired difference over questions: 0.03, interval -0.01 to 0.07. The interval includes 0: no difference in recall was shown. The mechanism claim is undecided.

### C03: Retrieval is needed at all

BM25 is 22.2 points above the reader without retrieval, far above the margin of 5 points. Supported so far.

## Ablations

None were planned for E01.

## Results against the expectation

None. Every run agreed in direction with its `--expect`.

## Exploratory findings

On questions that contain a product number, BM25 was ahead of the dense retriever (not planned, 61 questions, one seed looked at). Exploratory: a pattern to test in a later study.

## Runs that were dropped

None.

## Limits

Five seeds instead of six. One corpus, one reader, English only. The intervals describe variation over seeds, not over questions; with 400 questions the uncertainty over questions is about ±5 points for one method and is smaller for the paired difference.
