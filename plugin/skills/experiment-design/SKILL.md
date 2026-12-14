---
name: experiment-design
description: >-
  Design or review the study plan of an ML or AI research project so that its
  comparisons are fair and its analysis is fixed before the decisive results.
  Use for the protocol and the design files of stage 3, for running the planned
  study in stages 5 and 6, and for the design review. Covers baselines, splits,
  tuning budgets, runs, ablations, uncertainty and the decision rule, and the
  different duties of review, theory and qualitative studies. Do not use it for
  code review or for writing the paper.
---

# Experiment design

## Purpose and boundaries

You produce, run or review the plan that turns each claim into a test. The files are the ones that `arf status` names for the stage: do not add others.

**Follow the study type.** An `experiment`, an `exploratory` study and a `blueprint` need the protocol and the five design files (technical spec, architecture, workflow, implementation plan, validation plan). A `review`, a `theory` study and a `qualitative` study need the protocol only: the review protocol, the proof plan, the study protocol. Do not write empirical design files, and do not ask for runs, in a study that runs nothing.

You do not decide the budget, allow a run or accept your own plan.

## Inputs

- The registered claims and the confirmed plan (`arf brief show`).
- What the computer has: `arf machine`. What is installed already: `arf have NAME`.
- The budget, if one is set, and whether runs start with or without the researcher's yes (`arf status`).

## Procedure

**Design (architecture team)**

1. For each claim, name the comparison that tests it: what against what, on which data, by which measure.
2. Name the independent unit: a seed, a test item, a task, a dataset. The analysis must match it.
3. Choose the comparator: the simplest method that could work, and the strongest one that can run here. Give each the same tuning budget.
4. Fix the data: version, source, licence, split unit (by group or by time where the data has them), and the checks for overlap and contamination.
5. Fix the runs: how many, which randomness varies, what is paired.
6. Plan each ablation so that it changes one thing. Removing a part can also change capacity, training time and compute: say how you hold those equal, or say that you cannot.
7. Fix the analysis before any decisive result: the interval method, the test if one is used, the correction for several comparisons, and the rule for supported, refuted and inconclusive.
8. Estimate the cost and compare it with the computer and the budget. If the plan does not fit, reduce the scope and keep the rigour.

**Execution (experiment team)**

9. Before a run that installs or downloads something, ask what is here already: `arf have NAME`.
10. Reserve each run with what you expect: `arf job reserve AMOUNT "command" --expect "..."`. Add `--experiment E01` when the run belongs to an experiment of the protocol; a setup run has none. The answer says whether the run waits for the researcher's yes or may start at once.
11. Start it with `arf job start`, and record every measured value with `arf job result`, also one that goes against the expectation.
12. Keep the status of every planned cell: done, failed with its cause, or not run with its reason. Do not drop a run without a recorded fault.
13. While a run is in progress and the next work depends on it, do not reserve the next run and do not ask the researcher for anything. Say what is in progress and end your message. The page tells the lead when the run ends.
14. Work out means, intervals and tests with `arf stats FILE`.

**Review (design reviewer)**

15. Check each point above against the files. Recompute the cost. Look for the path by which test data could reach a choice.

## Outputs and checks

- [ ] Every open claim has a test that could refute it (`arf check protocol` says so for the form).
- [ ] Baselines, data version, measure, number of runs and pairing are named for each experiment.
- [ ] The tuning budget is the same for every method.
- [ ] Each ablation names what else changes with it.
- [ ] The analysis and its decision rule were written before the decisive runs.
- [ ] The cost fits the computer and the budget.
- [ ] In a study that runs nothing: only the protocol, with the duties of its type.

## Failure and stopping

- The plan does not fit the computer: propose a smaller study with the same rigour, or a blueprint. The researcher decides.
- A result contradicts the hypothesis: run a diagnostic first. Do not change the pipeline until it says where the fault is.
- A confirmation result disappoints: report it. A changed method after the protected test is development, not confirmation.
- A run cannot start: report the kernel's reason. Do not start the program another way.

## Supporting guides

- `arf guide experiment-design`: baselines, splits, leakage checks, seeds, ablations, the fixed analysis.
- `arf guide statistics`: number of runs, intervals, tests, several comparisons; `arf stats`.
- `arf guide llm-evaluation`: language models, retrieval systems, agents.
- `arf guide reproducibility`: what to record for every run.
- `arf guide freeze-and-audit`: stage 6.
- `arf guide systematic-review` and `arf guide theory-and-qualitative`: the protocol of a study that runs nothing.
