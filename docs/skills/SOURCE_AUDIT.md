# Source audit for the skills of this version

Date: 2 December 2026. What was looked at, how far, and what was taken.

## Techniques

| Source | Looked at | Taken |
|---|---|---|
| Anthropic, "Skill authoring best practices" (https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) | The page, fetched | Short core, references one level deep, contents in long files, checklists, templates, examples, scenarios |
| Claude Code documentation: sub-agents (https://code.claude.com/docs/en/sub-agents) and plugin components (https://code.claude.com/docs/en/plugins/components) | Both pages, fetched on 2 Dec 2026 | The `skills` field of an agent loads the full text of the named skills; a plugin agent supports it; a missing name is skipped with a debug note only; a plugin skill is named `plugin:folder` |
| ASD-STE100 Simplified Technical English, Issue 9 (https://asd-ste100.org) | One web search: the standard's own site for its issue and the count of its rules and words, and encyclopedia summaries of its writing rules; **not the standard's full text and not its dictionary** | For texts that ask the researcher to decide: at most 20 words in a sentence, one instruction in a sentence, the active voice, simple tenses, one word for one thing |
| The second reviewer's contract and report (`received-2026-12-02/`) | Both documents, in full | See the next table |
| The owner's package `academic-writing` (archive of 2 Dec 2026, 21:49, SHA-256 `5ad321ab...757f77`) | All 15 files, in full, before the copy | The whole package, byte for byte, as `plugin/skills/academic-writing/`. Its three web links (the ASD-STE100 overview and two pages of the APA style guide) are named by the package as background; the builder did not open them |
| The second reviewer's record `PATCH_VERIFICATION.json` (2 Dec 2026, 21:49) | In full | Nothing for the product. It names the patch (481,311 bytes, SHA-256 `2357d618f654e74100a0193233ee7809249a9b08b351cbb2be5697e3fdc193a7`) and four commands run in the reviewer's workspace. None can be repeated here without the patch |

## The second reviewer's feedback, point by point

| Point | Decision | Why |
|---|---|---|
| Apply the patch `ARF_0.5.5_Project_Update.patch` | **Not done** | The patch was not supplied, on 2 Dec at 20:13 and again at 21:49, when the reviewer's record about it came in its place. The repository was at 0.6.0 and is at 0.7.1, newer than the snapshot the patch was made from; the contract itself says to reconcile and not to overwrite. The product does not need the patch: what the contract asked for was built from the contract. |
| Bundle the owner's `academic-writing` | **Taken in 0.7.1**, byte for byte | The package came on 2 Dec at 21:49. The writing team preloads it as `arf:academic-writing`, as the contract's section 9 shows. `agents/openai.yaml` stays in it, as the contract says: settings for another host. |
| Bundle the owner's `academic-research-presentation` | **Not done** | The package was not supplied. The writing team says so in its own file. The catalog lists it as expected and absent. |
| Five focused procedures, preloaded by the agents | **Taken**, written new here | Turns "read the guide" from an instruction into text that the host loads. Names as in the report: `research-handoff`, `scientific-evidence`, `experiment-design`, `research-code-validation`, `adversarial-review`. |
| A handoff contract (work order, return report, four states, bounded repair) | **Taken** | Nothing in 0.6.0 said how a task and its open points cross from one context to the next. |
| Four instruction conflicts (study type, kind of evidence, run commands, blueprint wording) | **Taken**: all four were real in this repository | Found in the agent files and the skill by reading them after the report named the kinds. |
| Front matter that a strict YAML reader accepts | **Taken** | Three files had a colon and a space in a plain value. Claude Code read them anyway on the owner's machine; a stricter reader would drop the description. |
| No expected answers inside runtime skill resources | **Taken** | The eight scenarios moved from the skill folder to `evals/skills/research/`, which the installer does not copy. |
| A catalog with file hashes and a structural checker | **Taken**, with one difference | The checker is `tools/check_local_skills.py` and its tests are in `tests/unit/test_local_skills.py`, with the other tests, under pytest. |
| Four layers of validation; say "not run" for what was not run | **Taken** as the form of `AUTHORING.md` and of the release notes | |
| A matched comparison before any claim of improvement | **Taken** as `EVALUATION_PLAN.md` | Not run. |
| Record of local skill use | **Taken further** | `arf guide NAME` inside a study now writes which guide, and which text of it, a team was given. A preloaded skill still leaves no line. |
| The sources named in the report (Matt Pocock's skills, Superpowers, Hugging Face skills, the NeurIPS checklist, three benchmark papers) | **Not looked at by the builder** | The builder read the report's account of them, not the sources. Nothing in this repository cites them as inspected. |

## Libraries

See `THIRD_PARTY_NOTICES.md` for the five skill libraries, their commits and licences, and the plain statement of how far each was read.
