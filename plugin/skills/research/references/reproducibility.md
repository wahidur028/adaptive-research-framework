# Reproducibility

Use this when you write `technical-spec`, `workflow`, `implementation-plan`, `code` and `baseline-check`. The aim: another person, with the files of this study, gets the same numbers.

## Contents

- What to record for every run
- Layout of the study folder
- Environment
- Data
- Randomness
- The baseline check
- Code quality that reviewers ask for
- The reproducibility statement
- Check before you register

## What to record for every run

The kernel records the command, the expectation, the start, the end and the exit code of each run (`arf job`). The team adds, in files that are registered:

- the exact configuration (a file, not a sentence),
- the version of the code (a commit, or the hash the kernel recorded for the `code` artifact),
- the versions of the data,
- the seed,
- the hardware (`arf machine`),
- where the outputs are, and each measured value (`arf job result`).

A number in the paper that cannot be traced to one such run is a finding at the last review.

## Layout of the study folder

Keep one plain layout and name it in the workflow file.

```
configs/      one file for each run or sweep
src/          the code
data/         small data; larger data by link, version and checksum
results/      one folder for each run: config copy, log, metrics file
docs/         the artifacts: protocol, results, manuscript, ...
findings.md   lessons and constraints, updated after each group of runs
```

Write metrics as a small JSON or CSV file for each run, not only as lines in a log. Tables and figures are made from those files by a script, never by hand.

## Environment

- Pin the versions: Python, the packages (a lock file or `pip freeze`), CUDA and the driver when a GPU is used.
- An install is a run: reserve it with cost 0 and let the researcher allow it.
- Note anything that is not open: a hosted model, a licence, an account that is needed.

## Data

- For each dataset: the name, the version or date, the link, the licence, the checksum of the file you used, and the script that prepares it.
- Preparation is code. A step done by hand cannot be repeated.
- Save the split as lists of ids. "80/20 split" does not define a split; the list of ids does.
- Never commit or publish restricted data or credentials.

## Randomness

Set and record the seeds of every library in use (Python, NumPy, the deep learning framework, the data loader). Say in the spec which randomness varies between runs. Full bit-for-bit repetition on a GPU often needs deterministic settings that slow the run; if you do not use them, say so and report the spread over repeats instead.

## The baseline check

Before any new method is trusted, the pipeline must reproduce something known (`baseline-check`, stage 4).

1. Choose a published result that this pipeline should be able to reach: a baseline on a standard dataset.
2. Run it through the same code path that the new method will use.
3. Compare with the published number and its setting. Write down both numbers and the gap.
4. If the gap is larger than the run-to-run spread, find the cause before going on. It is usually preprocessing, the measure, or the split.

A baseline that cannot be reproduced is reported as that. Do not go on as if it had been.

## Code quality that reviewers ask for

- Tests for the parts where an error would change a result without a crash: the measure, the split, the data loading. A wrong metric function has invalidated more papers than a wrong model.
- One test that runs the whole pipeline on a tiny sample in under a minute.
- No test is deleted or weakened to make a change pass.
- One entry point for each experiment, driven by a config file.
- Fail loudly: no silent fallback when a file or a setting is missing.

## The reproducibility statement

The manuscript ends with a short statement: where the code and configs are, which data and versions were used, the hardware, the total compute, the number of runs for each result, what is not released and why. Write it from the record, with `arf report` beside you.

## Check before you register

- [ ] Every run has a config file, a seed, a code version and a metrics file.
- [ ] Package versions are pinned.
- [ ] Each dataset has a version, a link, a licence and a checksum; splits are saved as ids.
- [ ] Tables and figures come from scripts.
- [ ] The baseline check ran through the same code path and its gap is written down.
- [ ] The metric, the split and the data loading have tests.
- [ ] Nothing restricted and no credential is in the folder.
