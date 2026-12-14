# Experiment design (stage 3)

Use this when you write `protocol`, `technical-spec`, `architecture` and `blueprint` in a study that runs experiments. Templates: `arf template protocol`, `arf template technical-spec`. Example: `arf example protocol`. Test the protocol: `arf check protocol protocol.md`.

## Contents

- The order of decisions
- Baselines
- Data and splits
- Leakage: the checks
- Seeds and repeated runs
- Tuning without cheating
- Ablations
- Fitting the plan to the computer
- The fixed analysis
- Check before you register

## The order of decisions

Decide in this order, and write each decision into the protocol before the next one.

1. Which claim does each experiment test? (`Verifies: C01`)
2. Against which baseline, on which data, with which measure?
3. How many runs, and what is paired between the methods?
4. What is tuned, on which data, with what budget for each method?
5. Which analysis decides, and what result means supported, refuted, inconclusive?
6. What does it cost, and does that fit the computer and the budget?

In a brief with `evidence_policy: linked-v1`, state **Split policy**, **Tuning budget**, **Seeds or units**, and **Decision rule** for each experiment. Use stable group IDs for documents, users, or other sampling units shared by related examples. Include chronology when time matters. State which metric and comparison are primary and freeze them before results. A pilot may justify a new reviewed protocol, and its results remain exploratory.

## Baselines

A comparison is only as strong as its baseline.

- Include the **simplest method that could work**, and the **strongest published method** that you can run. If the strongest cannot be run here, say so and report its published number with its setting, marked as not reproduced.
- **Reproduce before you compare.** Run the baseline first and compare with its published number (the `baseline-check` artifact of stage 4). A baseline that lands far below its published number is a bug until shown otherwise.
- **Same care for both sides.** The same tuning budget, the same data, the same preprocessing, the same stopping rule. Write the budget for each method into the protocol.

## Data and splits

- Name each dataset with its version, its source link, its licence and its size. A dataset without a version is not reproducible.
- Three roles, kept apart: **train** (fits the model), **validation** (chooses settings and when to stop), **test** (reports the result, touched once at the end).
- For a small dataset, plan cross-validation or repeated splits, and say how many.
- If the data has groups (the same user, document, patient, source), split by group. Rows of one group on both sides of a split make the test too easy.
- If the data has time, split by time. Train on the past, test on the future.
- Stage 6 confirms on evidence that nothing has seen. Set that data aside now, in the protocol, and name it.

## Leakage: the checks

Write these checks into the validation plan. Each one is cheap and has caught real published errors.

| Check | How |
|---|---|
| Duplicates across splits | Hash the normalised inputs; count overlaps |
| Near duplicates | For text, compare n-gram overlap of test items with the training set |
| Preprocessing fitted on all data | Scalers, vocabularies, feature selection must be fitted on train only |
| Tuning on test | Every choice (settings, checkpoint, prompt, threshold) names the split it was made on |
| Label in the input | Train a trivial model on suspicious fields; a high score means leakage |
| Pretrained model has seen the test set | See `arf guide llm-evaluation` |

## Seeds and repeated runs

- One run is an anecdote. Plan at least **five runs** for each method where a run is cheap; at least three where it is not. Say which sources of randomness vary: initialisation, data order, data split, sampling.
- **Pair the runs.** Run i of every method uses the same seed and the same split. Paired comparisons need far fewer runs to show the same difference.
- With five paired runs, the smallest possible p-value of the exact test is 0.0625. If the protocol promises "p < 0.05", it needs six or more. `arf stats` says this for any plan: see `arf guide statistics`.
- Fix and record every seed. "Random" is not a seed.

## Tuning without cheating

- Tune on validation data only. Name the search space and the number of trials for each method before the search.
- Give the baseline the same number of trials. An untuned baseline against a tuned method is the most common unfair comparison in ML papers.
- Report the settings that were chosen, and how sensitive the result is to them, if the budget allows.

## Ablations

For each mechanism claim, plan one ablation that removes or replaces that one component and keeps everything else. If two components are removed together, the result says nothing about either. Plan the ablations now; an ablation invented after the results is exploratory.

## Fitting the plan to the computer

Run `arf machine` and size the plan to it. Estimate the cost of one run (time, memory, disk), multiply by methods, seeds and settings, and add a third for failures. Write the estimate into the technical spec.

If the full plan does not fit: reduce the scope and keep the rigour. Fewer methods, a smaller model, a subset of data chosen by a stated rule, with five seeds, is a better study than the full scale with one seed. Say in the brief that the mode is `LIMITED_EXECUTION` and keep every claim inside the reduced scope.

A first small run (a pilot) checks that the pipeline works. Its numbers are not results.

## The fixed analysis

Write the analysis before the runs: the primary measure, the comparison, the interval method, the test if one is used, the correction when several methods are compared, and the rule that turns the numbers into supported, refuted or inconclusive. Anything decided after the results is reported as exploratory.

## Check before you register

- [ ] `arf check protocol protocol.md` says "Valid", and every open claim has an experiment.
- [ ] Each experiment names its baseline, data version, measure, number of runs and what is paired.
- [ ] The simplest baseline and the strongest runnable baseline are in the plan.
- [ ] Train, validation and test are kept apart, and the confirmation data is set aside.
- [ ] The leakage checks are in the validation plan.
- [ ] The tuning budget is the same for every method.
- [ ] Each mechanism claim has its own ablation.
- [ ] The cost estimate fits `arf machine` and the budget.
- [ ] The analysis and its decision rule are written down.
- [ ] Expected outcomes are directions, not exact numbers.
