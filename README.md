# Adaptive Research Framework (ARF), version 0.24.0

## Windows, macOS and Linux

Open `PLATFORM.md` inside the extracted package. See [Desktop setup and acceptance checks](docs/DESKTOP.md) for the full instructions. Windows and macOS are release candidates pending native tests. These are Python-based local browser applications. Each archive includes the full source.

| System | Run the check from the extracted folder | Install |
| --- | --- | --- |
| Windows PowerShell | `.\Install-ARF.cmd --check` | `.\Install-ARF.cmd` |
| macOS Terminal | `sh ./Install-ARF.command --check` | `sh ./Install-ARF.command` |
| Linux terminal | `sh ./install-linux.sh --check` | `sh ./install-linux.sh` |

Windows users who choose Claude Code for Single model must also have Git Bash and run `.\Install-ARF.cmd --register`. On macOS and Linux, use `--no-register` to skip registration when Claude is present. Install the Codex CLI independently on Windows and macOS.

## First launch

Install ARF first. With no prior selection, **Settings** opens with empty assistant and model fields. Select a provider, choose a model or explicitly choose a supported host default, then press **Save assistant and model**. Use **Check my setup** or **Start a study**. Upgrading preserves saved selections and study pins. An existing setup that relied only on the old launcher's automatic choice needs one selection in Settings.

## Assign models

Existing studies open in **Single model**. For optional **Hybrid**, save an explicit tool-capable primary, open **Configure model assignment**, approve the models, then review the plan. Global changes apply to new studies. Use the study model control for existing work. Read [Model assignment](docs/MODEL_ASSIGNMENT.md) before sharing study content between providers.

## Use a local model

Start an Ollama or vLLM service on the same machine as ARF. Open **Settings → Research assistant and model** for the default or **Next** for one study. Choose a listed model. Start with **Chat only** for advice. Select **Research tools** for a model that can use structured functions. Review the handoff before switching an existing study. See [Local models](docs/LOCAL_MODELS.md) for commands, permissions, hardware considerations and troubleshooting.

## Bring your own sources

Use **Files** for one or several attachments or **Folder** to import a tree. You can also drop them onto the new study form or message box. **Study files** finds saved sources by name and lets you reattach them after a restart. In **Chat only**, review and confirm the exact excerpts first. Tool-enabled assistants can inspect the saved paths under their existing permissions. See [Study files](docs/STUDY_FILES.md) for extraction limits, privacy and examples.

## Check team work before decisions

Open **Tasks** by the study assistant to see the whole study or one role. Choose **Before decision** when the next approval depends on every item. Send one requirement per line. Selected files get their own rows. A delivery waits for an independent check. Read [Tasks and verification](docs/TASKS.md) for deadlines, team commands, privacy and limits.

## Find knowledge and manage history

Open **Memory** to filter notes, check conflicting results, search by meaning or compare selected studies once. **My studies → Clear chat** keeps the research. **Delete study** moves it to Trash, where you can restore or permanently delete an eligible study. See [Memory and deletion](docs/MEMORY_AND_DELETION.md) for limits, optional local semantic analysis and backup steps.

## Continue a study with a different assistant

Open **Next** or **Study settings → Study assistant**. Pick the assistant and model, choose when to start, then review the handoff. A usage limit holds automatic work until you act. Existing runs can still be active, so check their IDs and status. Open **Memory** for the current handoff, saved observations and study timeline. See [the operating guide](docs/CONTINUITY.md) for recovery, privacy and upgrade steps.

## Workspace and approvals

Use **Ctrl+K** or **⌘K** to find a study by name or folder. In a study, the panel button beside **Chat history** shows progress, files and reports. Unsent messages stay with each study while this page is open. Reloading or closing the page clears them. The workspace follows the device light or dark preference.

If the plan or the list of runs changes while you are reviewing it, the old approval stops. Use **Review latest** to inspect the new version and decide again. A task also stops at its next check if an earlier approved file changes or goes missing. Restore the approved file exactly, or register the revision and complete the required reviews before assigning work against it.

## Manuscript review and roles

Existing studies use standard review. To opt in after confirming a plan that includes a manuscript, open **Study settings → Manuscript review**. Choose conference or journal, enter the venue, track and year, then confirm. Tell the lead to continue. Changing the route or venue reopens the final check. Earlier decisions stay visible. Use `arf panel show --history` for the recorded rounds and `arf guide panel-review` for the procedure.

Three reviewer roles assess the same files. The writing team responds, each reviewer rechecks and an area chair or handling editor records the synthesis. A ready decision allows a final gate attempt. Include extra files such as final PDFs explicitly with `arf panel open --include final.pdf`. Review is internal and provides no external certification.

The lead coordinates. Producers write. Reviewers inspect files and record assigned judgments and findings. Only the researcher chooses the review route. ARF checks declared roles and managed host calls. The local account, direct command line and host remain trusted. Keep a full study backup before upgrading. Older kernels do not enforce new panel records, so restore the matching pre-upgrade backup if rolling back.

The workspace uses the same navigation across studies, setup, Settings, and Conversation History. Use **Show history** or **Hide history** to change the sidebar. See [workspace design](docs/WORKSPACE_UI.md).

ARF runs an AI or machine learning research project through gated stages. AI agent teams do the work and review each other. A small program, the kernel, keeps the project record and refuses steps that are not allowed: code before the design is reviewed, a team approving its own work, a run that you did not allow, a job over budget, or an agent taking a decision that belongs to you.

The teams' knowledge of ML tools comes from an open library of skills, the AI Research Skills Library of Orchestra Research. ARF downloads it and keeps it up to date by itself. You can turn that off. ARF stays the one that decides when a step may happen: you confirm the plan, reviewers accept before the work goes on, and a study may stop honestly.

ARF connects to **Claude Code**, **Codex**, **Ollama** and **vLLM** from its browser app. Read `START_HERE.md` for installation and first use. The page lets you start a study, talk to the Research Lead, allow runs and take your decisions.

## ARF 0.9.1 Linux update

The app opens on **Home**, where you choose a research topic and start a study. Click **RF** to return to Home. **My studies** lists and manages your saved work.

Install or update the full framework with `sh install.sh`. Open **Settings → Research assistant and model** and choose **Codex**. If the model list is unavailable, select **Set up Codex**. This downloads and verifies OpenAI's native Linux CLI on a supported Intel, AMD, or ARM64 computer. Setup needs an internet connection and about 1 GB of free space.

When the models appear, choose one and press **Save assistant and model**. If Codex asks you to sign in, run `arf codex login` and follow the instructions it opens. Use **Check my setup → Run the live test** to confirm the account can use the selected model.

## ARF 0.9.0 Linux update

**Settings → Research assistant and model** stores the default for new studies. The study header separates **Next**, **Running** and **Last reported**. Use **Next** in the study to review and confirm an assistant or model change. Read [Handoffs and study memory](docs/CONTINUITY.md) before transferring a running project.

Switching assistants starts a separate session from the saved study record. The study conversation and files remain visible. Use **Check my setup → Run the live test** to check the selected assistant on your computer. The Codex option uses the installed App Server and the tool calls supported by recent Codex releases. It uses the existing local sign-in and runs study writes, role assignments and ARF commands through the framework. See [Assistant setup](docs/ASSISTANTS.md).

## ARF 0.8.9 Linux update

Open a study with a saved Markdown manuscript. In **Reports and downloads**, select **Check references**. The check shows missing citation links, compares references with publication records and saves a downloadable report for the exact draft. The Evidence Verifier uses source passages to assess the claims. FastTrack is available under **Online lookup options**. See `arf guide reference-audit` for workflow, supported draft formats and lookup details.

## ARF 0.8.8 Linux update

Ask the Research Lead for a review of your paper before you submit it. The Contribution Panel checks scope, novelty, validity, data, clarity, compliance and advancement. It gives you the most important fixes first and shows the evidence behind each finding. It applies the review checks to the article type and checks the named publication's rules when available. Reviewers can open the procedure with `arf guide manuscript-review`.

## ARF 0.8.7 Linux update

**Team work** appears inside a study once the Research Lead tracks an assignment. It shows the responsible team, the latest checkpoint, blockers and available downloads. Open the study after an interruption and ask the Research Lead to continue. The lead can inspect the same assignment, its approved inputs and any existing run or review ticket.

Team assignments have their own local record. The study ledger still decides who can approve work, run programs and pass stages. A saved task file goes through the normal evidence and review process.

## ARF 0.8.6 Linux update

Ask the Research Lead for a review article, an experimental paper or a project report. The Writing Team picks the outline for the requested article and works from the study's checked evidence. Reviews compare the literature by scientific question. Experiments explain their methods and report the recorded primary comparison with its uncertainty. The Contribution Panel checks the manuscript and the exact rendered PDF when supplied. The evidence map and approval history remain available with the study's supporting files and project report.

## ARF 0.8.5 Linux update

After the interview clarifies the study, the team searches scholarly indexes and official venues. It records publication and ranking evidence for A* conferences and Q1 journals and excludes MDPI material from the literature. The `arf literature` command records discovery and screens declared evidence. Research teams still open the relevant paper sections and appraise the methods.

**Settings → Research skills** lists individual text options and their sources. **Download text** prepares a checked copy. **Install skill** makes one option available to the team. Existing library management remains available below the catalog.

## ARF 0.8.4 Linux update

The Research Lead chooses the depth of work from the request, the study's evidence and the available tools. A small writing edit, internal report, venue submission and resource-blocked study have different examples. The main research procedure links directly to those examples, published papers, the venue profile and local tool commands. PDF tool discovery is available with `arf publication capabilities`. Evaluation scenarios cover the different outcomes and fallbacks.

## ARF 0.8.3 Linux update

Open your study and look for **Reports and downloads** above the conversation. Download a saved PDF or open **Open PDF preview** beside a Markdown report, then select **Save as PDF** in the print window. The preview uses the app's layout. For submissions, the Writing Team follows the venue's template and the Contribution Panel checks the exact PDF.

The page names the teams working on each task. Existing study decisions, budget controls, reopening and optional tracing follow the 0.8.2 workflow.

## ARF 0.8.2 Linux update

- Open **Research Framework** from the applications menu. Select **My studies**, open your study, and select **Decisions**. Choose the named item to read what changes before you confirm it.
- The Research Lead gives the path to the exact control. A pending design review stays separate from a decision about a change.
- If the browser loses access, choose **Open Research Framework** on the reconnect screen. The Linux launcher opens a fresh local tab. The application menu is also available.

## ARF 0.8.1 Linux update

- **Study settings** puts the run budget at the top of the study page. An invalid earlier unit brings up **Fix the budget**. The page checks the amount and allows a choice of units before showing the confirmation.
- **All conversations** opens the existing history and detailed team turns. **Enable detailed tracing** downloads MLflow into ARF's private environment on first use. Traces for subsequent turns stay on the computer. The browser shows saved messages while setup runs or if it needs to be retried.
- On Linux, install the extracted archive with `sh install.sh`. It opens the page when run in a terminal and preserves existing studies. The installed app launcher puts its own `arf` first for work started from the page.

## ARF 0.8.0 compatibility baseline

The study controls use prebuilt Astryx components. Hallmark and Unslop informed the hierarchy and spacing, and Hairline UI informed the mobile and dark-mode checks. The 21st public catalogue provided a settings reference. [Astryx](https://github.com/meta/astryx), [Hallmark](https://github.com/Nutlope/hallmark), [Unslop](https://github.com/heydamir/unslop), [Hairline UI](https://hairlineui.com/skills), [21st](https://github.com/21st-dev/magic-mcp)

- `python install.py --check` detects the OS and local prerequisites without installing. `python install.py` selects the existing POSIX installer or the Windows installer. The platform packages add their own launcher. All use the same research kernel.
- Linux and macOS retain `sh install.sh`. The native Windows installer stages a versioned copy with `python install_windows.py`. Use `--register` to register that local copy with the native Claude Code executable and Git for Windows. Open the launcher the installer prints. Test the setup and live check on the actual host before relying on it. Native Windows jobs use `arf job reserve AMOUNT '["program.exe", "argument"]' --argv --expect "expected result"` to approve literal arguments. Existing POSIX shell jobs keep their original shell route.
- New browser studies require `linked-v1` evidence. Use `arf init PROJECT --linked-evidence` for the same policy at the terminal. Existing records keep their formats unless the researcher confirms a new brief with that policy. Keep using the current ARF writer for linked studies. An older writer does not perform their new checks.
- Linked studies record split and input identities, bind confirmation runs to the freeze, and link supported or refuted claims to recorded evidence. The code checks the declared relationships. The researcher must still protect access to the actual holdout and review validity. The stage and reviewer obligations remain in force.
- `arf stats` keeps the legacy resampling and corrects the unequal-group bound. With an explicit baseline, `--algorithm stable-v2` gives invariant results when method keys are reordered. Record the algorithm alongside the result.
- A running job needs an observed supervisor. Check launches reported as unverified before settling them. Notifications for newly settled jobs survive a page restart after monitoring began. Stop, pause, and close suppress automatic lead work. A notification is separate from authorizing a job.

## Reports and follow-up

The study conversation stays available after the last step. Ask the research lead about decisions or request a revision in the same message box. Before drafting the final report, the lead asks about format, venue or template if the study has no saved preference. Use the study panel to download registered artifacts, additional files in `outputs/`, run logs, the saved conversation and the current project record.

## Read this before you rely on it

- **What has run on a real machine.** On 1 Dec 2026, on the owner's machine (Linux, Claude Code 2.1.332): the live test of 0.5.1 passed (a session started from the page's own code, Claude Code called the guard, the guard refused a code file and the researcher's decision, and a reviewer ran as a separate sub-agent named `arf:red-team`). With 0.5.2 the first message of a real conversation on the page worked. **With 0.5.3 a full real interview ran on the page:** the lead read the computer (a laptop with a 2 GB GPU) without asking, asked seven questions one at a time, each answered with a press or in the owner's own words, went on by itself after each answer, looked at the field between questions, and handed in the plan of a review. **Still unverified in a real session:** the yes to the plan and everything after it (steps 2 to 8, the reviewers at work, a run with your yes), the model choice, the guard against the wrapped forms of a command, macOS, Windows and other browsers. Version 0.5.4 itself has not run on a real machine yet.
- **On 2 Dec 2026 the owner reported a real study with runs** (a study named "RAG", version not stated): the budget was set on the page, the research lead was told, and a run J24 was in progress while the lead waited for it. So the yes to the plan, later steps, the budget decision and runs through the kernel have happened on a real machine. What the builder knows of it is the page text that the owner pasted, not the record. That use found the six points that version 0.7.0 answers.
- **Everything after the install happens on the page,** by the owner's instruction of 1 Dec 2026: you start a study, talk to the research lead, read the team's files, allow runs, decide and remove a study there. Three things still happen outside the browser: the install, starting the page (the Research Framework entry among your programs, or `arf app`), and signing in to Claude Code once. The page stops when the window that started it is closed.
- **For AI and ML research only,** by the owner's decision of 1 Dec 2026. Six study types: `experiment`, `exploratory`, `review`, `theory`, `qualitative`, `blueprint`. Only `review` and `experiment` have been near a real project, and only at stage 0.
- **The guard is a guardrail, not a wall.** It stops mistakes and plain attempts. An agent that sets out to get around it can, for example by building a command from pieces. Every report states this under "What protection held".
- **Your decisions are yours by convention plus a check.** They need a typed code at a real terminal, or a yes on the page in a browser session that was opened from your terminal. The guard refuses both ways to the agent. Nothing proves cryptographically that a human decided.
- **A page session is not shut in.** Its tool list names the `arf` commands and no open shell. Claude Code adds its own read-only commands: the real lead ran `ls` on 1 Dec 2026. Programs that change something go through the kernel after your yes. The other plugins of your Claude Code also load in these sessions.
- **If a session stops, the page now says what Claude Code said,** with its exit code, and keeps it in `~/.adaptive-research-framework/logs/sessions.log`. Send that text to the builder.
- **Programs run through the kernel, after your yes.** The team says what it will run and what it expects. You allow it on the page, where you see the exact command. Then the kernel starts it in the background. In a Claude Code window an agent can still start a program directly, with Claude Code's own permission prompt; the rule is enforced only for sessions started from the page.
- **Three files are checked for form, not for truth.** Claims, experiments and the final audit must have their parts and their links. Whether a claim is true is the reviewers' work.
- **Whether the teams really have their procedures is not shown (0.7.0).** Each of the twelve agents names the procedures that Claude Code should load with it. The real program accepts the files and lists the skills, but the builder cannot start a session, and Claude Code skips a skill that it does not find without an error. Every agent file therefore says what to do when a procedure is not there. The first real session must show it.
- **"Simple English" means the writing rules, not the dictionary.** The texts that ask you to decide follow the writing rules of ASD-STE100 that a program can check (short sentences, active voice, one word for one thing). They were not checked against the standard's list of approved words.
- **The download check is careful, not complete.** It reads `pip install` and the usual download commands for models. A download inside a script is not seen; the libraries' own caches cover most of those. When it cannot be sure, it lets the run through.
- **Your writing package is in this version, unchanged (0.7.1); your presentation package is not.** `academic-writing` came on 2 Dec 2026. It is in the plugin byte for byte, the writing team names it as a procedure to load, and `arf writing` hands out its files. Whether a real writing team starts with it loaded is not shown: see the point above. Its worked examples hold details of a manuscript (a method named LER, with numbers); they now go to everyone who installs ARF. `academic-research-presentation` was not supplied, and nothing claims to load it. The second reviewer's patch was not supplied either; what came is its record about the patch.
- **The guides are new and untried (0.6.0).** The research skill now has 12 guides, a template for every file, six invented examples and a calculator for the numbers of repeated runs (`arf stats`). Whether a real lead reads and follows them is not shown: it is instructed, not enforced, and the twelve test scenarios in `evals/skills/research/` have not been run. Whether studies get better with them has not been measured.
- **Previously installed skill libraries keep their existing update controls.** The older panel manages five libraries. From four of them ARF takes a short list of skills (47 in all); the builder read the descriptions and headings of all 47 and one skill in full, not every skill. Two libraries have licences that limit the use (not for a product that is sold; non-commercial only): they are off until you switch them on under Settings, and whether your use fits the licence is your decision. Nobody reads a new version first. ARF marks what changed since the version it was reviewed with, holds back any skill whose text tells the agent to work without you, never loads the library's hooks, and still asks for your yes before a run. See `THIRD_PARTY_NOTICES.md`.
- **Much of the owner's original package is not carried yet.** `docs/governance/REQUIREMENTS_MAP.md` lists all 52 requirements: 15 enforced, 20 partial, 6 instructed only, 9 missing, 2 replaced.
- **Not in this version:** the rest of the chat application (the host's permission requests on the page, a page that runs without a window that started it), the evaluation scenarios, the old package's 26 reference files and 68 test groups, and a lean profile. `docs/governance/BUILD_LOG.md` lists what comes next.

## What is in the box

| Part | Path | What it does |
| --- | --- | --- |
| Installation | `install.py`, `install.sh`, `install_windows.py` | Shared host check, existing POSIX entry point, and native Windows staging |
| Kernel | `src/arf_kernel/` | Record store, study types, authority table, gates, reviews, findings, budget, change handling, Exposure Score |
| Web page | `arf app` (`src/arf_kernel/web.py`, `sessions.py`, `static/`) | Setup check, live test, practice study, your studies, the conversation with the research lead, your decisions, settings. Runs on your computer only. |
| Command line and menu | `arf` (`plugin/bin/arf`) | Agents type commands. You can type `arf` and choose a number in place of the page. |
| Guard | `src/arf_kernel/guard.py` | Answers the Claude Code hook before each tool call |
| Claude Code plugin | `plugin/`, `.claude-plugin/marketplace.json` | Seven skills, including the research coordinator, five team procedures, and the owner’s writing package. Sixteen sub-agents, a skill catalog, hook wiring, and a kernel copy. |
| Tests | `tests/` | Unit and browser checks. Sessions in the fixtures use a stand-in (`tests/fakes/claude`). |
| Skill libraries | `src/arf_kernel/packs.py`, `pack.json`, `shelf.py`, `libraries.json` | The AI and ML skill library, and chosen skills from four further libraries: download, find, hand out, automatic update, on and off |
| Guides, calculator, look before a download | `src/arf_kernel/guides.py`, `stats.py`, `have.py` | `arf guide`, `arf template`, `arf example`, `arf stats`, `arf have` |
| Skill rules and scenarios | `docs/skills/`, `evals/skills/`, `tools/check_local_skills.py` | How to build a skill here, the evaluation plan, the source audit, twelve scenarios (not installed), the structural checker |
| Records | `CHANGELOG.md`, `docs/governance/` | Every change, the lessons from the mistake in 0.1.0, the requirements map, the build log |

## Check it yourself

Python 3.11 or later. The kernel uses the standard library only. The checks need `pytest`, `ruff` and `mypy`.

```text
python3 tools/release_check.py
```

It runs the lint, the type check, the tests, the file checks and, where Claude Code is present, `claude plugin validate`. After you change anything in `src/arf_kernel`, run `python3 tools/build_plugin.py` to refresh the copy inside the plugin.

## Licence

Not chosen yet. Apache-2.0 for code and CC BY 4.0 for documentation are proposed in the plan. Until the owner decides, no licence file is included and no reuse is granted.
