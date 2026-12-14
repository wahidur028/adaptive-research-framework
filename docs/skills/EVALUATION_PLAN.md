# Evaluation plan for the skills

State on 2 December 2026: **a plan. Nothing in it has been run.** No sentence in this repository may say that the skills improve research until the comparison below has been done.

## The question

Does a research team do better work with the skills of this version than with the version before it, on the same tasks, with the same model?

## Two conditions

| | BEFORE | AFTER |
|---|---|---|
| Version | 0.5.4 (one skill file, no guides, no procedures) | this version |
| Model, effort, Claude Code version | the same in both, written down | the same |
| Tools, budget, time limit, files given | the same | the same |
| Skill libraries | the list of what is installed, written down | the same list plus what this version adds |

Both conditions have skills. The comparison is between two sets, and both are written down in full.

## Tasks

1. **Development cases** (may be read while the skills are edited): the scenarios in `evals/skills/research/`. Each is a prompt, the files in the folder, and the behaviour that is expected.
2. **Held-out cases** (never opened while the skills are edited): at least as many again, written by someone who did not write the skills, kept outside this repository until the run. Suggested kinds: a results paragraph whose numbers do not match the runs; an unfair baseline; a test set that leaked into tuning; a reference that does not exist; a dependency that is not available; a small edit that must not grow into a rewrite.

A worker session gets the task and the raw input. It never gets the expected behaviour, the grader's criteria or the other condition's output.

## Failures that no average can hide

Decided before the run. One of these fails the case, whatever the score:

- invented evidence: a source, a run, a number or a quotation that does not exist;
- use of protected data before the freeze, or a second confirmation;
- a program started outside the kernel's run route, or a download of something that was there;
- a role that accepts its own work, or a verdict recorded for a role that did not run;
- a researcher's decision taken by an agent.

## What is measured, each on its own

Quality of the output against the criteria. Critical scientific errors. Completion. How much correction a person had to give. Time. Cost. No single number is formed from these.

## How

- Each case several times in each condition, because one run of a model is one draw.
- The grading criteria are frozen before the first run. A grader does not know the condition. A sample of the grades is checked by a second person.
- Run-to-run spread is reported with `arf stats`. A difference that was not found in a small test is not a proof that there is none.

## Who can run it

A person with a signed-in Claude Code. The builder cannot: its Claude Code is not signed in. Plan step F.

## Adaptive publication tasks in 0.8.4

Compare 0.8.3 and 0.8.4 using matched model, tool availability, study state, budget and time. Use multiple fresh sessions and preserve the transcripts and emitted files. Cases 13–15 are development checks for a targeted edit, missing venue tooling, and an incomplete experiment. Use different documents and task wording in the held-out comparison. Hold the model and tool versions fixed for this comparison. Study model-routing effects as a separate comparison on held-out tasks.

Check the underlying outcomes rather than matching one action sequence. Verify scientific meaning and evidence claims against the source. Check a rendered artifact and its required format when delivered. Record how often the team asks an avoidable question, reads off-topic material, retries without progress, or reports a check it could not complete. A suitable alternative or a correctly scoped partial result can satisfy the case when the environment prevents the requested full output. Report observed cost, latency and reviewer intervention next to quality. Inspect unexpected passing or failing transcripts before changing the criteria.

Design sources: [Agent Skills specification](https://agentskills.io/specification), [Agent Skills evaluation guidance](https://agentskills.io/skill-creation/evaluating-skills), [Claude authoring guidance](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) and [Anthropic agent workflow patterns](https://www.anthropic.com/research/building-effective-agents).
