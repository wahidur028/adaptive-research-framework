# How to build and change a skill in ARF

For the builder, human or agent. It holds for this repository as it is. It follows the second reviewer's contract of 2 December 2026 (`received-2026-12-02/`) where that contract fits the code here, and Anthropic's "Skill authoring best practices".

## 1. What a skill is in ARF, and what it is not

| Layer | It owns | It cannot do |
|---|---|---|
| Kernel and guard | The stage, the recorded decisions, what is allowed, the budget, the reviews | Decide that a claim is true |
| Agent file | A role, its limits, which procedures load with it | Accept its own work |
| Skill | How to do one kind of task: procedure, guides, templates, examples | Give a permission, pass a gate, or turn a planned test into evidence |
| Evidence and review | Sources, code, runs, proofs, findings | Promise that a paper is new or will be accepted |

A changed sentence in a skill is an instruction. It is not enforcement. Say which of these four a control is: **instructed** (a skill says it), **checked in form** (a program checks structure), **executed** (it ran, and the output was read), **reviewed** (a separate role judged it).

## 2. When to add a skill

Write one sentence that names the recurring failure the skill is for. Examples: a gap claim from one search; a baseline with a smaller tuning budget; a number in the paper that no run produced; a handoff that loses open findings. If you cannot write that sentence, do not add the skill.

Prefer a guide inside an existing skill to a new skill. "Be rigorous" is not a procedure: name the action and the output that someone can inspect.

For a skill from outside: read its `SKILL.md`, the files it points to, its scripts, its dependencies and its licence. Record the address, the date and the commit. Look at what it would do besides the task: uploads, paid services, installs. A star count is not evidence.

## 3. The folder

```
plugin/skills/NAME/
  SKILL.md        name, description, purpose, inputs, procedure, outputs and checks, failure and stopping
  references/     detail that is read only when needed, one level deep
  assets/         templates and forms: structure, never made-up results
  examples/       small filled files, each marked as invented
```

- No programs, symbolic links, hooks, servers or agents inside a skill. A Markdown link leads to a file in the same skill, and a link to a heading finds that heading; the checker follows both. A picture holds no script, handler or link. A deterministic helper belongs in the kernel as an `arf` command with tests (`arf check`, `arf stats`, `arf have`).
- **No test scenarios inside a skill.** They hold the expected behaviour, and a team that can read the answer is not tested. They live in `evals/skills/NAME/`, which the installer does not copy.
- The core stays under 500 lines. The limit is an aid for editing, not a measure of quality.
- One statement of each rule. A guide is the place for detail; a core points to it with `arf guide NAME` and says when to read it.

### A package that comes from the owner

The owner's own packages (`academic-writing` since 0.7.1) are not ARF's to edit. For such a package:

1. Unpack the archive into an empty folder outside the repository. Read every file. Take the hash of each file before anything is copied.
2. Copy the folder to `plugin/skills/NAME/` unchanged: no file added, none removed, none reformatted. Its own folder names stay (`templates/` beside `references/`, for example).
3. In `tools/check_local_skills.py`, add it to `SKILLS` with `"received"`: the aggregate hash of the package as it came. The checker then holds the package to that hash and does not lay the house form of section 5 on it. Of an `agents` folder it lets in one file, `openai.yaml`: settings for another host, no agent of Claude Code.
4. Put the per-file hashes into a test (`tests/unit/test_writing_package.py` is the model).
5. Where the package and ARF's rules can differ, the file of the agent that loads it says which one wins. The record and the claim audit always win over a procedure for style.
6. If its text files should be reachable without knowing where the plugin is installed, hand them out by name from the kernel (`guides.WRITING`, `arf writing`).

A new version of the package from the owner replaces the folder and the hash. A change that the builder would like goes to the owner as a request, not into the folder.

## 4. The front matter

`name` and `description` only. The name is the folder name: lower case, hyphens, at most 64 characters. Write the description as a folded text, because a strict YAML reader refuses a plain value that has a colon followed by a space:

```yaml
---
name: scientific-evidence
description: >-
  Check whether the central claims of an ML or AI study match the papers, the
  derivations and the recorded results behind them. Use for ... Do not use it
  for wording changes, for training a model or to pass a gate.
---
```

The description says what the skill does, when to use it, and what it is not for. Never add `allowed-tools`, hooks or a permission field.

## 5. The parts of a core

Purpose and boundaries (the output, who gets it, which decisions belong elsewhere). Inputs (the minimum that makes the task valid). Procedure (ordered steps with an observable result). Outputs and checks (what the next team receives; a checklist; no new artifact kind). Failure and stopping (what to do when evidence, a tool or agreement is missing; stop the blocked part only). Supporting guides (each with when to read it).

## 6. Binding a skill to an agent

Claude Code loads the full text of the skills that an agent names in its front matter:

```yaml
skills:
  - arf:research-handoff
  - arf:experiment-design
```

Its documentation says that a name that is missing is skipped with a note in the debug log only. So every agent file also says, under "Your procedure", what to do when the text is not there. The bindings are the table `SKILLS` in `tools/check_local_skills.py`; the checker compares it with the agent files. A plugin agent ignores `hooks`, `mcpServers` and `permissionMode`; the checker refuses them anyway.

**Not shown:** that a real session loads these skills under these names. The builder has no signed-in Claude Code.

## 7. The catalog

`plugin/skill-catalog.json` holds, for each bundled skill, its origin, its bindings, the hash of each file and one hash over all of them. Steps:

1. Change the skill.
2. Read the difference.
3. `python3 tools/check_local_skills.py --write`
4. `python3 tools/check_local_skills.py` must pass. The release check runs it.

The catalog is not signed. It shows what was released, not that it can be trusted, and not that an agent used it. The kernel's record of a study notes which **guide** a team was given (`arf guide NAME` inside a study writes a `skill.use` line with the hash of the text) and which **library skill** (`arf skills show`). It cannot note a skill that the host preloaded.

For a study that is under way: a changed wording needs nothing; a changed method, tool or acceptance rule is a change to the study and goes through `arf change request`.

## 8. Checks, in four layers

| Layer | What | How here | What it shows |
|---|---|---|---|
| A Structure | Front matter, links, bindings, hashes | `python3 tools/check_local_skills.py`, `tests/unit/test_local_skills.py`, `test_skill_folder.py` | The package is well formed |
| B Deterministic | Every `arf` helper, with wrong input | `test_stats.py`, `test_have.py`, the removed-safeguard check | The helper does what it says |
| C Development behaviour | The scenarios in `evals/skills/`, each in a fresh session with the task and the raw input only | **Not run yet.** Needs a signed-in host | What an agent does with the skill on these cases |
| D Comparison | The same tasks with the earlier and the new version, same model, tools and budget | `docs/skills/EVALUATION_PLAN.md`. **Not run yet** | Whether the work got better |

A check that was not run is written as "not run". A text search is not a replacement for a test that could not start.

## 9. What to say at the end

The strongest sentence that the evidence carries. "The bundled skills and their bindings pass the structural check." "Loading in a live Claude Code session is not tested." Never "the system is now scientifically reliable".
