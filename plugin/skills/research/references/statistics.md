# Statistics for ML experiments

Use this when you plan the analysis (stage 3), report results (stage 5) and confirm (stage 6). The kernel has a calculator: `arf stats FILE`. Use it. Do not work out means, intervals or p-values in your head.

## Contents

- The calculator
- What to report for every number
- How many runs
- Paired or not
- Comparing several methods
- Reading the output
- Per-item data: when the test set is the sample
- What not to do
- Check before you register

## The calculator

Write the numbers of the runs into a JSON file and run `arf stats numbers.json`.

```json
{"metric": "exact match", "higher_is_better": true, "paired": true, "baseline": "bm25",
 "runs": {"bm25": [0.61, 0.63, 0.60, 0.62, 0.61],
          "dense": [0.66, 0.65, 0.67, 0.64, 0.66]}}
```

- `runs`: one number for each run of each method. With `"paired": true`, position i in every list is the same seed and split.
- It prints, for each method, the number of runs, the mean, the standard deviation and a 95% bootstrap interval. For each method against the baseline it prints the difference, its interval, and a permutation test.
- The same input and algorithm give the same output. Add `--json` to get the numbers for a table. The default `legacy-v1` preserves existing resampling. Use `--algorithm stable-v2` with an explicit baseline to get the same result when method keys are reordered. Record the algorithm and the input file with the output.
- It only does arithmetic. The numbers must come from recorded runs (`arf job result`) to count as results.

## What to report for every number

A result in a table is: the mean, a measure of spread, and the number of runs. "0.66" alone is not a result. "0.656 ± 0.011 (sd, 5 seeds)" is. Say whether ± means standard deviation, standard error or an interval; papers mix these up and readers cannot tell.

For a comparison, report the **difference** and its **interval**. The difference is what the claim is about. Two overlapping intervals do not show "no difference", and two separate ones are a stricter test than needed; the interval of the difference is the right thing to read.

## How many runs

- Fewer than 3: no spread can be estimated. The calculator gives no interval and no test.
- 3 to 4: rough. Enough for a pilot, thin for a claim.
- 5 or more paired runs: the usual minimum for a comparison claim.
- A bootstrap interval from five runs is narrower than it should be more often than its 95% says. Treat it as a rough guide, and say how many runs it rests on.
- The exact test has a floor. With n paired runs the smallest two-sided p-value is 2 / 2^n: 0.25 for 3 runs, 0.125 for 4, 0.0625 for 5, 0.031 for 6. A plan that says "significant at 0.05" needs at least 6 paired runs. The calculator prints a note when a plan cannot reach 0.05.
- If a run is expensive, say so and report the difference with its interval instead of a test. Do not shrink the number of runs silently.

## Paired or not

Pair whenever you can: the same seeds, the same splits, the same test items for every method. The paired analysis removes the variation that both methods share and sees smaller differences. Use `"paired": false` only when the runs really are unrelated, for example numbers copied from two separate papers.

## Comparing several methods

Each extra comparison is another chance for a difference to appear by luck. When several methods are compared with one baseline, the calculator prints Holm-corrected p-values; use those. Name the primary comparison in the protocol before the runs. Everything else is secondary and is reported as such.

## Reading the output

- If the claim is an improvement beyond a practical margin, predeclare an appropriate bound on the effect in the benefit direction. The bound must exceed the margin for that claim. A point estimate beyond the margin and an interval that only excludes zero establish different things.
- The interval **includes 0**: no difference was shown. This is "inconclusive", not "the methods are equal".
- The interval excludes 0 but the difference is **below the margin**: a real difference that is too small to matter for the use. Report it as that.
- A p-value describes how extreme the statistic is under the null and the test assumptions. Check exchangeability for permutation tests and the pairing or grouping used. Report the effect, interval and limits separately.

## Per-item data: when the test set is the sample

Run-to-run noise is one source of uncertainty. The test set is another: a different sample of test items would give a different score. For a small test set (a few hundred items) this is often the larger one.

- Give per-item scores to the calculator as paired data, one list per method, the same items in the same order. The interval then describes uncertainty over items.
- As a rule of thumb, an accuracy near 0.7 on 500 items has a 95% interval of about ±0.04. A gain of one point cannot be seen on such a test set.
- State which uncertainty an interval describes: over seeds, over items, or both.

## What not to do

- Report the best run of several. Report all runs.
- Choose the checkpoint, the threshold or the prompt on the test set.
- Add runs until the test turns significant. Fix the number in the protocol.
- Drop a run because it is bad. Drop a run only for a recorded fault, such as a crash, and say so.
- Call an interval that includes 0 "a trend".
- Compare with a published number that was measured under another setting, without saying so.
- Report a p-value without the difference and its interval.

## Check before you register

- [ ] Every number has a mean, a spread, and the number of runs.
- [ ] Every comparison gives the difference and its interval, from `arf stats`.
- [ ] What is paired is stated, and the pairing is real.
- [ ] The primary comparison was named before the runs.
- [ ] Several comparisons use the corrected p-values.
- [ ] All runs are reported, with the reason for any that was dropped.
- [ ] The text says "no difference was shown" where the interval includes 0.
