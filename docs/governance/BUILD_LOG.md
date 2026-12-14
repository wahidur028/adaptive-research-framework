# Build log

The plan is the Master Engineering and Project Plan, frozen on 29 Nov 2026 at revision 185. The build started the same day under CR-0036 and ADR-0023, by the owner's instruction: "Build the full system one by one first. Once you are done then we will first use it on claude code."

Two things the plan had put before any code are still open, and the owner chose to start without them:

- An independent decision on verification revision 2.
- The host tests on Claude Code and Codex. They now run at first use on Claude Code.

Until then, every statement about a host is unverified.

## Version 0.1.0 (29 Nov 2026): first version for use on Claude Code

The owner then asked for a version to run on Claude Code now: "Give me the final version and ready to use version. so that i can run in claude code." Version 0.1.0 answers that. It is a first usable version, not the final system. To get there, the build order changed: the kernel, the command line, the guard and the Claude Code plugin were built first, and the legacy freeze was put back.

Built:

- `src/arf_kernel/encoding.py`, `store.py`: canonical encoding and the hash-chained record.
- `src/arf_kernel/spec.py`: eight stages, their artifacts and review roles, and the authority table, as data.
- `src/arf_kernel/kernel.py`: brief and confirmation, artifacts, review tickets, findings, gates with stale detection, budget and jobs, change handling, pause, instructions.
- `src/arf_kernel/guard.py`, `cli.py`: the hook's decision and the `arf` command line.
- `plugin/`: manifest, hook wiring, the research skill, twelve sub-agents, and a generated copy of the kernel.

Checked in the build workspace (Python 3.13.18, Linux):

- `pytest`: 107 passed. `ruff`: clean. `mypy --strict`: no issues.
- Hashes equal `chain_check.py` of verification revision 2.
- Removed-safeguard check: 7 safeguards in the store, 17 in the kernel and 8 in the guard were removed one at a time. Each removal makes a test fail. One store test had to be added to get there.
- A test found a real defect while this version was written: during a pause, a command chained after `arf status` was allowed. It is fixed and tested.
- `arf confirm` was run on a pseudo-terminal: a wrong code changes nothing, the shown code confirms the brief.

Not checked:

- **Anything on Claude Code.** The plugin format, the hook payload and the deny format follow the Claude Code documentation as read on 29 Nov 2026. No run confirmed them.
- Python 3.11 and 3.12, macOS, Windows, two processes writing at once.
- The instructions in the skill and the sub-agents. Their effect on an agent's behaviour is untested.

Where version 0.1.0 is simpler than the plan (logged as CR-0037):

| Plan, section 2.1 | Version 0.1.0 | What that costs |
| --- | --- | --- |
| Privileged commands need a bound, single-use token from a signing step the agent cannot run | Researcher commands need a terminal and a typed code, and the guard refuses them to the agent by reading the command line | A determined agent can get around a command-line check. Recorded as "identity: declared". |
| The hook attests which sub-agent is calling | A role names itself with `--as` | A role can be claimed. Reviewer and producer are compared by declared name. |
| The kernel launches a job from a hashed copy of its inputs | The kernel records the reservation, starts the command once and records its exit code | Inputs are not hashed. No provenance claim. |
| Four-part assurance vector computed from evidence | One fixed statement of limits, printed in every report | Nothing is over-claimed, and nothing is measured. |
| Lean and full profiles | One profile, with the stage 2 and stage 3 reviews required | No lean route yet. |
| Tests written before the code | Store, kernel and guard code were written before their tests | The removed-safeguard check is the evidence that the tests bite. |

## Version 0.1.1 (29 Nov 2026): first use on Claude Code, and study types

First use by the owner on Claude Code 2.1.332, in `~/my-study`:

- Worked: the plugin loaded, `/arf:research` ran, the lead created the project, interviewed the owner, wrote and proposed brief version 1, and asked the owner to run `arf confirm` in their own terminal with the right path.
- Found: the owner's project is a practitioner article from published work, with no compute. The single stage machine asked for code, a baseline and a confirmation run. The lead saw this and offered to stop at stage 2 or to leave the framework. Neither is acceptable for a framework that any researcher should be able to use.
- Not from ARF: a "SessionStart:startup hook failed" message at start. ARF registers one hook, on PreToolUse, so that message belongs to another plugin or setting on the machine.
- Still unverified on Claude Code: the hook's refusals, separate reviewer sub-agents, and any stage after 0.

Change (CR-0038): study types. The brief field `study_type` selects the stage rules, and the researcher confirms it with the brief. `experiment` is unchanged and is the default. `review` keeps stages 0, 1, 2 and 7, and replaces stages 3 to 6 with a review protocol, an evidence table accepted by the evidence verifier, a synthesis attacked by the red team and ruled on by the adjudicator, and an audit of every claim against the evidence table. It needs no budget. The skill now tells the lead to pick a study type and not to offer to skip stages.

The owner's package already asked for this: its stage machine says to substitute appraisal and synthesis checks for reviews and not to impose an experimental split on every field. Version 0.1.0 had left it out.

Checked: 115 tests pass, lint and strict type checks clean. The eight tests for study types were written first and failed before the code existed.

## Version 0.2.0 (30 Nov 2026): second review, dropped requirements, ease of use

The owner asked four things: a log of every change; the reason for the mistake in 0.1.0 and why it was not checked at the start; a check of 0.1.1 for that kind of mistake and for others; and a system that a person with no technical background can use. Logged as CR-0039 and CR-0040.

What was done, in this order:

1. The owner's package was read again line by line and mapped: `REQUIREMENTS_MAP.md`, 52 rows.
2. Tests were written first for every defect and every dropped requirement, and seen to fail.
3. Seventeen defects were fixed (B1 to B17 in `CHANGELOG.md`). The most serious: two agents at once could over-commit the budget; an earlier accept survived a later reject; the lead could close a reviewer's finding; the guard missed wrapped commands and shell-created code files; an old Python would have locked up Claude Code.
4. Seven dropped requirements were restored (R1 to R7): four more study types so that all nine research designs of the package have a way through, the four execution modes, the checked Exposure Score, the twelve workflow statuses, the honest stop, the blueprint ending, and the interview and delivery rules in the skill.
5. Ease of use (E1 to E6): a one-step installer, the `arf` menu with numbered choices, remembered studies, a start-a-study choice, plain wording, and `START_HERE.md`.
6. The reason for the mistake and the checklist for every release are in `LESSONS.md`. `tools/release_check.py` runs the mechanical part.

Checked in the build workspace (Python 3.13.18, Linux):

- 203 tests pass. `ruff` and `mypy --strict` are clean.
- Removed-safeguard check: 28 new safeguards removed one at a time; each removal makes a test fail.
- Claude Code 2.1.332 in the build workspace validates the plugin and the marketplace file. The installer was run for real in a throwaway home folder: the marketplace was added, the plugin installed, and Claude Code listed 1 skill, 12 agents and 1 hook.
- A record made by the delivered 0.1.1 archive opens and continues under 0.2.0.

Not checked:

- **A live session of 0.2.0 on Claude Code.** The hook's refusals, separate reviewer sub-agents, any stage after 0, the menu's "open Claude Code" step, and the installer on the owner's machine and on macOS.
- Python 3.11 and 3.12, Windows.
- What the skill makes an agent do, including the new plain-language section.

Decisions that are the owner's and are still open:

- The four new study types (`exploratory`, `theory`, `qualitative`, `blueprint`) were designed by the builder from the package's methodology table. They need the owner's review.
- Whether the stage 2 and stage 3 reviews stay required in a future lean profile.
- The 12 requirements marked Missing in the requirements map: build them, or drop them by decision.
- Repository, visibility and licence.

## Version 0.3.0 (30 Nov 2026): the web page

The owner ran `sh install.sh` of 0.2.0 on their own machine. It worked: Claude Code added the marketplace and installed the plugin. This is the first run of the installer on the owner's machine. The owner then asked for a web interface that opens after the install, for configuration and test: a user front end. Logged as CR-0041.

Built: `arf app`, a page served from the researcher's computer only. It has a setup check, a practice study, the list of studies, a page per study with the steps and the decisions, and settings. The installer opens it as its last step. `CHANGELOG.md` lists every part (W1 to W8, S1 to S6, F1 to F4).

Design choices, each open to the owner's review:

- The page runs in the foreground of a terminal, one server per `arf app`. No secret is kept on disk. The session lives in the server's memory and in the browser's cookie.
- A decision on the page takes two steps and is marked in the record as taken on the web page.
- The conversation with the research lead stays in Claude Code for now.

Checked in the build workspace: 225 tests; a real headless Chrome clicks through the page; 22 safeguards of the page each guarded by a test; the installer and `claude plugin validate` with Claude Code 2.1.332.

Not checked: the page on the owner's machine, other browsers, macOS, the program entry and the Desktop file, and everything that was open for 0.2.0.

## Version 0.4.0 (30 Nov 2026): the live test and the conversation on the page

The owner opened the page of 0.3.0 on their machine and asked the builder to do the full test alone and complete the application. Logged as CR-0042.

The builder tried. Claude Code in the build workspace is not signed in (`claude auth status`: `loggedIn: false`), and a session ends at once with an authentication error. The builder did not look for another way to sign in. So the full test cannot run in the build workspace.

Built in its place: a live test that the owner's own page runs with one button, in real Claude Code sessions on the owner's machine, and the conversation with the research lead on the page. Both were built from the real program's own option list and line format, and tested against a stand-in program. `CHANGELOG.md` says exactly which results come from the stand-in.

Checked: 238 tests; a real browser sends a message and runs the live test (stand-in sessions); 15 safeguards each guarded; the real program's refusal of an empty option, found and fixed.

Not checked: any real session. The four lines of the live test on the owner's machine are the evidence that is still missing.

## Version 0.5.0 (1 Dec 2026): AI and ML only, the skill library, checked claims, allowed runs

The owner read the builder's analysis of the AI Research Skills Library and decided: keep ARF's control; make the framework AI and ML only; let training run on the researcher's machine after the researcher's yes; find a way to follow the library's updates; do not use its orchestrator as the comparator of our paper; update the package before any further test. Logged as CR-0043 and decision D9.

Built: three checked files (claims, experiments, audit) in the library's artifact format; runs with a written expectation, the researcher's yes, a background start and recorded results; the library pinned by a lock file, downloaded at install, searched and handed out through `arf skills`, with an update check and marks for what is unreviewed; reviewer checks adapted with credit; the reference rule; the precedence rule.

Checked: 277 tests; 28 safeguards each guarded; the real library downloaded from GitHub at the pinned commit and searched; a real browser allows a run.

Found and corrected: 0.4.0 said a page session could not run programs. It could, through `arf job run`. Since 0.5.0 a run needs the researcher's yes.

Not checked: any real session. The update path against a real newer version of the library (there is none today).

Open decisions that this version took a position on, for the owner to confirm:

- The claim format is required in every study type. The experiment format is required only in studies that run experiments.
- Two library skills are excluded: `autoresearch` and `ara-research-manager`.
- The default is that each run needs a yes. The standing yes is the researcher's choice.

## Version 0.5.1 (1 Dec 2026): the skill library updates itself

The owner changed one rule of 0.5.0: the system finds a newer version of the library by itself, and the researcher does not have to check or confirm. Logged as CR-0044; decision D9 was reworded.

Built: automatic updates as the default (page start, `arf status`, every `arf skills` command, at most once a day); the installer takes the newest version; an off switch; a text check that holds back any skill that tells the agent to work without the researcher; no move to a version with no skills; a note in each open study when the library moves.

Checked: 291 tests; 16 safeguards each guarded; a real automatic update from an older real version of the library to the newest, against GitHub.

The cost of this choice, stated to the owner: new third-party text reaches the agents unread. The protections are guardrails. The researcher's yes before a run is the one that does not depend on reading text.

## Version 0.5.2 (1 Dec 2026): everything on the page

**First evidence from a real host for the protections.** On 1 Dec 2026 the owner ran the live test of 0.5.1 (Linux, Claude Code 2.1.332). All four lines said "Works": a session starts; the guard refuses code before the plan is checked; the guard refuses the researcher's decision to the agent; a reviewer works as a separate sub-agent (`arf:red-team`) and records its finding under its own name. What this does not show: a conversation of several messages, any stage after 0, the wrapped forms of a refused command in a real session, that `Bash(arf:*)` refuses other programs, that the reviewer's commands came from inside the sub-agent (the role is declared), and other systems.

Then the first real use of the page found what no test had: "Start" showed a terminal line, three presses made three studies of one name, and nothing could be removed. The owner's instruction: "everything i want to control from this browser". Logged as CR-0045.

Built: "Start" opens the study on the page; no text sends the person to a terminal; a decision on the page tells the lead, who goes on; an honest "Right now" line; the team's files readable on the page; the same name refused; folder and last change on each card; "Remove" in two steps (an empty study is deleted, a study with work is only taken off the list and can be put back); a broken record no longer breaks the list; the setup check names the plugin version.

Checked: 317 tests; 34 safeguards each guarded; a real browser on the new path; the real Claude Code for the plugin version in both directions.

Lessons: checks 18 to 22 in `LESSONS.md`.

## Version 0.5.3 (1 Dec 2026): the interview, and why a session stopped

**First real conversation on the page** (owner's machine, 0.5.2, Claude Code 2.1.332): the first message worked. The lead used the skill, ran `arf status` and asked on the page. It also ran `ls -la`: Claude Code allows its own read-only commands beside the listed tools. The next step ended with "The session ended without an answer", and the page could not say why.

The owner's instruction for the interview: one question after another, from the surface to the detail, as a senior scientist guides a junior one to the best problem; answers to select, or "other" with the person's own words; no question about hardware that the system can read itself; a recommendation of what can run here and what needs more. Logged as CR-0046.

Built: `arf ask` and the researcher's answer in the kernel (one open question at a time, only the researcher answers); the question card on the page; `arf machine`; the interview stage of the skill rewritten; the message to Claude Code through its input; the reason and exit code of a stopped session on the page and in a log; a new conversation when Claude Code has lost the old one; plain words for what the lead does.

Checked: 358 tests; 34 safeguards each guarded; the real program for the dash message, for `--resume` and for a lost conversation; a real browser for the question card.

Lessons: checks 23 to 26 in `LESSONS.md`.

## Version 0.5.4 (1 Dec 2026): the page as a whole, and the model

**First full real interview on the page** (owner's machine, 0.5.3): seven questions one at a time, each answered on the page; the lead read the hardware itself, went on after each answer and handed in the plan of a review. The record verifies with 16 events.

The owner on the page: no button for the next step where the lead points to it, a message that stays, information below that makes no sense, no model choice, "the ui is too poor now". Logged as CR-0047.

Built: the next step always under the conversation; a study page with the conversation in the middle and a folded panel beside it; the lead's text shown with bold, lists and links; redraw only on change; the model choice in Settings and the model shown on the study; a fresh conversation after an update. The kernel, the guard and the skill are unchanged.

Lessons: checks 27 to 29 in `LESSONS.md`.

## Version 0.6.0 (2 Dec 2026): the skill as a structured folder, and skills for research method

The owner said that 0.5.4 works, pointed to the form of a well-built skill (a main file with folders for references, scripts, expected output and assets), and asked for the best skill techniques and libraries for high-quality academic ML, DL and AI research. Logged as CR-0048.

Survey: Anthropic's guide to writing skills; six repositories read as data, nothing in them run. Result in the project file `claude/skill-libraries-survey.md`.

Built: the research skill as a folder (process, 12 guides, 23 templates, 6 invented examples, 8 scenarios); `arf guide`, `arf template` for every kind, `arf example`; `arf stats`; four further libraries by fixed lists (47 skills), two of them off by default for their licences, with switches on the page; the agents point to their guides.

Checked: 449 tests; 55 safeguards each guarded; the real libraries downloaded and every listed skill matched; the real Claude Code program validated and installed the plugin with its folder; a real 0.5.4 study opened and went back.

Not shown: what a real lead does with the guides; whether the work gets better; the content of 46 of the 47 library skills in full.

Lessons: checks 30 to 35 in `LESSONS.md`.

## Version 0.7.0 (2 Dec 2026): a real study with runs, and a second reviewer

The owner reported a real study with a budget and runs, and six points about the page: unclear decision texts, simple English by ASD-STE100, a check before downloads, files in the chat window, and no "Go on" while a run is in progress. The owner also passed on the second reviewer's skill contract and report, to use where useful. Logged as CR-0049.

Built: the run-in-progress state and the watcher that tells the lead when a run ends; decision blocks and a confirm step in plain words, held to the writing rules by a test; file upload; `arf have` and the check at `arf job reserve`; five team procedures preloaded by the agents, with a handoff form; four instruction conflicts corrected; valid front matter; the scenarios outside the plugin; the skill catalog and its checker; `docs/skills/`.

Not done: the reviewer's patch and the owner's two writing packages were not supplied.

Checked: 555 tests; 75 safeguards each guarded; a real browser with a live run and real file uploads; the real Claude Code program validated and installed the six skills; studies of 0.5.4 and 0.6.0 open in both directions.

Not run: a live session that shows the procedures loaded; the comparison of two versions; the scenarios.

Lessons: checks 36 to 43 in `LESSONS.md`.

## Version 0.7.1 (2 Dec 2026): the owner's writing package

The owner sent two files and asked whether these were the ones meant: `academic-writing.zip` and `PATCH_VERIFICATION.json`. The first is the writing package. The second is the second reviewer's record about its patch; the patch itself and the presentation package did not come. Logged as CR-0050.

Built: the package in the plugin byte for byte (15 files); the writing team preloads it, with the order record, ARF's paper guide, the package; `arf writing` hands out its 13 text files and notes the use in the record; the checker knows a package from the owner (kept by hash, house form not laid on it, one host file let in), checks every Markdown link and heading link in every skill, and refuses a picture that can act.

Not done: the patch (not supplied; not needed for the product); the presentation package (not supplied).

Checked: 573 tests; 29 new safeguards each guarded; the real Claude Code program validated the plugin and installed it from a clean copy with seven skills and twelve agents, and did not take the package's host file for an agent; every front matter read by a strict YAML reader; studies of 0.5.4 and 0.7.0 open in both directions.

Not run: a live session that shows the writing team with the package loaded; the comparison of two versions; the scenarios.

For the owner: the package's worked examples hold details of a manuscript and now ship with ARF; the package has no licence text.

Also found: the browser test could fail by timing since 0.5.4 (3 of 12 runs); the page is not at fault; the test now waits for what it checks (18 of 18 runs).

Lessons: checks 44 to 49 in `LESSONS.md`.

## What comes next

| Step | Part | Needs a host |
| --- | --- | --- |
| A0 | Owner's machine, with 0.7.1: checks 23 to 31 of `docs/QUICKSTART.md`. Checks 30 and 31 first: do the teams have their procedures, and the writing team the owner's package? Then the twelve scenarios of `evals/skills/research/` with the model in use, and the comparison in `docs/skills/EVALUATION_PLAN.md`. Fix what they find. | Yes, owner's machine |
| A1 | When the owner supplies it: the package `academic-research-presentation` (keep it byte for byte, record its hash in `tools/check_local_skills.py`, decide with the owner whether the writing team preloads it or reads it on demand, update the catalog). The second reviewer's patch only if the owner wants its text of the five procedures compared with ours (reconcile, do not overwrite). `academic-writing` came on 2 Dec 2026 and is in 0.7.1. | No |
| A | The first real study on the page with 0.5.3, by the owner: the interview question by question, the lead going on after an answer and after a decision, and the stages after the first. The checklist is in `docs/QUICKSTART.md`. Fix what it finds. | Yes, owner's machine |
| B | Legacy freeze: the current package under `legacy/`, fingerprint check, its 68 conformance groups, and its 26 reference files loaded stage by stage | No |
| C | Make the conversation on the page complete: answer permission requests on the page, so that a session may run study code; keep the page running without a terminal window; show the conversation as it is typed. First: fix what the live test and the first real conversation find. | Yes, owner's machine |
| D | Bound tokens, attested caller identity from the hook payload, hashed job inputs | Yes |
| E | Formal model in the repository, extended for pause, instructions and the application channel; kernel tested against it | No |
| F | Evaluation scenarios and harness | Yes |
| G | Codex adapter | Yes |
