# Third-party notices

## Optional local retrieval

The optional LSA engine calls [scikit-learn](https://github.com/scikit-learn/scikit-learn) through the public TF-IDF, TruncatedSVD and cosine similarity APIs. The user environment supplies this dependency. The release archive contains no scikit-learn source, weights or binaries.

## Study action controls

The browser bundle uses Astryx Core 0.7.18, React and React DOM 19.3.1, and StyleX. The related MIT notice is in `tools/ui/LICENSES.txt`. Researchers receive prebuilt assets.

- Astryx, copyright 2026 Meta Platforms, Inc. [Source](https://github.com/meta/astryx)
- React, React DOM, the React scheduler and StyleX, copyright Meta Platforms, Inc. and affiliates. [React](https://github.com/facebook/react), [StyleX](https://github.com/facebook/stylex)
- MLflow 3.18.0 is an optional local install under Apache-2.0. [Source](https://github.com/mlflow/mlflow)

## AI Research Skills Library

- Source: https://github.com/Orchestra-Research/AI-Research-SKILLs
- Copyright (c) 2025 Claude AI Research Skills Contributors. MIT License.
- Version that this framework was reviewed with: release 1.7.2, commit `773a52944ba4747a18bd4ae9ade53fff041adcbc` (15 June 2026).

How this framework uses it:

1. **It downloads the library, it does not contain it.** The installer fetches the newest version to `~/.adaptive-research-framework/packs/ai-research-skills`, and the framework keeps it up to date by itself unless the researcher turns that off. The library's own licence file comes with it. `src/arf_kernel/pack.json` holds the commit and the hash of each skill file at the reviewed version, so that later changes can be marked.
2. **Parts adapted from it,** rewritten for this framework:
   - The format of claims and experiments in `src/arf_kernel/claims.py` follows the Agent-Native Research Artifact schema (`22-agent-native-research-artifact/compiler/references/ara-schema.md` and `validation-checklist.md`).
   - The checks in `plugin/agents/evidence-verifier.md`, `red-team.md`, `adjudicator.md` and `design-reviewer.md` follow the review dimensions of the ARA rigor reviewer (`22-agent-native-research-artifact/rigor-reviewer/`). This framework uses the checks and not the scores or grades.
   - The rule never to write a reference from memory follows `20-ml-paper-writing/ml-paper-writing/SKILL.md`.
   - Writing the expectation before a run, and recording results per run, follow ideas in `0-autoresearch-skill/SKILL.md`.
3. **Parts not used:** the skill `autoresearch` is never handed to an agent, because it tells the agent to work without the researcher. Any other skill whose text does the same is held back too. The skill `ara-research-manager` is not used, because the kernel keeps the record.

The MIT License text of the library:

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

The library's skills name other tools and libraries, each under its own licence. Its conference templates carry the terms of their conferences. Whether a paper cites or thanks the library is the researcher's decision.


## Further skill libraries (from version 0.6.0)

For each library below the same holds:

1. **This framework downloads it; it does not contain it.** Nothing of these libraries is in the framework's own files. The framework fetches, to `~/.adaptive-research-framework/packs/NAME`, only the folders of the skills listed here, and the library's licence file with them. `src/arf_kernel/libraries.json` holds the commit and the hash of each listed skill file at the version that was looked at, so that later changes can be marked.
2. **A skill is handed to the team as text to read.** No hook, server, agent or script of a library is loaded or run by this framework. A script or an install that a skill describes runs only as a run that the researcher allowed.
3. **No text of these libraries was copied into this framework.** The guides in `plugin/skills/research/references` were written for this framework. The form of the skill folder (a short main file, references, templates, examples, test scenarios) follows Anthropic's public guide "Skill authoring best practices".
4. **What "looked at" means.** For the listed version, the builder read the description and the section headings of every listed skill, searched every listed skill file by program for text that tells an agent to work without the researcher (none was found) and for paid services and API keys (found in some, as optional steps; the framework tells the team to ask the researcher first), and read one skill in full (`ai-research-writing-skill`). The builder did not read every listed skill in full and did not run any script of a library.

### Scientific Agent Skills (K-Dense)

- Source: https://github.com/K-Dense-AI/scientific-agent-skills
- Copyright (c) 2025 K-Dense Inc. Licence: MIT License. On by default.
- Version looked at: commit `4c84072e38c381581b8217a314211d24cc20a4d3` (30 November 2026).
- Skills taken (32 of 177): `hypothesis-generation`, `scientific-brainstorming`, `literature-review`, `paper-lookup`, `citation-management`, `hugging-science`, `experimental-design`, `statistical-power`, `scientific-critical-thinking`, `statistical-analysis`, `exploratory-data-analysis`, `scikit-learn`, `transformers`, `torch-geometric`, `stable-baselines3`, `shap`, `umap-learn`, `aeon`, `pymc`, `pymoo`, `statsmodels`, `polars`, `dask`, `networkx`, `optimize-for-gpu`, `scientific-writing`, `scientific-visualization`, `matplotlib`, `seaborn`, `venue-templates`, `peer-review`, `scholar-evaluation`.
- Not taken: the skills for biology, chemistry, medicine and other fields outside AI and ML research, and the skills whose main step is a paid service.
- Individual skills name tools and data sources under their own licences.

### AI Research Writing Skill

- Source: https://github.com/jin-s13/ai-research-writing-skill
- Copyright (c) 2026 Sheng Jin. Licence: MIT License. On by default.
- Version looked at: commit `e8b5de964737350757b5b17d8a658a22943c9595` (19 October 2026).
- Skill taken: `ai-research-writing-skill` (the whole repository is one skill).

The MIT License text given above for the first library is also the licence text of these two libraries, each with its own copyright line.

### Claude Skills Library (borghei)

- Source: https://github.com/borghei/Claude-Skills
- Copyright (c) 2025-2026 Amin Borghei. Licence: MIT with the Commons Clause ("Commons Clause License Condition v1.0 + MIT"). **Off by default.**
- The Commons Clause takes away the right to sell the software: it may not be part of a product or a paid service whose value comes substantially from it. For this reason the framework does not download this library unless the researcher switches it on under Settings, and the page shows the limit before it does.
- Version looked at: commit `0337fda04757d4454db974e3d8f81d0fae31664e` (24 November 2026).
- Skills taken (10 of 404): `litreview`, `statistical-analyst`, `senior-data-scientist`, `agentic-evaluation-framework`, `agent-harness`, `rag-architect`, `llm-cost-optimizer`, `tdd-guide`, `focused-fix`, `ai-security`.

### Academic Research Skills

- Source: https://github.com/Imbad0202/academic-research-skills
- Copyright (c) 2026 Cheng-I Wu. Licence: CC BY-NC 4.0 (Creative Commons Attribution-NonCommercial 4.0 International). **Off by default.**
- The licence allows non-commercial use only, and asks for attribution. For this reason the framework does not download this library unless the researcher switches it on under Settings, and the page shows the limit before it does.
- Version looked at: commit `2adf26d3dd86e79daee0cf2df49b85bb8e5ae7dc` (2 December 2026).
- Skills taken (4 of 5): `deep-research`, `sr-screener`, `academic-paper`, `academic-paper-reviewer`. These skills describe their own teams of agents and their own stages. Inside this framework they are read for their methods and checklists; the stages, reviews and decisions stay those of the framework.

Whether a use is "commercial" or a "sale" under the last two licences is a legal question about the researcher's own situation. This framework does not answer it. It keeps both libraries off until the researcher decides.

## Individual research skill catalog

The catalog pins every offered text file and its associated notices by source revision and SHA-256. The app copies them as guidance into its text cache on use. File paths and links to the exact revisions are recorded in `src/arf_kernel/skill_sources.json`. Keep the notices with the cached texts.

| Source | Text usage and attribution |
| --- | --- |
| [Orchestra Research](https://github.com/Orchestra-Research/AI-Research-SKILLs) | Systems writing guidance, MIT. The [Hugging Face article](https://huggingface.co/blog/AmberLJC/ai-research-engineering-skills) points to this library. |
| [Firecrawl](https://github.com/firecrawl/AI-research-SKILLs) | ML writing guidance from the Orchestra fork, MIT. |
| [NVIDIA](https://github.com/NVIDIA/skills) | RAG result analysis documentation, CC BY 4.0 per the repository's documentation terms. |
| [Kalaris Labs](https://github.com/kalarislabs/research-agent-skills) | Citation verification and literature review text, MIT with the noted upstream notices. |
| [qcmuu](https://github.com/qcmuu/AI-Research-Skills) | Haystack workflow reference, MIT. Software dependencies mentioned in the text retain their own terms. |
| [Wenyu Chiou](https://github.com/WenyuChiou/ai-research-skills) | Literature review example and source verification documentation, MIT. |
| [SkillsMP](https://skillsmp.com/) | Directory for discovering skill sources. Each source repository supplies its own licence and provenance. |

## Python FileLock 3.20.3

The synchronous lock modules in the kernel's _filelock directory are unmodified from https://github.com/tox-dev/filelock/tree/3.20.3 under the Unlicense. The license accompanies the modules. ARF supplies the package marker. These are the upstream Git blob IDs.

- LICENSE  cf1ab25da0349f84a3fdd40032f0ce99db813b8b
- src/filelock/_api.py  8fde69a0fef7badcc123d17735cd784a99baed52
- src/filelock/_error.py  f7ff08c0f508ad7077eb6ed1990898840c952b3a
- src/filelock/_util.py  c671e8533873948f0e1b5575ff952c722019f067
- src/filelock/_unix.py  07d7ee91b6c3b025bc139ed649fda06550b47b37
- src/filelock/_windows.py  c6e423b2ee0208619027dde5fcbd27246f4a1e81
