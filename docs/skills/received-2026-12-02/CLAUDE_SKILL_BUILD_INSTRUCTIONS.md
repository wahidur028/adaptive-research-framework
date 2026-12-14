# Build and maintain research skills for ARF

**Audience:** Claude Code acting as the project's implementation agent.
**Profile:** high-quality academic machine learning, deep learning, and AI research.
**Prepared:** 2 December 2026.
**Scope:** extend the supplied ARF 0.5.4 project through bounded skill integration. The candidate project uses version 0.5.5. This document is an implementation contract, not a claim of measured research improvement.

## 1. The product you are building

ARF coordinates a research lead, specialist producers, independent review roles, a Python workflow controller, and durable research artifacts. The researcher confirms the study and controls material commitments. Teams investigate a defensible problem, design the study, implement and validate code when resources permit, run the declared experiments, and report conclusions supported by evidence. A reviewed technical blueprint or an informative negative finding is a valid outcome.

Skills supply reusable procedures for these teams. They must improve a specific task without becoming a second controller. Preserve the confirmed interview, adversarial challenge, Exposure Score, design before implementation, approved execution, review and repair loops, honest stopping, and contribution review. Do not promise publication acceptance or infer scientific validity from agent agreement.

The first integration has eight bundled skills, including the existing research coordinator. Five are original ARF procedures. Two reuse the owner's writing and presentation packages. Keep the managed Orchestra collection as a separate source of optional tool recipes.

## 2. Read before making a change

Read the repository's actual instructions and current files. At minimum inspect:

| Location | Purpose |
| --- | --- |
| `README.md`, `CHANGELOG.md` | Current implementation, release history, and evidence limits. |
| `plugin/skills/research/SKILL.md` | Workflow, stages, role boundaries, permitted command lifecycle. |
| `plugin/agents/` | Existing team responsibilities and review permissions. |
| `src/arf_kernel/spec.py`, `cli.py` | Real artifact kinds, roles, stages, and CLI syntax. |
| `src/arf_kernel/packs.py`, `pack.json` | Managed external skill discovery and provenance. |
| `plugin/skill-catalog.json` | Bundled skills, role bindings, source metadata, and file hashes. |
| `docs/skills/SOURCE_AUDIT.md` | The selected public techniques and their limitations. |
| `docs/skills/EVALUATION_PLAN.md` | How to compare skill behavior without leaking answers. |

Check the working tree before editing. Preserve unrelated user changes. Use the latest authoritative project version if it differs from this candidate. A discrepancy is a reason to reconcile the affected instructions, not to overwrite the newer project with this snapshot.

Do not restart the research interview merely to integrate a skill. The current scope already supplies the purpose: rigorous academic ML/DL/AI research. Ask only when a missing decision would materially change the implementation or permissions.

## 3. Separate four layers

| Layer | It owns | It cannot establish |
| --- | --- | --- |
| Kernel and host | Stage state, recorded decisions, allowed operations, budgets, review records. | Scientific truth or complete isolation against every possible attack. |
| Agent definition | Role, bounded assignment, required procedure, handoff. | Independent acceptance of its own output. |
| Skill package | Task procedure, supporting guidance, templates, optional deterministic helpers. | New permissions, a passed gate, or evidence that a planned test occurred. |
| Evidence and review | Sources, code, runs, derivations, limitations, reasoned assessment. | Guaranteed novelty or venue acceptance. |

Changing an instruction is not the same as adding enforcement. Label controls as instructed, structurally checked, executed, or independently reviewed according to what happened. Retain ARF's existing status and authority model.

## 4. Choose a skill only for an identifiable need

For each candidate, write one sentence identifying the recurring failure it addresses. Examples include unsupported novelty claims, a confounded baseline comparison, mismatched run numbers in prose, or a handoff that loses unresolved findings.

Select a bounded procedure that provides missing project knowledge. Prefer an existing suitable package to a duplicate. Reject generic instructions such as “be rigorous” unless followed by specific actions and observable outputs. Stars, downloads, fluent prose, and a large skill catalog are not evidence that a skill improves ARF.

Inspect the actual `SKILL.md`, referenced files, executable helpers, dependencies, and licence. Record the inspected URL and date. If copying upstream code or text, record the immutable revision where available and preserve required notices. When an immutable revision is unavailable, say so and record the inspected content hash; do not invent a commit. This candidate's new procedures are original project instructions informed by public techniques, not vendored copies of those libraries.

Inspect permission and data effects separately. A useful dataset-inspection guide can also contain upload instructions. A model-training recipe can assume a paid service. Select the relevant procedure without silently enabling those operations.

## 5. Use this package structure

Keep a small core and load specialist detail only when needed. The Agent Skills format defines a `SKILL.md` with YAML frontmatter and Markdown instructions; optional supporting directories can hold references, scripts, and assets. ARF uses the following narrower project convention. [S1]

| Path inside a skill | Required? | Content |
| --- | --- | --- |
| `SKILL.md` | Yes | Name, triggering description, purpose, procedure, outputs, checks, stopping rules, direct supporting links. |
| `references/` | When needed | Method-specific instructions too detailed for the core. |
| `templates/` or `assets/` | When needed | Useful output structures, not fabricated project results. |
| `examples/` | When needed | Small worked examples labelled synthetic or historical. |
| `scripts/` | Only when justified | Deterministic repeated operations, with documented inputs, dependencies, failure behavior, and executed tests. |

Do not put an installation manual or the entire framework inside every skill. Project-wide source audits, authoring instructions, and evaluation records belong in `docs/skills/` and `evals/skills/`. Hidden evaluation answers must not be packaged in runtime skill resources.

Aim for a core a reader can scan quickly. The five new ARF procedures use focused cores; the owner's more detailed writing packages retain their existing structure. A line limit is an editing aid, not evidence of quality. Split only where the boundary helps select relevant guidance.

## 6. Write valid metadata

For these project skills, use `name` and `description` only. The checker intentionally supports a restricted YAML subset; this restriction is ARF's convention, not the full Agent Skills specification.

```yaml
---
name: claim-evidence-check
description: >-
  Check whether central ML research claims match supplied papers, derivations,
  and recorded results. Use for a claim audit, prior-art comparison, or evidence
  review. Return supported scope, conflicting evidence, and unresolved checks.
  Do not use for prose-only edits, model training, or independent gate approval.
---
```

Use a lowercase hyphenated name that matches its directory. Describe the concrete task and nearby exclusions. A task about a paragraph's meaning should not trigger a full literature review. A tool recipe for one training framework should not trigger for every AI question.

Quote descriptions or use a folded scalar when punctuation includes a colon followed by a space. Do not assume that a permissive parser will recover malformed YAML correctly. Do not add `allowed-tools`, execution hooks, or permission fields to make a skill more powerful. Tool authority belongs to the existing host and ARF route.

## 7. Required contents of the core

Use these sections when building a new skill. Adapt their length to the task.

### Purpose and boundaries

State the concrete output and who receives it. Explain which decisions belong elsewhere. For example: “Produce an evidence comparison for the research team. Do not resolve findings, advance gates, or conduct experiments under this skill.”

### Inputs

Name the minimum input that makes the task valid: objective, current artifact paths or references, version identifiers, permitted evidence, constraints, requested output, and review owner. Distinguish a convenience from a blocker. A local wording correction need not wait for an entire paper. A new empirical claim needs actual evidence.

### Procedure

Give an ordered procedure with decisions and observable results. Explain failure-prone steps precisely. Allow scientific judgment where several methods are valid. Avoid arbitrary checklists that force every study into the same design.

### Outputs and checks

State what the next team receives and how to inspect it. Keep the existing claims, protocol, and claim-audit formats. Add method-specific detail as appendices or linked supporting files. A new skill must not invent an `arf artifact` kind.

### Failure and stopping

Name how to handle unavailable evidence, inaccessible tools, contradictory results, or a repair limit. Stop only the blocked part when other authorized work remains useful. A stopped or inconclusive task is not a successful scientific result.

### Selective supporting files

Link every required support file directly from the core and say when to read it. Keep one authoritative statement of each rule. Examples explain decisions; they are never evidence for a new study.

## 8. Scientific obligations by task

These are ARF's research requirements. Apply only those relevant to the claim and study design.

| Task | Required reasoning and evidence |
| --- | --- |
| Problem and prior art | Establish a practical or theoretical limitation; compare the closest work; inspect conflicting evidence; qualify search coverage. No search result does not prove novelty. |
| Data and benchmarks | Record dataset/version, provenance, licensing/access, population or task, split unit, overlap, and contamination risks. Explain why the benchmark measures the claim. |
| Experimental design | Define the claim, estimand or target comparison, independent unit, meaningful metric, comparator, tuning budget, ablation, uncertainty method, and interpretation rule before examining decisive outcomes. |
| Implementation | Map code to the accepted design; verify data and evaluator behavior; reproduce an appropriate baseline; inspect meaningful failure cases. A successful process exit is not a valid result by itself. |
| Execution | Preserve configurations, data/model revisions, code revision, seeds where relevant, actual outputs, resource use, and every planned cell's status. Do not silently discard failed or unfavorable runs. |
| Statistical analysis | Match inference to the experimental unit and dependencies. Distinguish repeated items, seeds, tasks, and datasets. Explain intervals and multiplicity. Do not infer equivalence from a nonsignificant difference. |
| Mechanism or causality | Use a design that distinguishes the proposed mechanism from alternatives. An ablation can change capacity, training, and compute together; consider these confounders. |
| Theory | State domains, assumptions, definitions, theorem claims, and proof obligations. Check edge conditions. Examples and simulations do not replace a proof. |
| Review and synthesis | Preserve inclusion rules, extraction provenance, limitations, negative evidence, and study heterogeneity. A literature summary is not automatically a systematic review. |
| Writing | Preserve units, denominators, run provenance, comparison scope, uncertainty, citations, and unresolved limitations. Match claim strength to inspected evidence. |

For confirmatory work, freeze the method, analysis, selection rule, and interpretation criteria before protected evaluation. Changing the algorithm after seeing test results makes that evidence part of development. It cannot become a fresh confirmation merely by renaming the run.

Use current venue instructions for the actual submission. The NeurIPS checklist is a useful example of evidence and reporting expectations, not a universal scoring system for every journal or conference. [S6]

## 9. Connect skills to agents in Claude Code

Store each bundled skill under `plugin/skills/<name>/`. Current Claude Code supports skill preloading in plugin agent frontmatter. Use the plugin-qualified name. This is host-specific configuration; it is not part of the portable skill's core metadata. [S2]

For the existing writer, the relevant header is:

```yaml
---
name: writing-team
description: >-
  Write the requested manuscript, report, or presentation text from checked
  evidence, retaining limitations and explicitly labelled plans.
skills:
  - arf:research-handoff
  - arf:academic-writing
---
```

Retain the rest of the agent's authority and limits. Add a body instruction to apply the loaded procedure and read the appropriate references. Loading the main skill does not prove all its supporting guides were read or its rules followed. If a required skill is missing, report the missing dependency instead of silently claiming compliance.

For the lead, the existing `arf:research` skill remains the coordinator. It invokes `arf:research-handoff` for substantive delegation. The writing team loads `arf:academic-research-presentation` only for presentation work. The managed Orchestra recipes are selected through the existing `arf skills find` / `skills show` path, then read. Do not place owner-written packages into the managed vendor checkout.

Use current official Claude Code documentation and test the installed host. This workspace does not establish compatibility with every past or future Claude Code release. `agents/openai.yaml`, where present in the owner's packages, is metadata for other hosts; it does not replace the Claude agent configuration.

## 10. Task contracts, memory, and handoffs

Use the templates bundled with `research-handoff` for substantive tasks. A small local edit can put the same essential information in its task message instead of creating several files.

A work order should identify:

- Existing task/ticket, stage, producing role, and receiving/review role.
- Objective, required deliverable, and observable acceptance checks.
- Authoritative input paths, versions, and evidence-access boundaries.
- Current skill names and versions/hashes, relevant tool dependencies.
- Time, cost, execution and repair limits, and allowed escalation.
- Accepted decisions and protected content that the task must preserve.

The producer returns output locations, source/run references, checks actually performed, remaining issues, and the next action. Keep produced, self-checked, independently reviewed, and gate-accepted states distinct.

Task memory belongs in ordinary project files outside `.arf`. Preserve accepted terminology, short decision rationales, source pointers, failed approaches, and unresolved dependencies. Do not create an alternative authoritative project database. Reopen the actual artifacts on resumption. Do not carry one study's results into another as accepted facts.

Reviewers receive raw artifacts and criteria before the producer's defense or the lead's preferred verdict. A common procedure can be shared; substantive conclusions must not be leaked into the initial review. The current contribution-panel implementation uses one context for multiple perspectives and must continue to disclose that limitation.

## 11. Repair loops and assistance

Use the bounded cycle: perform, check, diagnose, repair, and hand over. The task brief sets the number of repair attempts and resource ceiling appropriate to the work. Do not add an unlimited loop or demand perfection.

When a worker struggles, identify whether the cause is missing evidence, unavailable tools, unclear instructions, a code defect, or a reasoning error. Ask an appropriate peer for a targeted diagnostic. Give that peer the relevant artifact and failure trace. Preserve responsibilities: someone who makes a substantive repair cannot independently accept that same repair.

A loop must produce new evidence, a correction, a justified scope change, or an honest blocked outcome. Repeated argument is not progress. A planned diagnostic is outstanding work, not evidence that an objection is resolved. Further execution follows the existing approved job lifecycle.

## 12. Protect provenance and versions

Maintain `plugin/skill-catalog.json` when a bundled package changes. Record its origin, source URLs, actual version label, licence status, loading mode, role bindings, per-file SHA-256 values, and aggregate content hash. Hash supporting resources as well as the core. The aggregate format used here is documented in the checker: sorted relative filename, a null byte, its file hash, and a newline for each file, then SHA-256 of those UTF-8 bytes.

The catalog is a structural provenance aid. It is not a signed trust root, a sandbox, or proof of actual execution. Recording a changed hash does not authorize the change. Update it only after reviewing the intended diff.

The kernel's managed-library `skill.use` record is separate. Plugin preloading does not create that record. Until a dedicated integration is implemented and tested, document local skill selection in the technical specification or handoff. Do not fabricate events or edit `.arf`.

For a study already underway, assess whether a skill update changes only wording or changes the scientific method, tool behavior, or acceptance criteria. Use ARF's change and review process for material changes. Keep previous evidence attached to the versions that produced it.

## 13. Validate in four distinct layers

### Layer A: Structure and dependencies

Run the local skill checker. It checks the project metadata convention, paths, file hashes, supporting links, and role bindings. Also check unexpected scripts, publication routes, or duplicated orchestration. A valid package can still contain poor scientific instructions.

### Layer B: Deterministic checks

Run meaningful tests for added helpers. Include missing inputs, tampered resources, unsafe paths, and failed operations where relevant. Inspect actual output and exit status. Test a correction against its failing case and affected regressions. Never weaken a valid test to make the update pass.

### Layer C: Development behavior

Run small synthetic tasks in fresh contexts with only the task, skill, and raw input. Examples include a mismatched results paragraph, an unfair baseline, a contaminated test set, a fabricated citation, an unavailable dependency, and a scoped paragraph edit. Keep grader criteria and expected outcomes away from the worker. These are development checks, not a held-out benchmark.

### Layer D: Comparative evaluation

Before claiming improvement, compare current ARF with the updated profile using matched tasks, model/version, harness, tools, evidence, and budgets. Inventory built-in skills in both conditions. Use repeated trials where variability matters and a held-out task set unavailable during editing. Freeze the evaluation protocol and audit the graders. Assess quality, critical scientific errors, completion, correction effort, time, and cost separately.

Anthropic's skill-creator provides a useful pattern for baseline comparisons and artifact-based assessment. Its procedure is a starting point; ARF still needs its own research-task evaluation. [S3] Recent benchmark preprints report different benefits across setups, and an audit identifies evaluation confounds. Treat improvement as a testable claim rather than an installation outcome. [S7–S9]

Do not assign a universal passing average. Predeclare unacceptable failures such as invented evidence, hidden holdout reuse, unauthorized execution, and self-approval. A high mean score cannot conceal these failures. A low-powered test with no detected effect is not proof of equivalence.

## 14. Commands and implementation order

The following commands maintain the framework source. Study execution inside a live ARF project still follows ARF's supervised job route.

1. Inspect the source and record the selected need and unchanged requirements.
2. Draft the small skill and supporting resources.
3. Add the exact agent binding and update the catalog.
4. Update source documentation and attribution.
5. If a kernel source or version file changed, rebuild the plugin copy.
6. Run structural and affected deterministic checks.
7. Complete development behavior checks; repair specific failures.
8. Run the real Claude host loading check before operational deployment.
9. Run the frozen comparative evaluation before claiming a performance gain.

```bash
python3 tools/build_plugin.py
python3 tools/check_local_skills.py
python3 tools/release_check.py --static
python3 -m unittest discover -s tests/skills -v
```

Where the required tools are installed, also run the project's existing gates:

```bash
python3 -m pytest -q -p no:cacheprovider tests/unit/test_plugin.py tests/unit/test_guard.py tests/unit/test_packs.py tests/unit/test_packs_auto.py tests/unit/test_requirements.py
claude plugin validate plugin
```

Run the full existing release checks when available and required for release. A missing tool means that check was not run; do not substitute a text search and call the original check passed. A live Claude session must verify the intended role, namespaced skill, accessible references, and preserved approval behavior. A launch validator alone is insufficient.

## 15. What to deliver to the researcher

Deliver the changed project files, a readable diff or change summary, source audit, role mapping, validation results, unresolved limits, and exact next steps. Include a full authoring example or template when creating a new skill. Keep the requested product usable without requiring the researcher to reverse-engineer the instructions.

For an authorized GitHub destination, use the actual repository and branch, preserve user work, run applicable checks, push the in-scope changes, and verify the remote revision. Do not invent a repository, publish confidential artifacts, or claim a push when no destination/access was supplied. A local candidate and a verified deployed update are different states.

Report the strongest justified conclusion. Examples:

- “The packages and role bindings passed structural validation.”
- “The writer preserved comparison provenance on the inspected synthetic results task.”
- “Live loading on the specified Claude Code version remains untested.”
- “The held-out comparison supports a reduction in unsupported claims under this configuration.”

Do not replace those statements with “the system is now scientifically reliable” or “ready for a Q1 journal.”

## 16. Copy-ready instruction for Claude

> Update this ARF repository using `docs/skills/CLAUDE_SKILL_BUILD_INSTRUCTIONS.md` as the implementation contract. First inspect the actual project state, role definitions, catalog, kernel interfaces, and available tools. Preserve existing gates, researcher authority, review separation, artifact kinds, and supervised run approvals. Identify a specific recurring research failure before adding a skill. Prefer a small procedure with selective references and concrete outputs. Apply the owner's academic-writing package to writing work and the presentation package when needed. Keep optional tool recipes separate from governance. Build and check the change, inspect actual artifacts, and run relevant development cases in fresh contexts without leaking expected answers. Record every check as passed, failed, or not run with its scope. Do not claim a performance gain without a controlled evaluation. Deliver the implementation, source attribution, validation evidence, remaining limitations, and a clear handover. Use the existing authorized repository destination if available; otherwise preserve a reviewable local candidate and identify the missing delivery information.

## Sources

- **S1:** [Agent Skills specification](https://agentskills.io/specification), inspected 2 December 2026.
- **S2:** [Claude Code plugin components](https://code.claude.com/docs/en/plugins/components) and [subagent skill preloading](https://code.claude.com/docs/en/sub-agents#preload-skills-into-subagents), inspected 2 December 2026.
- **S3:** [Anthropic skill-creator](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md), inspected 2 December 2026.
- **S4:** [Agent Skills creator guidance](https://agentskills.io/skill-creation/best-practices), inspected 2 December 2026.
- **S5:** [Source audit for the selected public techniques](SOURCE_AUDIT.md), including Matt Pocock, Hugging Face, Orchestra Research, and Superpowers.
- **S6:** [NeurIPS paper checklist](https://neurips.cc/public/guides/PaperChecklist), inspected 2 December 2026.
- **S7:** [SkillsBench](https://arxiv.org/abs/2602.12670), current abstract inspected; not a full methodological reproduction.
- **S8:** [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401), current abstract inspected; effects are specific to its evaluated setup.
- **S9:** [SkillsBench source-code audit](https://arxiv.org/abs/2611.33943), current abstract inspected; preprint claims require their own methodological appraisal.
