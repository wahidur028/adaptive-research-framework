# ARF skill upgrade: implementation and handover

**Candidate:** ARF 0.5.5, built from the supplied 0.5.4 source snapshot.

**Prepared:** 2 December 2026.

## 1. Decision and current status

The update gives ARF a focused skill profile for academic machine learning, deep learning, and AI research. It connects each specialist team to a concrete procedure, makes handoffs explicit, incorporates the owner's writing packages, and adds structural checks and an evaluation plan.

The source candidate is implemented. The patch applies cleanly to the supplied snapshot. The complete patched tree matches the candidate across 173 tracked files. The candidate passed local structural checks and 27 tests for the new checker. Three synthetic development tasks also produced appropriate outputs, with important limits described below.

This does not establish that ARF conducts better research. Live loading in Claude Code, the existing pytest suite, and a controlled comparison of research performance remain pending. The project was not deployed or pushed to a project GitHub destination because none was supplied. The original snapshot was preserved.

The owner's installed Adaptive Scientific Research Framework skill was also updated with the focused research profile. That personal skill and the project implementation are separate deliverables.

## 2. The main design choice

ARF needs precise procedures and reliable handoffs, followed by measurement of their effect. The size or popularity of a skill collection is not a selection criterion by itself.

The design uses a small required set of procedures and loads tool-specific recipes only when a task needs them. The existing research coordinator and Python kernel retain their responsibilities. A skill cannot create permission, approve its own output, override a finding, or convert an intended experiment into evidence.

```mermaid
flowchart TD
    A[Scoped task and current evidence] --> B[Producer applies its assigned skill]
    B --> C[Self-check and repair]
    C --> D[Independent review]
    D -->|Unresolved defect| B
    D -->|Review complete| E[Kernel checks existing gate]
    E --> F[Recorded handoff or honest stop]
```

Task limits bound the repair loop. A producer can request targeted help. A person or agent that substantively repairs an artifact cannot independently accept that same repair. Separate role names still do not guarantee independent judgment.

## 3. Public sources and the techniques selected

These are best-fit selections from the inspected sources, not a universal ranking. The new ARF procedures are original project instructions informed by these techniques. No third-party skill package was copied into the candidate.

| Source | Useful technique | ARF adaptation |
| --- | --- | --- |
| [Agent Skills specification](https://agentskills.io/specification) and [creator guidance](https://agentskills.io/skill-creation/best-practices) | A focused core, explicit triggering description, and selectively loaded support files. | Small procedure packages with references, templates, examples, and checked links. |
| [Anthropic skill-creator](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md) | Evaluate actual outputs and compare behavior under defined conditions. | Development fixtures, a controlled evaluation plan, and explicit separation of structural validity from behavioral benefit. |
| [Matt Pocock grilling](https://github.com/mattpocock/skills/blob/main/skills/productivity/grilling/SKILL.md) and [handoff](https://github.com/mattpocock/skills/blob/main/skills/productivity/handoff/SKILL.md) | Resolve important unknowns and preserve decisions when transferring work. | Bounded clarification, authoritative artifact pointers, durable task memory, and handoff contracts. The interview confirmation remains in the existing coordinator. |
| [Superpowers verification-before-completion](https://github.com/obra/superpowers/blob/main/skills/verification-before-completion/SKILL.md) | Inspect evidence before claiming completion. | Report executed checks separately from deductions and proposed tests. Apply validation according to the task and risk. |
| [Hugging Face skills](https://github.com/huggingface/skills) | Concrete procedures for ecosystem tools. | Candidate recipes for relevant dataset and training tasks, selected only when needed. Upload or paid-execution instructions do not create authorization. |
| [Orchestra AI Research Skills](https://github.com/Orchestra-Research/AI-Research-SKILLs) | Research tooling recipes, including evaluation and model training. | Preserve the existing managed collection and select exact recipes through its current discovery route. No second autonomous research controller is introduced. |
| [NeurIPS paper checklist](https://neurips.cc/public/guides/PaperChecklist) | Link claims to appropriate experimental and reporting evidence. | Fair comparisons, reproducibility, uncertainty, limitations, and claim audits, adapted to the actual study and target venue. |

The detailed source audit is included in the patch at `docs/skills/SOURCE_AUDIT.md`. It distinguishes inspected skill content, supplied lock-file metadata, and paper abstracts. It also records dependency and permission pitfalls. For example, copying a wrapper without its referenced procedure is incomplete, and a dataset guide can contain publication instructions beyond an inspection task.

Recent skill-evaluation papers use different tasks and conditions. Their results do not establish the effect of this ARF profile. The candidate therefore includes a local evaluation design instead of transferring a published performance number to ARF.

## 4. What changed in the project

### Bundled procedure packages

The plugin now has eight bundled skills: the existing coordinator, five new original procedures, and the owner's two communication packages.

| Skill | Main responsibility | Assigned roles |
| --- | --- | --- |
| `research` | Coordinate the existing research workflow and select procedures. | Research lead. |
| `research-handoff` | Specify tasks, preserve current evidence, support bounded repair, and transfer work. | All twelve specialist agents; lead uses it for substantive delegation. |
| `scientific-evidence` | Audit claims, closest prior art, conflicting evidence, scope, and uncertainty. | Research team; evidence verifier. |
| `experiment-design` | Establish valid comparisons, split rules, budgets, ablations, analysis, and study-profile obligations. | Architecture team; experiment team; design reviewer. |
| `research-code-validation` | Check scientific code against its design and meaningful test oracles; distinguish implementation failure from scientific failure. | Coding team; code-validation agent. |
| `adversarial-review` | Identify threatened claims, counterevidence, rival explanations, and defensible closure criteria. | Red team; devil's advocate; adjudicator; contribution panel. |
| `academic-writing` | Preserve scientific meaning and evidence while improving scholarly prose. | Writing team. |
| `academic-research-presentation` | Build an audience-appropriate presentation with evidence, workflow, and clear hierarchy. | Loaded on demand for presentation work. |

The academic-writing and presentation packages are byte-identical to the owner sources used for this update. The integration changes the role bindings and workflow instructions rather than rewriting those packages.

### Claude connection

Each specialist agent declares `research-handoff` and its primary procedure in its frontmatter. For the writer, the relevant configuration is:

```yaml
skills:
  - arf:research-handoff
  - arf:academic-writing
```

Current [Claude Code plugin documentation](https://code.claude.com/docs/en/plugins/components) describes this plugin-agent preloading mechanism. A real session must still verify loading and reference access on the intended Claude version. The existence of this field is not evidence that a particular session followed every instruction.

### Provenance and structural validation

`plugin/skill-catalog.json` records origins, versions, source URLs, licence status, role bindings, and hashes of the core and supporting files. `tools/check_local_skills.py` checks the project's restricted metadata convention, bindings, resources, paths, and hashes. The static release check now includes this checker.

The catalog is unsigned. It records expected content; it does not establish trust, enforce scientific reasoning, or prove which procedure an agent actually used. Local skill use is documented in the handoff or technical specification. It is not falsely reported as the kernel's managed-library `skill.use` event.

### Review corrections

Independent source review exposed and corrected four instruction conflicts:

1. Nonempirical studies were being sent through empirical protocol requirements. Instructions now follow the actual study profile.
2. Contribution review demanded project result records for literature and theoretical claims. Evidence requirements now match the claim type.
3. Job instructions overlooked optional experiment identifiers and existing automatic run authorization. Instructions now match the current interfaces and policy.
4. Blueprint wording confused established background with proposed findings. Proposed claims remain explicitly untested or unproved; verified background retains its sources.

No stage, gate, artifact kind, budget rule, or review authority changed. Existing kernel/runtime and unit-test files were checked for preservation; only the intentional runtime version marker differs.

## 5. Validation and its limits

| Check | Observed result | What it establishes |
| --- | --- | --- |
| Local skill checker | Passed. | Catalog, hashes, links, metadata, and role bindings meet the implemented structural checks. |
| Static release check | Passed. | Versions, generated kernel copy, change log, requirements map, and catalog agree. |
| New checker tests | 27 passed. | Covered mutation cases include tampering, missing resources, wrong bindings, unsafe paths, malformed metadata/JSON, and description boundaries. |
| Complete staged whitespace check | Passed. | No reported whitespace error in the staged update. |
| Runtime/test preservation | 40 files compared; no unexpected changes. | Existing implementation and tests were preserved within the checked scope. This did not execute those tests. |
| Patch application | Passed; 173 tracked files matched. | The delivered patch recreates this candidate from the supplied snapshot. |

Three synthetic development tasks were run in fresh delegated-agent contexts. The writer kept accuracy and cost from different run sets separate. The design worker identified unfair tuning, test-based selection, and comparison inconsistencies. The code reviewer identified numerical and input-validation risks without claiming unperformed execution.

These were ChatGPT delegated agents, not Claude Code. Each task had one attempt, no matched baseline, no blinded independent grader, and no recorded cost analysis. The filesystem was shared; isolation was instructional. The outputs support only these bounded observations. Later clarifications to experiment-job instructions were source-reviewed but are not retroactively claimed as behaviorally tested by the earlier task.

The existing pytest suite, Ruff, mypy, and Claude executable were unavailable. They were not run. No full research project, model-training campaign, held-out benchmark, or comparative performance study was executed. Nine of the twelve supplied development cases remain unrun.

Raw check logs, task inputs, outputs, and observation metadata are included under `docs/skills/validation/`. The evaluation plan at `docs/skills/EVALUATION_PLAN.md` specifies a matched CURRENT_ARF versus UPDATED_ARF comparison. Both conditions must inventory their existing skills; the current baseline already has skill support.

## 6. Full instructions for Claude

`CLAUDE_SKILL_BUILD_INSTRUCTIONS.md` is the authoring and integration contract. It explains:

- The product, unchanged responsibilities, and source files Claude must inspect.
- How to justify a new skill and inspect sources, dependencies, licences, and side effects.
- A standard package layout and valid frontmatter.
- Required purpose, inputs, procedure, outputs, checks, failure handling, and stopping rules.
- Scientific requirements for literature, experiments, theory, code, statistics, and writing.
- Claude role bindings, task memory, bounded assistance, and review separation.
- Catalog maintenance, versioning, and evidence provenance.
- Four validation layers: structure, deterministic checks, development behavior, and controlled evaluation.
- Exact maintenance commands, release checks, deliverables, and a copy-ready instruction.

The guide separates portable skill content from Claude-specific configuration. A skill is a reusable procedure; its host controls tools and permissions. This distinction is required for portability across agents.

## 7. How to integrate the delivered update

Work on an isolated branch of the actual repository. First inspect its current state. If it has advanced beyond the supplied snapshot, reconcile the patch with those changes rather than overwriting the newer source.

For a matching supplied baseline, check and apply the patch from the repository root:

```bash
git apply --check /path/to/ARF_0.5.5_Project_Update.patch
git apply /path/to/ARF_0.5.5_Project_Update.patch
python3 -B tools/check_local_skills.py
python3 -B tools/release_check.py --static
python3 -B -m unittest discover -s tests/skills -v
```

Then follow `docs/skills/CLAUDE_SKILL_BUILD_INSTRUCTIONS.md`: run the available existing release gates, validate the real Claude plugin, and observe a substantive delegation with the intended skill and approval behavior. Evaluate behavior under the frozen comparison protocol before claiming that the update improves research quality or efficiency.

### Copy-ready task

> Integrate the supplied ARF 0.5.5 skill update into this repository. First inspect the current source, working tree, and project instructions. Use the authoring guide as the implementation contract. Preserve newer user work, kernel gates, study-profile routing, review separation, artifact kinds, and run authorization. Check the patch before applying it, and reconcile any divergence. Validate the catalog and role bindings, run the relevant existing tests, and verify actual skill loading in Claude Code. Report executed checks and missing checks separately. Keep scientific-performance claims pending until the controlled evaluation. Commit and push only to the existing authorized repository destination.

## 8. Delivery integrity

The patch was generated from a locally committed baseline and candidate. Its SHA-256 is:

```text
2357d618f654e74100a0193233ee7809249a9b08b351cbb2be5697e3fdc193a7
```

The patch verification receipt is `PATCH_VERIFICATION.json`. Its scope is reproducible source delivery and structural checking. It is not a signature, security certification, or scientific-performance result.
