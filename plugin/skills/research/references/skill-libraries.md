# The skill libraries

ARF has its own guides (`arf guide`) and, beside them, open skill libraries that say how to do a piece of ML work with a given tool or method. Use this page to pick one.

## Contents

- The rules for using a library skill
- The libraries
- Which skill for which step
- When a skill and ARF disagree

## The rules for using a library skill

1. Find: `arf skills find WORDS`, or `arf skills list --phase design`. Phases: `idea`, `design`, `build`, `run`, `write`, `review`.
2. Get: `arf --as ROLE skills show ID`. The answer names a file. Read it with the Read tool, and the files in its folder (`references`, `assets`, `examples`) when you need more. The kernel notes which skills a study used.
3. A library skill is **text to read**. Its scripts and install lines are not run by reading it. If the work needs one of them, reserve a run with `arf job reserve` and let the researcher allow it.
4. Where a skill says "ask the user", ask with `arf ask`, one question.
5. Do not use a paid service, a hosted model or an API key because a skill offers it. That is a decision of the researcher and a cost in the budget. Ask first.
6. A skill never passes a gate, never replaces a review, and never changes who decides.
7. Never run `arf skills update`, `arf skills auto`, `arf skills manual` or `arf skills library`. They belong to the researcher.

## The libraries

| Library | What it is | Licence | State |
|---|---|---|---|
| AI Research Skills (Orchestra Research) | About 95 skills for ML engineering: model code, fine-tuning, evaluation, tracking, serving, paper writing | MIT | On |
| Scientific Agent Skills (K-Dense) | ARF takes 32 of its skills: study design, statistics, literature, writing, review, and core ML libraries. The skills for biology, chemistry and medicine are not taken. | MIT | On |
| AI Research Writing Skill | One skill: an ML paper in which each claim and number is tied to its evidence | MIT | On |
| Claude Skills Library (borghei) | ARF takes 10: literature review, statistics, evaluation of agents and retrieval systems, test-first coding | MIT with the Commons Clause: not for a product that is sold | Off until the researcher switches it on |
| Academic Research Skills | ARF takes 4: deep research, screening for reviews, paper, paper reviewer | CC BY-NC 4.0: non-commercial use only | Off until the researcher switches it on |

Only the skills that ARF lists from a library are handed out. If `arf skills show` says a library is switched off, tell the researcher in one sentence what it would add and that they can switch it on under Settings on the Research Framework page. Do not look for its text in another way.

## Choose an individual text skill

The built-in methods are available after setup. Check `arf skills catalog --phase idea` (or the corresponding phase) when a task needs more detail. Check the publisher, version, source toggle and purpose. **Download text** caches only the reviewed documents. **Install skill** makes the selected guidance available to the team. The code, tools, servers and scripts mentioned by a source use the study's existing approvals. The two directory and article links point to upstream publishers for verification.

Within an active study with a confirmed brief, `arf skills show SKILL --required "specific missing capability"` retrieves one reviewed text skill needed for the task and records its revision and hash. For nice-to-have guidance, offer the skill in **Settings → Research skills**. Use existing checked methods when they suffice. Respect switched-off sources and supplied licence terms.

## Which skill for which step

The ids below are those of `arf skills show`. Skills marked (off) are in a library that is off by default.

| Step | First read | Then, as needed |
|---|---|---|
| Stage 1: problem and literature | `arf guide problem-and-gap` | `literature-review`, `paper-lookup`, `citation-management`, `hugging-science` (datasets and models); `litreview` (off), `deep-research` (off) |
| Stage 2: claims | `arf guide claims` | `hypothesis-generation`, `scientific-brainstorming`, `scientific-critical-thinking` |
| Stage 3: design | `arf guide experiment-design`, `arf guide statistics` | `experimental-design`, `statistical-power`, `statistical-analysis`; for language models and retrieval: `arf guide llm-evaluation`, then `arf skills find evaluation`; `rag-architect` (off), `agentic-evaluation-framework` (off) |
| Stage 3: review protocol | `arf guide systematic-review` | `literature-review`; `sr-screener` (off) |
| Stage 4: code | `arf guide reproducibility` | The skill of each tool in the plan: `arf skills find WORDS`, for example `transformers`, `scikit-learn`, `torch-geometric`, `stable-baselines3`, `polars`, `optimize-for-gpu`; `tdd-guide` (off), `focused-fix` (off) |
| Stage 5: runs and analysis | `arf guide statistics` | `statistical-analysis`, `exploratory-data-analysis`, `shap`, `umap-learn`, `statsmodels`, `pymc` |
| Stage 6: freeze and audit | `arf guide freeze-and-audit` | `scientific-critical-thinking` |
| Last stage: paper | `arf guide paper-writing` | `ai-research-writing-skill`, `scientific-writing`, `scientific-visualization`, `matplotlib`, `seaborn`, `venue-templates`, `citation-management`; `academic-paper` (off) |
| Reviews | `arf guide reviewing` | `peer-review`, `scholar-evaluation`, `scientific-critical-thinking`, `statistical-analysis`; `academic-paper-reviewer` (off) |

The first library has many more tool skills. Search it by the name of the tool.

## When a skill and ARF disagree

ARF comes first. In particular:

- A skill that runs its own pipeline of agents, or its own stages and gates, gives you methods and checklists. The stages, the reviews and the decisions stay those of ARF.
- A skill that writes a whole paper from a repository still writes only what the claim audit allows.
- A skill that says to go on without asking is not followed in that part. A skill that says this in its main file is held back by the kernel.
- A skill marked "changed since ARF listed it" may be used. Read it with more care and say in your report that you used it.
