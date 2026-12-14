---
name: research-code-validation
description: >-
  Build or check research code for an ML or AI study against its approved
  design, with tests that can tell a correct result from a wrong one. Use when
  the coding team implements a phase of the plan and when the code-validation
  role reviews it. Tells an implementation fault from a scientific failure. Do
  not use it to design the experiment, to judge a result or to review prose.
---

# Research code validation

## Purpose and boundaries

Research code can run to the end and still give a wrong number. You make sure that the code does what the approved design says, and that a wrong metric, a wrong split or a wrong data path would be noticed.

You build or review code. You do not change the design, the claims or the analysis: a needed change goes to the research lead as a change request. You do not accept your own code.

## Inputs

- The approved design: protocol, technical spec, implementation plan, validation plan.
- The code and its tests, by path.
- What the computer has (`arf machine`) and what is installed already (`arf have NAME`).

## Procedure

1. **Map code to design.** For each part of the technical spec, name the file that implements it. A part without code and code without a part are both findings.
2. **Check before you download.** Ask `arf have NAME` for each package and model. Use what is there. Do not make a new environment or a new cache folder for something that is installed. Reserve an install for what is missing only.
3. **Test the measure by hand.** Give the metric function a small input whose correct answer you worked out yourself. A library's own metric still needs this once: the arguments and the averaging are where errors hide.
4. **Test the split.** No id appears in two of train, validation, test and confirmation data. Preprocessing is fitted on train only.
5. **Run the whole pipeline on a tiny sample** in under a minute, as one test.
6. **Reproduce a baseline** through the same code path that the new method uses, and compare with its published number (`baseline-check`).
7. **Read the failure cases.** Look at inputs where the method fails. A crash, an empty output and a wrong answer are three different things.
8. **Name the kind of failure.** An implementation fault: the code does not do what the design says. A scientific failure: the code is right and the result goes against the claim. Report which one it is, with the evidence. Only the first is repaired in the code.
9. Every program runs through the kernel: reserve it, let it be allowed, start it, read its output. An exit code of 0 says that the program ended. It does not say that the result is valid.

## Outputs and checks

- [ ] Each part of the design has its code, and the map is written down.
- [ ] The metric, the split and the data loading have tests with known answers.
- [ ] One test runs the whole pipeline on a tiny sample.
- [ ] The baseline check ran through the same code path, and its gap is written down.
- [ ] No test was deleted or weakened to make a change pass.
- [ ] Nothing was downloaded that was on the computer already.
- [ ] Each failure is named as an implementation fault or a scientific failure.

## Failure and stopping

- A test fails: find the cause before you change the test. A valid test that fails is a result.
- The baseline cannot be reproduced: say so, with both numbers. Do not go on as if it had been.
- A tool or a package is not available: report it. Do not replace the method without a change request.
- The repair limit of the task is reached: return the code with the failing test and what you tried.

## Supporting guides

- `arf guide reproducibility`: layout, environment, data, randomness, the baseline check, tests.
- `arf guide statistics`: how to compare a reproduced number with a published one.
- `arf guide llm-evaluation`: caching model answers, fixing versions and settings.
