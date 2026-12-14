# Change log

Every change to this repository gets a line here before a release, with the reason and the test that shows it. Nothing is changed without a line. The release tool (`python3 tools/release_check.py`) fails if the current version has no entry.

Plan references (CR numbers) point to the change register in the Master Engineering and Project Plan.

## 0.24.0 (13 Dec 2026)

- Add Windows and macOS desktop candidates to the Linux release. Install without a provider, reopen with a per-user launcher and choose a model in Settings. The Windows Claude Code plugin requires explicit registration.
- Extend Hybrid to the three hosts. Pin evidence during reads, serialize local writes and check Windows ownership and access lists. Retain account, model, role, approval, receipt and review checks. Adapt provider discovery and worker cancellation for desktop systems.
- Read Windows physical memory directly for study planning. Handle native paths, Unicode output, optional browser discovery, study file names and literal run arguments. Close self-test records and omit permanent deletion on hosts without a protected recursive delete.
- Add desktop regression tests and `tools/desktop_smoke.py` for repeat installs with a simulated local model and a disposable study. See [Desktop setup](docs/DESKTOP.md) for the platform acceptance procedure. Native Windows and macOS results are pending.

## 0.23.4 (13 Dec 2026)

- Clarify the two steps of the Claude Code Hybrid approval test. The old instruction could lead Haiku to invoke `echo_check` directly. Claude now receives diagnostic data and instructions for requesting the operation through `StructuredOutput`, then for returning the receipt. Only ARF can execute the operation. A native request still blocks the exchange even if a later message reports success.
- Accept ordinary, session-checked Claude display notices between initialization and the result. Discard their text. Hold warnings, unknown tags, blocking or tool-linked notices, malformed events and explicit refusals. Distinguish a direct diagnostic call from other unsupported content in the browser without printing message text or identifiers.
- Leave the Codex request, provider store, study files and Single model workflow unchanged. No approvals are added or retried on installation.
- Regression tests in `tests/unit/test_routing_providers.py` and `tests/unit/routing/test_claude_session_events.py` cover the Fable and Haiku sequences, invalid events, preservation of three existing grants and a receipt present only in a notice. See [Model assignment](docs/MODEL_ASSIGNMENT.md) for retesting.

## 0.23.3 (13 Dec 2026)

- Fix a false session identity error in Claude Code Hybrid approval and role execution. A `system/ui_invalidate` redraw can precede `system/init`. Each isolated request now starts with its own random session ID. ARF checks that ID on the redraw and on initialization, and still requires a valid tool exchange and a complete single-model result.
- Recognize matching command lifecycle records, token progress and empty command list updates. Keep unexpected commands, hooks, permission denials, extra tools and foreign sessions blocked. Diagnostic errors identify the request, event and failure stage without printing session IDs or provider content.
- Keep the Codex worker, Single model behavior, approved models and study storage unchanged. See [Model assignment](docs/MODEL_ASSIGNMENT.md) for the focused retest.
- Regression coverage in `tests/unit/routing/test_claude_session_events.py`, `tests/unit/routing/test_routing_core_claude.py` and `tests/unit/test_routing_providers.py` includes the six-event startup sequence, incorrect IDs and failed second requests that must leave prior approvals untouched.

## 0.23.2 (13 Dec 2026)

- Give Codex Hybrid functions their own direct `arf` namespace, including during approval and benchmarks. Reject missing or foreign namespaces, limit native delegation, and continue to check the account, model, role, arguments, call ID and tool receipt. Blind reviewers receive no ARF tools.
- Isolate each Claude Hybrid worker's plugin cache and disable account plugin and skill synchronization for the request. Recognize only specific Claude Code built-in descriptors. External and unknown entries, unexpected tools, hooks, skills and MCP servers still block work. Accept a bare stream heartbeat without treating it as proof of a response.
- Distinguish skipped diagnostic calls, missing receipts, identity mismatches and plugin rejection in the existing approval dialog. Failed tests issue no grant. Existing study records, approvals, assistant defaults and Single model behavior need no migration.
- Add a version type annotation in the Windows installer for the full type check. This has no runtime effect.
- Regression coverage lives in `tests/unit/routing/test_routing_core_codex.py`, `tests/unit/routing/test_routing_core_claude.py` and `tests/unit/test_routing_providers.py`. See [Model assignment](docs/MODEL_ASSIGNMENT.md) for retesting.

## 0.23.1 (13 Dec 2026)

- Fix an installation failure in New study defaults. A Linux shell with `umask 0002` could create a group-writable application directory that Hybrid rejected even before the first approval. New Linux installs create a private directory. When an upgrade finds an owned, group-writable default directory with no provider file and no other-user write access, it makes that directory owner-only. Saved grants and study files are never rewritten by this repair.
- Distinguish directory access, ownership, record mode, links, oversized data and malformed approval records. Keep unapproved data blocked and create missing custom application directories privately. Keep the worker adapter aligned with the running package version.
- Regression cases in `tests/unit/test_routing_storage.py` exercise the real installer with `umask 0002`, privacy checks and the authenticated settings endpoint. See [Model assignment](docs/MODEL_ASSIGNMENT.md) for diagnosis.

## 0.23.0 (13 Dec 2026)

This cumulative Linux release includes the five model assignment milestones. See [Model assignment](docs/MODEL_ASSIGNMENT.md) and the `test_routing_*` integration and regression tests.

- 0.19 adds Single model and opt-in Hybrid in Settings and each study. It keeps legacy study pins and primary access unchanged.
- 0.20 runs approved models through the role broker, with separate provider bindings and fresh worker contexts.
- 0.21 persists scoped worker checkpoints, requires reconciliation after uncertain operations and permits one preapproved capacity fallback before any tool request.
- 0.22 binds independent verification to recorded authors. Optional blind review and adjudication add checks before ordinary ARF verification.
- 0.23 adds synthetic capability checks, study resource ceilings, automatic specialist selection and assignment history.
- Fixed first-use transaction rollback, recovery after a failed backup, denied-read retry handling and stale backup eligibility in the new routing modules.

- Keep concrete Claude model identities across turns, record negative panel decisions as returned work, and prevent a stale model selection from sending a draft.
- Compare nested plugin packages with their source, verify unmodified FileLock modules against the existing upstream pins, and resolve first-party formatting and type-check failures. Tests exercise the CLI, Linux installer, trace export and study browser.

## 0.18.0 (13 Dec 2026)

- Track researcher requests, individual selected files and delegated steps in one persistent study checklist. The Teams filter shows each role's share. Keep missed, blocked and waived steps visible in replies and handoffs.
- Require owner evidence and a separate verifier for tracked work. Recheck dependencies, files and PDF page coverage before decisions and final completion. Preserve prior approvals and conversation-only follow-ups.
- Add the Tasks panel, `arf todo`, role checks, state-bound researcher actions and separate workflow guidance. Guard managed assignments and protect original uploads. See [Tasks](docs/TASKS.md) and `tests/unit/test_018_checklist.py` for the rules and regression cases.

## 0.17.0 (13 Dec 2026)

Import one file, several files or a folder tree from the new study page or a message. Study files supports nested browsing, filename search and reuse. Uploads keep the existing study storage location. Collisions create new names, and new path checks exclude hidden entries, common secrets and linked files from the attachment browser and previews.

Chat only adds local extraction and explicit confirmation of a bounded set of passages. The preview is bound to the study, selection, file metadata, excerpts, question and assistant. Research tools retains the existing permission checks and gains bounded Office text extraction for user uploads. No new model, runtime service, account or data migration is required.

Regression coverage in `tests/unit/test_017_attachments.py` includes Chromium, both simulated local providers, malformed documents, stale previews, role checks, partial uploads, collisions, blocked paths and linked files.

## 0.16.0 (13 Dec 2026)

A new Linux installation opens Settings with no preselected provider or model. Saved settings and study pins remain intact. The app waits for explicit configuration before new studies and live tests. The first-run tests in `tests/unit/test_016_setup.py` cover neutral launchers, incomplete settings, pin preservation and browser selection.

The Linux workspace can use an existing Ollama or vLLM service on the ARF machine. Local providers use the same study switcher, checkpoint, run IDs, approval rules and history controls. New local selections default to Chat only. Research tools requires a successful synthetic function exchange and uses the existing study broker. Models are discovered on demand and checked when a turn starts. A failure holds the conversation for the researcher. The app does not download models or choose another provider automatically.

See [Local models](docs/LOCAL_MODELS.md) for deployment and limits. The regression cases in `tests/unit/test_016_local.py` exercise HTTP contracts with simulated servers, the real study broker and a Chromium session. Model quality and GPU capacity require a separate test on the target machine.

## 0.15.0 (12 Dec 2026)

One cumulative Linux package from 0.12.0. The intermediate milestones below describe features included here.

- **0.13.0** extends the persistent memory journal with tags, structured claims, filters and researcher-private scope. Check persistence, handoff privacy, CLI role filtering and export isolation in test_015_knowledge.py.
- **0.14.0** adds freshness explanations, potential numeric and polarity contradictions, claim checks, comparison and recorded pairwise reconciliation. Check stale decisions and hidden proposals in test_015_knowledge.py.
- **0.15.0** adds local hybrid search, optional scikit-learn LSA, one-query cross-study selection and explicit import review. Check source eligibility, copy isolation and no-keyword retrieval in test_015_knowledge.py.
- **Study history** adds scoped chat and local MLflow clearing, reversible Trash and confirmed folder deletion while preserving the older removal workflow. Check file identity, isolation, MLflow and refusal paths in test_015_retention.py. Exercise all three milestones, cancellation, confirmation and restore in Chromium in test_015_browser.py.

## 0.12.0 (12 Dec 2026)

- Separate the study's next selection, the running turn and the last reported model. Bind transfer confirmation to a checked handoff, block duplicate browser supervisors, and hold automatic work after interruptions. Test session restart, limits, changed previews and cross-process exclusion in test_continuity.py.
- Regenerate a protected handoff after committed changes. Add a study-local journal for evidence-linked notes with review history, freshness checks, role filtering, ranked retrieval, explicit imports and Markdown exports. Check visibility, stale evidence and ledger isolation in test_continuity.py.
- Preserve the study removal receipt through background refreshes. A completed chat turn no longer invalidates the displayed selection. Check repeated follow-ups and archive restoration in test_browser.py.
- Add monochrome study controls, update the research instructions and bundle the synchronous FileLock modules for offline installation. Check the browser workspace with test_continuity_browser.py and test_browser.py. Recheck the copied plugin, upgrade and rollback paths. Update test_tasks.py to require the generated handoff alongside the original ledger and verify the unchanged database bytes.

## 0.11.0 (12 Dec 2026)

- Bind browser confirmation to the study, exact brief version and decision preview. Reject changes before recording any decision, including new runs added to a batch. Test stale previews, repeated text, one-use approvals and unrelated events in test_approval_integrity.py.
- Check earlier approved files at assignment, start and handoff even if the task omitted them. Identify the changed file, keep current drafts editable and allow recovery after exact restoration. Cover changed and missing files in test_approval_integrity.py and exercise the existing task lifecycle in test_tasks.py.
- Refresh the workspace and publication view in grayscale. Add quick search, separate unsent study drafts, collapsible details and a way to review a changed decision. Exercise the conversation, light and dark controls, search, drafts and phone navigation in test_browser.py and tests/browser/drive.mjs.

## 0.10.0 (12 Dec 2026)

- Add per-study conference and journal review, independent reports, author response, reassessment, final synthesis, packet fingerprints and browser controls. Exercise both routes, stale decisions and the default workflow in test_panel_permissions.py and test_browser.py.
- Enforce named role checks across the kernel, CLI, Claude hook and Codex tools. Keep historical records readable. Cover denied writes, mismatched actors and producer conflicts in test_panel_permissions.py and test_kernel.py.

## 0.9.1 (7 Dec 2026)

- Make the RF brand the Home link and move the study topic form to the landing page. Keep the brand on one line and manage saved work in My studies. Test both entry points in the browser.

- Refresh the Linux workspace (9 Dec 2026). Share the light layout across the app, remember history visibility, and open searchable conversations and traces in the workspace. Add message actions and a writing box that grows with the draft.

- Resolve Codex consistently across the model list, setup checks, and study turns. Remember the executable found by the Linux installer so the desktop launcher can use it.
- Add **Set up Codex** in Settings for Linux on x86-64 and ARM64. Verify the native release archive and model list before activating it. Let researchers sign in through the same CLI with `arf codex login`.
- Allow the Linux app to install before an assistant is ready. Test a missing executable, a corrupted download, and model selection after setup. Keep the study ledger and the two assistants' saved preferences and sessions.

## 0.9.0 (7 Dec 2026)

- Add Claude Code and Codex selection in the Linux app with per-assistant model preferences and model lists from the installed hosts. Keep previous Claude preferences on upgrade.
- Run Codex study sessions through its local App Server. Route file changes and ARF commands through the study guard and execute named team assignments in separate role contexts.
- Keep the study conversation and ledger across host changes. Check account availability, turn handling, separate reviewer roles, and the Linux installer on both-host and Codex-only setups.

## 0.8.9 (7 Dec 2026)

- Add a background reference check to the study page and CLI. Record citation links, per-entry bibliographic matches and differences, and pending source checks for the exact draft and bibliography. Keep prior reports downloadable when the draft changes.
- Offer the external FastTrack connector as a study option with direct lookup fallback and a local citation-link check. Limit queries to public bibliographic fields. Test a wrong DOI, ambiguous matches, an unavailable connector and saved-file downloads.
- Add a manuscript reference procedure for the Writing Team, Evidence Verifier, and Contribution Panel. Continue to use the established study evidence policy, reviewer roles and gate records.

## 0.8.8 (7 Dec 2026)

- Give the Contribution Panel an IEEE-based pre-submission manuscript review guide. Apply the seven criteria to review and experimental papers, verify headline claims, and record the checks that remain open.
- Map the review priorities to the existing ARF finding levels and give each finding a fix and a check for closure. Verify target publication rules where applicable, and keep the author-side review within IEEE's confidentiality guidance.
- Add two manuscript review exercises with contrasting evidence problems. Keep the existing study, finding and gate formats.

## 0.8.7 (6 Dec 2026)

- Persist team assignments, attempts and file receipts across sessions. Bind them to the confirmed brief, prerequisite gates and versioned inputs. Reuse matching assignments and require explicit recovery before a second attempt.
- Show the responsible team, blockers and available downloads on the study page. Bring the task list into the Research Lead's restart instructions. Keep run and review decisions in the study ledger.
- Return the installer instructions if the setup guard checks fail. Exercise concurrent starts, resumed work, changes to evidence and the existing approval flow in the Linux checks.

## 0.8.6 (6 Dec 2026)

- Give surveys and reviews a dedicated article outline through `arf template manuscript --review`. Expand the default experimental outline to cover reproducible methods, measured outcomes, limitations and declarations. Test both layouts and keep existing manuscript and report artifact kinds.
- Have the Writing Team draft from the appropriate evidence, check each section from title through bibliography, and deliver the manuscript with a linked evidence map. Add review and experimental examples and ask the Contribution Panel to independently check the scientific argument and the rendered paper.
- Add writing evaluation scenarios for a bounded review with uneven evidence and a completed experiment with an inconclusive primary result. Preserve the supplied academic writing package and existing stage and record formats.

## 0.8.5 (5 Dec 2026)

- Add a published-work search using Crossref and DBLP with per-source retrieval results, DOI deduplication, MDPI exclusion and a screen for declared venue-rank evidence. Require official publication, track and rank checks before citing a ranked candidate. Keep preprints as labeled leads.
- Route literature work after the Research Lead establishes the question and scope. Keep the study approval process for runs, paid services and materially changed scope.
- Offer reviewed text from the selected sources under Settings → Research skills. Separate caching, activation and study-required reads. Verify file hashes against pinned upstream versions. Preserve historical records and prior optional-library controls.
- Stop bulk library downloads during Linux setup and automatic startup. Test the individual skill, publisher and venue paths against existing study workflows.

## 0.8.4 (5 Dec 2026)

- Put direct links to worked publication examples, published model papers, venue templates and tool instructions in the main research skill. Serve the same resources through existing guide and example commands.
- Size the writing task and handoff to the request and the available evidence. Give the lead and writing team examples of scoped edits, internal reports, submissions and incomplete studies. Use the existing scientific and contributor reviews when their criteria apply.
- Add a read-only `arf publication capabilities` command for local PDF tool discovery and document the browser and manual alternatives. Test both equipped and missing-tool cases.
- Add behavior evaluation scenarios for honest and proportionate delivery. Keep the established study record, data formats, budget rules and run validation.

## 0.8.3 (5 Dec 2026)

- Name the producing team on live work and chat entries by matching the parent Claude Code tool call. Preserve the two-field historical transcript entries and label identity only when the stream provides it. Test concurrent, nested and unmatched calls.
- Put reports and PDFs above the study conversation. Offer an authenticated PDF preview for registered Markdown, verify its source hash and retain complete file downloads. Support a local PDF export and optional text-bounds checks through `arf publication`. Test path and session boundaries, source drift and interrupted PDFs.
- Give the Writing Team a venue profile, published survey and empirical examples, an abstract-through-declarations checklist, and an exact-file handoff to the Contribution Panel. Keep the owner's writing package byte for byte.
- Build the full Linux installer from 0.8.2. Preserve study records, roles, gate events, budget controls, the browser reconnect flow and optional MLflow tracing.

## 0.8.2 (5 Dec 2026)

- Add a visible Decisions action to each study. It uses the same review and confirmation flow and lists waiting decisions while the lead is busy.
- Tell the researcher how to open the browser app from Claude Code. Name the study and the exact decision button. Keep a pending review separate from any decision that the researcher can already take.
- Give the locked browser page an Open Research Framework action linked to the Linux desktop launcher. Keep one-use login links and the same decision authorization.
- Build and verify the Linux package with the existing study records, approval rules, and launcher.

## 0.8.1 (5 Dec 2026)

- Put the budget under Study settings. Add a required unit picker and precise amount errors. Reject numeric-only units and let users replace an invalid saved unit when earlier runs have no recorded cost. Preserve the prior ledger entry.
- Add All conversations at the top of a study. Keep saved history searchable. On enable, set up an isolated local MLflow environment and send completed turn events to a local SQLite-backed MLflow store. Keep setup and export failures outside the research workflow.
- Build the Linux update. Use the installed `arf` for subprocesses launched from the updated app.
- Bundle Astryx for the study controls. Show a specific explanation when a previously reserved run needs a fresh design review.

## 0.8.0 (4 Dec 2026)

- Re-evaluate a gate's findings and the latest submitted review. Bind each reservation to the accepted prerequisite roots and verify the registered files at gate passage, reservation and launch. Test late findings, reordered submissions, stale earlier approvals, edited files and unchanged record hashes.
- Preserve the 0.7.1 event encoding and record rules. Old briefs keep their existing formats. New browser studies require linked evidence. CLI users can choose it at initialization or in a confirmed brief. Check split manifests, frozen inputs, successful confirmation runs and evidence references. Test overlap, chronological order, stale freezes, unused and reused test units, and claim-to-run matching.
- Correct the unequal-group permutation floor. Keep the default resampling sequence and offer an explicit method-key-order-stable mode. Test unequal groups and legacy and stable outputs.
- Persist run notification cursors and the study's Stop hold across an app restart. Distinguish launch requests from observed execution. Use one supervisor claim per run and recheck before launch. Test scheduled notifications, restart, missing supervisors, and shell-free execution.
- Use portable process and app-file operations, add host detection and a side-by-side Windows installer, and keep the existing Linux/macOS installer. Native Windows and signed-in macOS host checks remain outstanding.
- Retain post-study chat, researcher reporting preferences, and verified local output downloads from 0.7.2. Preserve the owner's writing package byte for byte. Model selection remains with the researcher.

## 0.7.2 (4 Dec 2026)

- Keep the research lead message box available after a completed study. Ask for any missing final-report preference through the existing question and answer route. Test the completion branch and message resume with a stand-in host.
- Retain run-end transitions observed while the lead is busy. Test delivery after the lead is idle and preserve Stop, pause and close behavior.
- Add local download links for registered artifacts, supplemental outputs, run logs, the conversation, the app diagnostics log and the project record. Test downloads, missing files and normal session checks.
- Research rules and event records remain `arf-rules-0.4`. The guard, statistics and the owner's writing package are unchanged.

## 0.7.1 (2 Dec 2026)

Rules version `arf-rules-0.4` (unchanged). No rule of the kernel and no rule of the guard is changed; there is no new kind of event; no file of the page is changed. A study made with the real archive of 0.5.4 or of 0.7.0 opens with 0.7.1, takes the note of a file of the writing package, and still opens and passes its check with the older version afterwards. Plan: CR-0050. 573 tests (0.7.0 had 555).

**Trigger.** The owner's message of 2 Dec 2026, 21:49, with two files and the words: "are you talking about this two file". Version 0.7.0 had said that three things were missing: the second reviewer's patch and the owner's packages `academic-writing` and `academic-research-presentation`.

**What the two files are.**

| File | What it is | What it is not |
|---|---|---|
| `academic-writing.zip` (29,836 bytes, SHA-256 `5ad321ab59d7ea98ccb6eeb2fe1e851ded30fd1637ee09a754c5fea073757f77`) | The owner's writing package: 15 files. A main file, five guides, four files of worked examples, three templates, a settings file for another host (`agents/openai.yaml`) and an icon. Text only. The builder read every file before it was copied. | |
| `PATCH_VERIFICATION.json` (1,608 bytes) | The second reviewer's own record **about** its patch: the patch's name, size (481,311 bytes) and SHA-256 (`2357d618...c193a7`), and four commands that it ran in its own workspace on its candidate built from 0.5.4. | **Not the patch.** `ARF_0.5.5_Project_Update.patch` itself did not come. Nothing in the record can be confirmed here: the two commits that it names are in the reviewer's workspace, which the builder cannot see. |

Not here still: the package `academic-research-presentation`, and the patch.

### What changed

| | Change | Shown by |
|---|---|---|
| W1 | **The owner's package `academic-writing` is in the plugin, byte for byte:** `plugin/skills/academic-writing/`, 15 files, none added, none changed. The hash of each file was taken from the archive before the copy. | `test_the_plugin_holds_the_package_byte_for_byte` |
| W2 | **The writing team preloads it** (`arf:academic-writing`) beside the handoff procedure. Its file gives the order when texts disagree: first the record (claim audit, results, protocol), then `arf guide paper-writing` (what a paper holds and where each statement comes from), then the owner's package (how the text is written and revised). It says who "the user" of the package is in ARF: the researcher, whose request comes through the lead's work order. | `test_the_writing_team_preloads_the_package_and_knows_its_rank`, `test_no_other_agent_preloads_the_writing_package_and_the_missing_one_is_refused` |
| W3 | **`arf writing` hands out the package's files by name.** `arf writing` lists the 13 text files, `arf writing NAME` prints one, `arf writing procedure` prints the main file. Inside a study the record notes which file a team was given, with the hash of the text, as it does for a guide. So a team does not have to know where the plugin is installed, and a team that did not get the procedure loaded has one command to read it. | `test_every_text_file_of_the_package_has_a_name`, `test_the_command_lists_and_prints_the_files`, `test_the_record_notes_which_file_the_writing_team_was_given`, `test_a_missing_package_is_said_plainly` |
| W4 | **The checker knows two kinds of bundled skill.** ARF's own procedures keep the house form. A package from the owner is kept byte for byte instead: its hash as received stands in `SKILLS`, the house form is not laid on it, any changed, added or removed file is a fault, and of the `agents` folder it lets in exactly one file, `openai.yaml`, which is settings for another host and no agent of Claude Code. | `test_the_checker_passes_it_without_the_house_parts`, `test_a_changed_byte_is_named_even_after_the_catalog_was_written_again`, `test_the_file_of_the_other_host_is_let_in_and_nothing_else_is` |
| W5 | **Every link in every bundled skill is checked:** a Markdown link must lead to a file inside the same skill, and a link to a heading must find that heading. Addresses on the web are left alone. | `test_every_link_and_every_heading_link_in_a_bundled_skill_resolves`, `test_a_link_out_of_the_skill_folder_is_refused`, `test_the_heading_names_follow_the_usual_rule` |
| W6 | **A picture in a skill may not act:** no script, no handler, no link in an `.svg`. The owner's icon passes. | `test_a_picture_that_can_act_is_refused` |
| W7 | **The lead's skill names the writing team's procedure,** and says that no team has a presentation procedure. The list of guides names `arf writing`. | `test_the_lead_knows_which_team_has_the_package`, `test_the_guide_list_names_the_writing_command` |
| W8 | **A record that fails its check still lets a guide or a file of the package be read.** The behaviour is from 0.7.0; it had no test. | `test_a_record_that_fails_its_check_still_lets_a_file_and_a_guide_be_read`, `test_a_file_can_be_read_in_a_study_whose_record_cannot_be_opened` |
| W9 | The reviewer's record `PATCH_VERIFICATION.json` is kept, unchanged, with the other received documents. The note beside it says what it is and what it is not. | read by the builder |
| W10 | **The browser test waits for what it checks.** It looked for the "Go on" button, and for the model at the top of the study, in the instant after the line "The team is working" left the conversation. The page draws the rest a moment later. The test now waits for the button and for the redrawn page, and a failure says what the page showed. | `test_a_person_can_use_the_page_from_start_to_decision`: 3 of 12 runs failed before, 18 of 18 passed after |

### What was not touched

The kernel's rules, gates, reviews, findings, budget, run permission and record. The guard. The page: no file under `static/` and nothing in `web.py` (the browser test's driver changed, the page did not). The five team procedures and the handoff procedure of 0.7.0 (no word changed). The twelve guides. The skill libraries. The other eleven agent files. **The owner's package: no byte.** In the lead's skill one sentence was extended; in the kernel one command was added (`arf writing`) and two comments were corrected.

### For the owner to decide

- **The worked examples in the package hold details of a manuscript:** a method named LER, F1 values, token counts, a table label. The package calls them "historical illustrations supplied in the conversation". They are in the plugin now, so everyone who installs ARF gets them. If that manuscript is not public yet, replace the examples before ARF goes to other people. The builder did not change them: the package is the owner's. The writing team's file and `arf writing` both say: take the decision from an example, never a number.
- **The package has no licence text.** The catalog records it as "the owner's own material". If ARF is published, say under which licence this package goes out.

### Not done, and why

- **The patch was not applied: it is still not here.** The product does not need it: what the contract asked for was built in 0.7.0, from the contract. The patch would be needed for one thing only: to compare the reviewer's own text of the five team procedures with the text written here.
- **Nothing loads `academic-research-presentation`:** it was not supplied. The writing team's file says so, and says what to do for a presentation until it comes. The catalog lists it as expected and absent, and the checker refuses an agent that names it.
- **No live session:** the builder's Claude Code is not signed in. That the real program lists the skill and installs its files is checked; that a writing team starts with the text in front of it is not.
- **No comparison of versions, and no claim** that papers get better with the package.
- **Nothing was committed or pushed:** no repository has been named.
- **The real program's advice for Anthropic's public plugin directory is not acted on:** `claude plugin validate` passes, and adds that a submission to that directory would need a README in the plugin folder, a licence and an icon. ARF is not submitted there, and the licence is the owner's decision, still open.

### Not correct before (kept here on purpose)

- **In 0.7.0 the checker would have refused the owner's package** on three counts: the five house parts, the words "Do not use" in the description, and any `agents` folder. The package was named as expected in the same file, and the contract, which the builder had read in full, says that the owner's packages stay byte for byte and may hold `agents/openai.yaml`. The rules were written for the files that were there.
- **In 0.7.0 the link check read only paths in back-ticks,** the form of ARF's own files. Markdown links and links to a heading were never checked in any skill.
- **In 0.7.0 the writing team's file said "Use short sentences".** The owner's package says that sentence length is a signal and not a rule, and warns against cutting a connected explanation into pieces. The line is gone; the package decides the prose.
- **In 0.7.0 a comment said that a paused study refuses the note of a guide.** It does not. The branch is for a record that fails its check, and it had no test.
- **Since 0.5.4 the browser test could fail by timing,** and no release check had shown it. The last release check of this version did: 3 of 12 runs failed on 2 Dec. The page is not at fault and is not changed: after an answer, the box under the conversation says "The team is working" for a fraction of a second longer than the conversation does. The test took the first for the second. Versions 0.5.4 to 0.7.0, which the owner has, hold the test as it was: there the release check can fail at this one test now and then.
- **The builder's closing message of 0.7.0 asked for "the patch and the two writing packages"** without the exact file names in that sentence. The owner had to ask which files were meant, and sent the record about the patch for the patch.

### Not correct the first time, in this build

- The first test of "a link out of the skill folder" pointed at a file that the test's copy of the plugin does not hold. It passed for the wrong reason. Found by taking the safeguard out; the test now points at files that exist.
- The removed-safeguard check found a second gap by taking one of two error kinds out at a time (W8).
- The first form of the rule for the `agents` folder would have stopped with an error if `agents` were a file. Corrected before the tests ran; it has a test now.

### Tests whose expectation changed

Three, all in `tests/unit/test_local_skills.py`, each because the package is here now: the catalog holds 7 skills and expects one absent package (was 6 and two); the writing team preloads two procedures (was one, with the sentence that both packages are absent); the example of "a binding to a package that is not in the plugin" uses the presentation package (was `academic-writing`).

One test changed **when** it looks, not what it expects: the browser test (W10). The button must still be there, and the model must still be the chosen one.

## 0.7.0 (2 Dec 2026)

Rules version `arf-rules-0.4` (unchanged). No rule of the kernel and no rule of the guard is changed; there is no new kind of event; a study made with the real archives of 0.5.4 and 0.6.0 opens with 0.7.0 and still opens with the older version afterwards. Plan: CR-0049. 555 tests (0.6.0 had 449).

Two triggers, both from the owner on 2 Dec 2026.

**1. The owner's use of a real study with runs** (a study named "RAG": the budget was set on the page to 5 experiments, and run J24 was in progress). The owner's words:

- On the box "Your next step / Nothing is running from this page right now. To go on, press the button under the conversation. / Set the budget": "Need to be more clear".
- On "Please read this first / This is what will be written into the record of your study: / Set the budget of 'RAG' to 5 experiments. / Yes, I decide this / No, go back" and then "You decided on the page: Budget set to 5 experiments. The research lead was told.": "current information is confusing to the user."
- "You have to consider while passing user instruction to accept or deny something or any new process the instructions will be well written and easy english, follow ASD-STE100 framework".
- "while downloading the packages or models the system must check the packages already available or not. if model and packages already in the system then no need to download only need to upgrade the system".
- "at the chat window allow users to upload files so that we users can pass their own context as well. allow max limit (so that users can pass huge no of files and doc)".
- "if the next process could not start parallel then do not ask to allow the job over and over that stays at the same state", with the lead's message "J24 is still running ... You have nothing to do now. I will report when J24 finishes." above the box "The team has stopped and waits for you ... Go on with the next step". The owner: "finish the current process fist and then ask user to allow go for the next step", and for that state: "'The team is working / You do not have to do anything now. The next step appears here when the team needs you.' would be the perfect message for the user".

**2. The second reviewer's feedback** (GPT): a contract for building skills and a report on its own candidate 0.5.5. The owner: "check this GPT feedback, if you find it is useful then use it." Both documents are in `docs/skills/received-2026-12-02/`. The patch file and the owner's two writing packages that the report names did not come with the message; `docs/skills/SOURCE_AUDIT.md` says point by point what was taken and what was not.

### What changed for the researcher

| ID | What changed | Test |
| --- | --- | --- |
| P1 | **While a run is in progress the page says "The team is working"** and names the run, with the owner's sentence under it. There is no "Go on" button in that state. The chip at the top and the card in "My studies" say the same. A decision that waits is still shown first. | `test_while_a_run_is_in_progress_the_page_says_that_the_team_works`, browser test |
| P2 | **When a run ends, the page tells the research lead by itself,** in the same conversation, so the lead's "I will report when J24 finishes" becomes true and nobody has to press "Go on". It looks every five seconds. It also notices a run that started and ended between two looks. It does not do this for a study that is paused or closed, after you pressed "Stop the team" (until you write again or decide something), while the lead is at work, or for a run that had ended before the page started. | `test_when_a_run_ends_the_page_tells_the_lead_by_itself`, `test_a_run_that_ended_between_two_looks_is_told_too`, `test_the_lead_is_not_told_when_the_researcher_stopped_the_team_or_paused_the_study`, `test_a_run_that_had_ended_before_the_page_looked_first_tells_nobody` |
| P3 | **Each decision that waits is one block: why the team needs it, then its button.** For the budget: "The team needs a budget before it can start a run on this computer. The budget is the limit for all runs together." The line "Nothing is running from this page right now. To go on, press the button under the conversation." is gone. | `test_each_waiting_decision_carries_its_reason`, browser test |
| P4 | **The confirm step says what happens.** Its title is the decision ("Set the budget"); its lines say what you set and what follows; its two buttons say what they do ("Set the budget to 5 experiments", "Go back"). The plan, a command, a change or a problem is shown where you must read it first; for the budget nothing is repeated. A decision without anything to fill in opens this step at once (one press less). After it the page says "The budget is 5 experiments. The research lead continues the work now." and only says that the lead continues when a lead on this page was told. | `test_the_confirm_step_says_what_happens_and_names_the_two_buttons`, `test_each_decision_says_what_happens_with_the_values_the_person_gave` |
| P5 | **These texts follow the writing rules of ASD-STE100 Simplified Technical English,** and a test holds all of them (more than 60) to the rules that a program can check: at most 20 words in a sentence, no contraction, no passive form, no "-ing" verb form outside a short list, no semicolon, at most six sentences in a block, one word for one thing (run, plan, step, budget, problem). The skill tells the lead to write its own requests the same way. | `test_plain_words.py` (9 tests) |
| F1 | **Files in the chat window.** "Add files" beside the message box, or drop files onto it: any number, one after the other, each up to 8 GB, written to the disk piece by piece into the folder `researcher-files` of the study. Each file shows as a chip that you can remove again. The research lead gets the list with your next message and reads text, PDF and image files. The panel lists "Your files for the team". | `test_a_file_goes_into_the_study_and_reaches_the_lead_with_the_next_message`, `test_many_files_are_listed_in_short_form_for_the_lead`, `test_the_lead_really_gets_the_note_about_the_files`, browser test |
| F2 | A file name cannot leave its folder; a second file of one name keeps both; an upload needs this computer, your session and the page; an empty file, a file over the limit, a file that would fill the disk and a file that did not arrive whole are refused and leave nothing; only a file that you added can be removed there. | the upload tests in `test_page_070.py` |
| D1 | **The system looks before it downloads.** `arf have NAME` says whether a package or a model is on the computer. When the team reserves a run, the command is read first: an install of packages that are all there, and a download of a model that is there, are refused with the reason and the way on (upgrade, or reinstall with a reason). When only a part is there, the team is told what is and what is not. The step where you allow a run shows the same. `arf machine` lists the downloaded models. The check stands aside when it cannot be sure: an upgrade on purpose, another environment or cache folder, a command that does more than download. | `test_have.py` (43 tests), `test_the_allow_step_shows_what_is_on_the_computer_already` |

### What changed for the team (from the second reviewer's feedback)

| ID | What changed | Test |
| --- | --- | --- |
| G1 | **Five procedures, one for each kind of team work, loaded with the agents:** `research-handoff` (all twelve), `scientific-evidence` (research team, evidence verifier), `experiment-design` (architecture team, experiment team, design reviewer), `research-code-validation` (coding team, code validation), `adversarial-review` (red team, devil's advocate, adjudicator, contribution panel). Each has purpose and boundaries, inputs, procedure, outputs and checks, failure and stopping, and points to the guides. Claude Code loads the full text of the skills that an agent names (its documentation, read on 2 Dec). Each agent file also says what to do when a procedure is not there. | `test_local_skills.py` (21 tests) |
| G2 | **A handoff has a form.** `arf template work-order` for a task, `arf template return-report` for the answer, with four states kept apart (produced, self-checked, reviewed, accepted), planned checks apart from done ones, and a bounded repair loop. | `test_the_handoff_forms_come_from_the_template_command` |
| G3 | **Four instruction conflicts corrected,** each real in this repository. The architecture team wrote run design files in every study type: now only where runs exist. The contribution panel asked every claim for a recorded result: now the evidence fits the kind of claim. The experiment team's first line named a command of the older rules and overlooked runs that start without asking: corrected, and `arf job reserve` now says which case holds. A blueprint called every claim untested: now the proposed claims, while verified background keeps its sources. | `test_the_four_instruction_conflicts_stay_corrected` |
| G4 | **Front matter that a strict reader accepts.** The skill and two agents had a colon followed by a space in a plain value since 0.1.0. All descriptions are folded text now. | `test_the_front_matter_reader_is_narrow_on_purpose`, `test_wrong_metadata_is_named` |
| G5 | **The test scenarios left the installed skill.** They hold the expected behaviour, and the plugin is what the team can read. They are in `evals/skills/research/` now (twelve: four new ones for this version), which the installer does not copy. | `test_the_expected_answers_of_the_scenarios_do_not_ship_with_the_skill` |
| G6 | **A catalog and a checker for the bundled skills:** `plugin/skill-catalog.json` (origin, bindings, the hash of each file) and `python3 tools/check_local_skills.py`, which the release check runs. It refuses programs, links, hooks and test answers inside a skill, a power in an agent file, and a binding to a package that is not there. | `test_local_skills.py` |
| G7 | **The record notes which guide a team was given.** `arf guide NAME` inside a study writes a line with the hash of the text, as `arf skills show` does for a library skill. | `test_the_record_notes_which_guide_a_team_was_given` |
| G8 | `docs/skills/`: `AUTHORING.md` (how to build a skill here), `EVALUATION_PLAN.md` (a matched comparison of two versions; not run), `SOURCE_AUDIT.md`. | read by the builder |

### What was not touched

The kernel's rules, gates, reviews, findings, budget and record; the guard; the interview; the question card; the model choice; the skill libraries and their switches; the twelve guides (their text is unchanged). The sentence that the kernel writes into the record for a decision ("Budget set to 5 experiments.") is unchanged; the page now shows its own sentence beside it.

### Not done, and why

- **The patch `ARF_0.5.5_Project_Update.patch` was not applied:** it was not supplied. This repository was also newer (0.6.0) than the snapshot it was made from.
- **The writing team does not load `academic-writing`, and nothing loads `academic-research-presentation`:** the owner's two packages were not supplied. The writing team's file says so and names `arf guide paper-writing` as its procedure. The catalog lists both as expected and absent.
- **Nothing was committed or pushed:** no repository has been named.

### Not correct before (kept here on purpose)

- **Since 0.5.4 the page offered "Go on" whenever no session ran,** also while a run that the team had started was in progress. "The team works" meant "a session runs". Runs with a yes exist since 0.5.0, and no test had a run in progress on the page.
- **Since 0.3.0 the confirm step spoke about the record, not about the person:** "This is what will be written into the record of your study", "Yes, I decide this". The note after it was passive: "The research lead was told."
- **Since 0.5.2 a too-long message was answered with "Put long material into a file in the study folder",** which sends a person to their file manager. The owner's rule of 1 Dec is that everything is done on the page.
- **Since 0.1.0 three front matters were not valid for a strict reader.** Claude Code read them on the owner's machine; the builder had only ever used that one reader.
- **Since 0.1.1, when the study types were added, four texts still spoke as if every study ran experiments.** The second reviewer found the kinds; the builder found the places.
- **In 0.6.0 the test scenarios, with their expected answers, shipped inside the plugin.**
- **In 0.6.0 `arf job reserve` always said "When the researcher has allowed it",** also when the researcher had let runs start without asking.

### Not correct the first time, in this build

- A new function took the name of a local variable and broke the menu; the existing menu test caught it.
- The first form of the download check refused `cd code && pip install pytest && python train.py`, a command that also does work, and read `echo pip install x` as an install. Both found by trying real command lines before the tests were written; both are tests now.
- Two tests of the builder were weak (one accepted any two files; one could not fail). Rewritten.
- The removed-safeguard check found six safeguards without a test: the first look of the run watcher, a run that ends in a paused study, two forms of a bad file list, a guide in a study whose record cannot be opened, and whether the lead really gets the longer text. Each has a test now.

### Tests whose expectation changed

- `test_easy.py`, the menu test: the two questions for the budget have new words ("How much can the team use?", "What do you count?").
- `test_everything_on_the_page.py`: the status line of a study whose team stopped; the note after a decision ("You accepted the plan (version 1). The team starts the work now." in place of "You decided on the page: ..."); the list of retired sentences got "Put long material into a file in the study folder".
- `test_browser.py`: the confirm step opens at once and has new words; the note after an instruction; the message for an empty box in a decision.
- `test_skill_folder.py`: the description is read as folded text; the scenarios are looked for outside the plugin; every skill of the plugin is searched for names that do not exist.

### Checked in the build workspace

| Check | Result |
| --- | --- |
| 555 tests, lint, type check | passed |
| Structural check of the bundled skills (`tools/check_local_skills.py`) | passed |
| Removed-safeguard check: 75 new safeguards, one at a time | passed (six were unguarded at first) |
| Real browser (headless Chrome): the new confirm step, the allow step, three files added and one removed, a message with files, a run in progress | passed; the builder read four screenshots |
| The real Claude Code program (2.1.334, not signed in): `claude plugin validate` for the plugin and the marketplace | passed; it lists the six skills as `arf:NAME` and the twelve agents |
| The same program: `claude plugin install` | passed; the six skill folders and the catalog are in its store, the scenarios are not |
| A study made with the real archives of 0.5.4 and of 0.6.0, opened with 0.7.0, a guide read in it, opened again with the old version | passed; the record verifies in both directions |
| A strict YAML reader on every front matter | passed |

### Not run

| Check | Why |
| --- | --- |
| **A live Claude Code session: that each agent really has its procedures loaded, that it can read the guides, and that approvals work as before** | The builder's Claude Code is not signed in. The documentation says that a skill name that is not found is skipped without an error, so this must be seen on a real host. |
| **The comparison of this version with the one before, under matched conditions** | Needs a signed-in host and held-out tasks. The plan is `docs/skills/EVALUATION_PLAN.md`. No sentence here claims better research. |
| The twelve scenarios | The same reason. |
| A check of the page texts against the dictionary of ASD-STE100 | The builder has the writing rules from summaries, not the standard's text or its list of approved words. |
| An upload of a file of several gigabytes | The largest file in the tests is small; the code writes one megabyte at a time and never holds a file in memory. |
| The download check against a real Hugging Face cache and a real Ollama | The tests build a cache folder of the documented form. |
| macOS, Windows, other browsers | As before. |

## 0.6.0 (2 Dec 2026)

Rules version `arf-rules-0.4` (unchanged). No rule of the kernel and no rule of the guard is changed; the record format is unchanged; a study made with 0.5.4 opens and continues, and still opens with 0.5.4 afterwards (tried with the real 0.5.4 archive: same events, same head). Plan: CR-0048. 449 tests (0.5.4 had 363).

Trigger: the owner on 2 Dec 2026, after saying that 0.5.4 works: "check their structure one skill.md file other folder script references expected_output assets ... that is the write form to build the skill files. not just a simple .md file now we have", and then: "Go over the internet, find the best skill techniques on github or any skill library and update our project. we are full focus on high quality academic ML/DL and AI research. so pick the skill that are related to our work and help us to boost the performance of our project."

What the survey found is in the project file `claude/skill-libraries-survey.md`. In short: the best technique is Anthropic's own public guide to writing skills (a short main file, deeper files read only when needed, templates, examples, a check-fix-repeat loop, at least three test scenarios), and four libraries fit academic ML and AI research.

### What changed

| ID | What changed | Test |
| --- | --- | --- |
| S1 | **The research skill is a structured folder now.** `SKILL.md` stays the process (276 lines) and gained a short part that points to the rest. Beside it: `references/` with 12 guides (problem and gap, claims, experiment design, statistics, evaluation of language models and retrieval systems, reproducibility, freeze and audit, review studies, theory and qualitative studies, paper writing, reviewing, the skill libraries); `assets/templates/` with a file to start from for the plan and for each of the 22 kinds of file; `examples/` with six filled files, each marked as invented; `evals/` with eight test scenarios. Every guide has a list of contents and ends with a checklist. The interview part of the skill is not changed, except for one sentence that names the plan template. | `test_skill_folder.py` (37 tests) |
| S2 | **The kernel hands these out by name,** so that no agent needs to know where the skill is installed: `arf guide` (the list), `arf guide NAME`, `arf template KIND` (before: three kinds; now the plan and all 22), `arf example NAME`. `arf status` names the guides and templates of the stage the study is in. The real lead of 1 Dec had to search for the form of the plan (`arf brief --help; arf template brief`). A name cannot reach a file outside the three folders. | `test_guide_template_and_example_work_in_any_folder_also_outside_a_study`, `test_status_names_the_guides_and_templates_of_the_stage`, `test_a_name_cannot_reach_a_file_outside_the_three_folders` |
| S3 | **A calculator for the numbers of repeated runs: `arf stats FILE`.** Mean, spread, a 95% bootstrap interval, the difference from the baseline with its interval, an exact permutation test, Holm's correction for several comparisons, and plain notes: no interval under three runs, and when the number of runs cannot reach p < 0.05 at all (five paired runs cannot). Standard library only, the same output for the same input, it reads no record and writes nothing. The skill and the agents are told never to work these numbers out themselves. | `test_stats.py` (24 tests, values worked out by hand) |
| S4 | **Four further skill libraries, by a short list for each.** The framework downloads only the folders of the skills it lists and hands out only those: 32 of the 177 skills of Scientific Agent Skills (K-Dense, MIT) for study design, statistics, literature, citations, writing, figures, review and the main ML libraries; the AI Research Writing Skill (MIT); 10 of 404 skills of the borghei Claude Skills library; 4 of 5 skills of Academic Research Skills. A skill that a library adds later is not offered until the list names it. A skill whose text tells the agent to work without the researcher is held back, as in the first library. No hook, server, agent or script of a library is loaded or run. The first library works as before. | `test_shelf.py` (25 tests) |
| S5 | **A library whose licence limits the use is off until the researcher switches it on.** borghei (MIT with the Commons Clause: not for a product that is sold) and Academic Research Skills (CC BY-NC 4.0: non-commercial use only) are not downloaded by default. Settings on the page has "Further skill libraries": each library with its licence in plain words and one button; a limited one shows its limit first and takes a second press. The guard refuses `arf skills library` to an agent, also wrapped. If a download fails, the library stays as it was. | `test_a_free_library_is_on_and_a_library_with_a_limited_licence_is_off`, `test_only_the_researcher_switches_a_library`, `test_the_page_shows_the_libraries_and_switches_one_on_and_off`, browser test |
| S6 | **The further libraries arrive without a terminal.** The download button of "Check my setup" takes them too; and when the page starts and the first library is there, the missing ones are fetched in the background. A command inside a session never starts a download. With automatic updates on they follow their newest version about once a day; a version that has none of the listed skills is not taken. | `test_it_looks_once_per_interval_and_never_downloads_by_itself_in_a_session`, `test_the_download_button_of_the_page_takes_the_further_libraries_too`, `test_a_version_without_any_listed_skill_is_not_taken` |
| S7 | **`arf skills find`, `list` and `show` search all libraries together.** A skill of a further library is shown with its library and licence, its use is recorded in the study, and the answer says: ARF comes first; ask with `arf ask`; a script or an install of the skill runs only as an allowed run; no paid service or API key without the researcher's yes. In a listing the research-method skills stand first. | `test_the_command_line_finds_shows_and_records_a_skill_of_a_further_library`, `test_both_kinds_of_library_are_searched_together` |
| S8 | **The twelve agents point to their guides.** Each producing team names the guide and the template for its files and uses `arf stats`; each reviewer reads `arf guide reviewing` and the guide of the work it reviews. | `test_a_guide_names_only_commands_guides_templates_and_examples_that_exist` |
| S9 | The build tool writes the kernel's own templates (claims, protocol, claim audit, exposure record) into the skill folder, so that the folder is complete; a test fails if that copy is stale. The release check reads the list of libraries and the notices. | `test_the_templates_of_checked_kinds_in_the_folder_are_the_kernels_own`, `tools/release_check.py` |

### What was not touched

The kernel's rules, gates, reviews, findings, budget and record; the guard's rules (one word was added to the list of commands that belong to the researcher); the interview; the sessions; the study page (the conversation, the next step, the panel); the model choice; the first skill library and its lock. On the page only "Check my setup" (one list) and "Settings" (one card) gained something.

### Not correct the first time (kept here on purpose)

- **Our skill was one file since 0.1.0,** although the library that we adopted on 1 Dec already showed the better form, and Anthropic's guide to writing skills is public. The builder took the content of that library and never looked at its form. The owner had to point to it.
- **The lead had no form for most files.** Three kinds had a template; the plan and 19 kinds had none.
- **The first full run of the new tests downloaded two real libraries from the internet,** because the list of libraries was not replaced in the shared test setup. A test must never reach the network. The shared setup now gives every test an empty list.
- **The first form of the refresh downloaded missing libraries during `arf status`,** so a session could have waited on a download. Now only the page does that, in the background.
- **`arf skills update` stopped early when a further library had news.** Found by the existing test of the hand update; now only news of the first library ends it.
- **One expected value in a test of the calculator was worked out wrongly by the builder** (the code was right), and one test of "same output every time" used data that did not vary, so it could not fail. Both found, the second by the removed-safeguard check.
- **A guide name was checked twice,** and the removed-safeguard check showed that the first check was the only thing between a name such as `../SKILL` and a file outside the folder. It has its own test now.
- **The reviewing guide said "fatal" where the kernel says "critical".** Found by reading the agent files beside it; a test keeps the words together.
- `arf status` offered the plan template also when a plan existed. Found when the 0.5.4 study was opened with the new version.

### Checked in the build workspace

- 449 tests, lint, type check; one test in a real browser (headless Chrome), with screenshots of Settings read by the builder.
- Removed-safeguard check: 55 new safeguards taken out one at a time; each is noticed by a test. Six were not at first; tests were added.
- **The real libraries:** a real download into a throwaway home. All 47 listed skills arrived and match their recorded hashes; only the listed folders arrived (K-Dense: 7.8 MB of a 522 MB repository). The first install of both default libraries took under four seconds here.
- **The real Claude Code program (2.1.334, not signed in):** `claude plugin validate` passes for the plugin and the marketplace, and `claude plugin install` puts all 53 files of the skill folder into its plugin cache.
- **A study made with the real 0.5.4 archive** opens with 0.6.0 and afterwards with 0.5.4 again, with the same record.

### Not shown by any of this

- **What a real model does with the guides.** The builder has no signed-in Claude Code. Whether the lead reads the guide of a stage, starts from the template, and uses `arf stats` is instructed and not enforced. The eight scenarios in `evals/` are written and have not been run.
- **Whether the work gets better.** No study has been run with and without the guides. "Boost the performance" is the aim of this version, not a result.
- **The content of the libraries.** For the listed version the builder read the description and section headings of all 47 skills, searched each by program for text against ARF's rules, and read one skill in full. The other 46 were not read in full, and no script of a library was run. The list says "listed", not "reviewed".
- The yes to the plan and the stages after it on a real host, as before.

## 0.5.4 (1 Dec 2026)

Rules version `arf-rules-0.4` (unchanged). The kernel, the guard, the record and the skill are not changed. Plan: CR-0047. 363 tests (0.5.3 had 358).

Trigger: the first full real interview on the page, by the owner, on 1 Dec 2026 with version 0.5.3 (study "Retrieval augment generation").

1. **The interview worked.** The lead read the computer without asking (Intel i7-10510U, 23 GB, NVIDIA MX250 with 2 GB, no ML packages), asked seven questions one at a time with `arf ask`, went on by itself after each answer, searched the field between the questions, took an answer in the owner's own words ("graph based and ontology"), recommended against an experiment that the laptop cannot carry, and handed in the plan of a review. The record holds 16 events and verifies. The owner: "good part is up to interview its working well and the interview is good for now."
2. **The page did not.** The owner: "once the interview finish it write ... Next step: Open the Research Framework page and press Say yes to the plan ... but there the no button to go for the next step"; "Send / Write your message first. ... always fix"; "other information is showing at down that does not make any seance to me"; "in the setting there is no option to change to model. so i do not know which model is working"; "you have to work on UI like a pro developer the ui is too poor now".

### What changed

| ID | What changed | Test |
| --- | --- | --- |
| U1 | **The next step is always right under the conversation,** in one box: the lead's question with its answers; or the buttons of what waits for you ("Say yes to the plan", "Allow run J1", a change to decide) with "Read the plan first"; or "Go on with the next step" when the team has stopped and nothing waits; or the note that the team is working, with "Stop the team". Before, the button for the plan stood at the top of the page, above the whole conversation. | browser test (`nextStep`, `nextIsUnderTalk`, `goOn`), `test_the_page_script_keeps_its_rules` |
| U2 | **A new study page.** The conversation is the middle of the page and keeps the height of the window. Beside it a panel shows the steps of the study as a short list; the plan, the files, the runs, the reviewers' findings, the other choices, the numbers, the full report and the folder are folded parts that open with a press and stay as you left them. The top of the study shows the step, whether the team works or waits for you, and the model. | browser test (`width`, the folded parts) |
| U3 | **The lead's text is shown as it is meant:** bold, lists and links, in a reading type. Before, the page showed the signs themselves (`**Question:**`). Only an http or https address becomes a link, and everything is still written as text nodes. Your own messages stand on the right. What the team does stands small between the messages. | `test_the_page_script_keeps_its_rules`, browser test |
| U4 | **The page redraws only when something changed,** and the conversation keeps its place while you read. Before, it jumped to its end every six seconds. | browser test (a file stays open across a look) |
| U5 | "Write your message first." no longer stays on the page: an empty box sends nothing and shows nothing, and any message under the box goes away when you type. The sentence about Claude Code under the box moved into the folded part "About this study and this conversation". | browser test (`emptySend`) |
| M1 | **The model.** Settings has "The model that does the work": the model that Claude Code is set to (as before), Fable, Opus, Sonnet, Haiku, or another model by its name. Each session of the conversation and of the live test gets the choice. The top of each study shows the model that Claude Code reported at the start of its last session. A name with anything but letters, digits, dot, dash, colon and brackets is refused. | `test_without_a_choice_claude_code_uses_its_own_model_and_a_choice_goes_on_the_command_line`, `test_the_settings_keep_the_model_and_refuse_what_is_not_a_model_name`, `test_a_session_uses_the_chosen_model_and_the_page_shows_the_model_that_worked` |
| V1 | **After an update a conversation starts fresh from the record** at its next message, with a note. A continued session still holds the older text of the skill, so the lead would work by the older rules. Found while finishing 0.5.3. | `test_after_an_update_the_conversation_starts_fresh_from_the_record` |

### Not correct before (kept here on purpose)

- Since 0.3.0 the page was built card by card. No one had looked at it as a whole with the eyes of the person who uses it.
- Since 0.4.0 the page redrew itself every six seconds and moved the conversation to its end, also while the person read an earlier message.
- Since 0.4.0 the lead's markdown was shown as raw signs.
- Since 0.5.2 a message under the message box stayed until the next successful send.

### Tests whose expectation changed

- `test_browser.py` follows the new page: the next step in place of the card "Waiting for you"; folded parts are opened before they are read; the status is read from the top of the study; the conversation has no label above the person's own messages. The window of the test browser is 1360 by 1000 now, a desktop size.

### Checked in the build workspace

- 363 tests pass. `ruff` and `mypy --strict` are clean.
- Removed-safeguard check: 7 new safeguards, each removal makes a test fail.
- **A real headless Chrome** walks the new page from the first study to the model choice. The builder read the screenshots of the study page.
- **The real Claude Code (2.1.333):** `--model opus`, `sonnet`, `haiku` and `fable` are accepted and resolved by the program (`claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`, `claude-fable-5-2`); a full name is taken as it is; a name that it does not know is taken at the start with a warning, so a wrong name shows as a failed session with its reason, not at the moment of saving.
- Every session in the tests is the stand-in.

### Still open

- **The yes to the plan and everything after it has not run for real:** steps 2 to 8, the reviewers, a run with the researcher's yes.
- The model choice has not run with a signed-in Claude Code. The page does not set the effort level.
- The look of the page is the builder's first pass at a real design. The owner has not seen it. The lists "My studies", "Check my setup" and "Settings" got the new colours and type, not a new layout.
- From earlier versions, unchanged: three things happen outside the browser; a decision taken while the team works waits in memory; the other plugins of the person's Claude Code load in the page's sessions; the live test is not extended; the terminal menu cannot remove a study; `arf machine` reads NVIDIA GPUs only.

## 0.5.3 (1 Dec 2026)

Rules version `arf-rules-0.4` (unchanged; two new kinds of event, `question.ask` and `question.answer`). Plan: CR-0046. 358 tests (0.5.2 had 317).

Trigger: the first real conversation on the page, by the owner, on 1 Dec 2026 with version 0.5.2 (Claude Code 2.1.332).

1. **It worked for the first message.** The owner wrote "which retrieval system is better for Multi-hop Q&A". The lead used the skill, read the record with `arf status` and answered on the page. This is the first real session of the conversation on the page.
2. **The interview was not what the owner wants.** The lead sent three questions in one message, each with a list of letters, and the third asked what computer power there is. The owner: "This kind of interview question is not good. First of all questions should be come one after another from surface level to detail. from plan to objective, how a senior scientist drive a junior to find best problem . You have hardware access then why you asking that. you must recommend that based on the available system we can run this or we have to wait to get additional resources." And: "The interview question will appear one after another and user can select any on the given option or write by selecting other to get user input".
3. **The next step ended with "The session ended without an answer. Send your message again."** The owner: "why session ended". The page could not say why: it had sent the error output of Claude Code to nowhere.

### A. The interview

| ID | What changed | Test |
| --- | --- | --- |
| I1 | **One question at a time, in the kernel.** `arf ask "QUESTION" --option A --option B [--recommend N] [--why TEXT]` records one question of the research lead with two to six answers to choose from. The kernel refuses a second question while one is open, a question from any other role, and a question in a paused or closed study. | `test_the_lead_asks_one_question_with_options_and_the_record_keeps_it`, `test_a_second_question_waits_until_the_first_is_answered`, `test_a_question_that_is_not_well_formed_is_refused`, `test_only_the_research_lead_asks_and_not_in_a_paused_study` |
| I2 | **Only the researcher answers.** `answer` is a researcher's command: the guard refuses it to the agent in every form, and without a terminal it is refused. An answer is one of the answers offered or the researcher's own words, given once, kept in the record with the authority "user". The lead cannot fill in the interview itself. | `test_the_researcher_answers_with_an_option_or_with_own_words`, `test_an_answer_needs_exactly_one_form_and_an_open_question`, `test_the_agent_cannot_answer_its_own_question`, `test_the_lead_may_ask_about_decisions_and_a_hidden_answer_is_still_refused` |
| I3 | **The page shows the question as a card:** the question, why it matters, each answer as a button, a mark on the answer that the lead recommends, and "Other" with a box for the researcher's own words. One press is the answer. It shows in the conversation as the researcher's line, and the lead gets it as its next message and goes on. The card of the study says "The research lead has a question for you." | `test_the_page_shows_the_open_question_and_one_press_answers_it`, `test_other_takes_the_researchers_own_words`, `test_an_answer_that_does_not_fit_is_refused_and_nothing_is_recorded`, `test_an_interview_on_the_page_goes_question_by_question`, browser test |
| I4 | **The lead looks at the computer and does not ask.** `arf machine` prints the processor, the memory, each NVIDIA GPU with its memory, the free disk space, the Python version and the usual ML packages. "No GPU" and "the GPU could not be asked" are kept apart, and half an answer is not written as a fact. | `test_the_machine_report_names_the_gpu_and_its_memory`, `test_the_machine_report_says_plainly_when_there_is_no_gpu_or_it_cannot_be_asked`, `test_arf_machine_works_with_and_without_a_study_and_is_not_a_researcher_command` |
| I5 | **The skill teaches the interview of a senior scientist.** Before the first question: read what was given, run `arf machine`, never ask what the computer can tell, say what can run here and what would need more. Then one question at a time with `arf ask`, each with real choices and the lead's own recommendation, from the broad aim to the details: the aim, the use, the sharper problem (after a short look at the field, the lead offers two to four versions and recommends one), the measure, the kind of study, the edges, the result that would change their mind. The old rule "otherwise two to four connected questions" is gone. | `test_the_skill_teaches_the_interview_of_a_senior_scientist` |
| I6 | The terminal menu, `arf status` and the report know the question too: one list of choices for the menu and the page; `arf status` tells the lead where the researcher answers; the report lists every question with its answer. The status of a study with an open question is "waiting for the researcher". | `test_the_menu_and_the_page_get_the_question_from_one_list`, `test_the_terminal_menu_answers_with_an_option_or_with_own_words`, `test_the_command_line_asks_and_tells_the_lead_to_stop_and_wait`, `test_the_report_keeps_the_questions_and_the_answers` |

### B. Why a session stopped

| ID | What changed | Test |
| --- | --- | --- |
| S1 | **A message goes to Claude Code through its input, not as an argument.** As an argument, a message that starts with a dash is read as an option, and the real program stops at once with "unknown option" and prints nothing else. That gives exactly the note the owner saw. Measured on the real program (2.1.333): "- d, and for 2 take c" as an argument gives exit code 1 and no output line; through the input it is accepted, also with `--resume`, and the text arrives unchanged. Whether this was the cause on the owner's machine is not known. | `test_a_message_that_starts_with_a_dash_is_answered`, `test_the_message_is_not_a_command_line_argument` |
| S2 | **When a session stops without an answer, the page says what Claude Code said,** with its exit code, and keeps it in `~/.adaptive-research-framework/logs/sessions.log`. | `test_when_a_session_stops_the_page_says_what_claude_code_said` |
| S3 | A stop that Claude Code reports itself carries its reason in the field `errors`, not in `result` (seen on the real program). The page reads it. Before, the note ended after "stopped with a problem:". | `test_a_stop_reported_by_claude_code_is_shown_with_its_reason` |
| S4 | **If Claude Code no longer has the conversation of a study** ("No conversation found with session ID"), the page says so, starts a new conversation with the same message and tells the lead to read the record first. Nothing in the record is lost. One new start, no loop. | `test_a_conversation_that_claude_code_lost_starts_again_from_the_record` |

### C. Smaller things

| ID | What changed | Test |
| --- | --- | --- |
| W1 | The conversation says in plain words what the lead does: "The lead looks at where the study stands" for `arf status`, "The lead looks at what this computer has" for `arf machine`, "The lead hands in the plan". The question command is not shown as a line, because the card shows the question. A line that has anything more in it (`;`, `&&`, a pipe) is always shown as it is. | `test_what_the_lead_does_is_said_in_plain_words` |
| W2 | The first message tells the lead that `arf` is on the PATH and to start with `arf status`. The real lead had used three commands to find it. | `test_the_skill_teaches_the_interview_of_a_senior_scientist` |
| W3 | Two pages at once: when the older page stops, it no longer deletes the port that the newer page wrote for the guard. A new page says when an older one seems to run still. | `test_an_older_page_that_stops_does_not_hide_the_newer_page_from_the_guard` |

### Requirements map

R03 (interview in small rounds) is now "Replaced": the owner's instruction of 1 Dec 2026 puts one question at a time in its place, and the kernel holds it. R09 (resources) moves from "Missing" to "Instructed": `arf machine` reads them and the skill tells the lead to write them into the plan; nothing classifies them. R06 has a new note. Counts: 15 enforced, 19 partial, 6 instructed only, 10 missing, 2 replaced.

### Not correct before (kept here on purpose)

- **"A page session cannot run other programs"** was written in 0.4.0, corrected in 0.5.0 and written again in 0.5.2 ("It cannot start another program itself"), each time from the tool list and never from a real session. The real lead ran `ls -la`. Claude Code allows its own read-only commands beside the listed tools. The texts now say this.
- **Since 0.4.0 the page threw away the error output of Claude Code** (`stderr` went to nowhere) and did not report the exit code.
- **Since 0.4.0 every later message of a conversation was a command-line argument.** The first message was safe only because the page puts its own words in front of it.
- **Since 0.1.0 the skill allowed several questions in one message** and told the lead to ask about "the resources they can really use (hardware, ...)".
- The stand-in `tests/fakes/claude` accepted every message in every form, so no test could see a session that stops at once.

### Tests whose expectation changed

- `test_sessions.py`: the command line has no message in it any more; the note of a session that dies names the exit code. `test_browser.py`: "The lead looks at where the study stands" in place of "The lead runs: arf status".
- In the new test file, before release: the count of "could not be continued" looked at every line and found the words also in the stand-in's echo of the new first message; it now counts notes. The stand-in answered "ready" to any message with the letters "ready" in it ("already"); it now looks for the live test's own sentence.

### Checked in the build workspace

- 358 tests pass. `ruff` and `mypy --strict` are clean.
- Removed-safeguard check: 34 new safeguards, each removal makes a test fail.
- **The real Claude Code (2.1.333, not signed in there):** the page's own session code sent two messages that start with a dash, the second with `--resume`. Both reached the program and got its normal last line (here: not signed in). As arguments, the same messages stop it with "unknown option". An id that the program does not know gives `errors: ["No conversation found with session ID: ..."]`, which is what S3 and S4 read.
- **A real headless Chrome:** the card of a study says that the lead has a question; the question card shows the answers, the recommendation and "Other"; an own answer is recorded; in a study started on the page the stand-in lead asks, one press answers, the answer shows as the person's line, and the lead goes on in the same session.
- `arf machine` on the build machine: "Intel Xeon, 2 cores; 7 GB; No NVIDIA GPU was found; 29 GB free; Python 3.13; scikit-learn, numpy, pandas".
- Every session in the tests is the stand-in. **What a real lead does with the new skill is not shown:** whether it asks with `arf ask`, one question at a time, in the order given, and whether its recommendations are good.

### Still open

- **The cause of the stop on the owner's machine is not known.** S1 removes one sure cause. S2 will name the cause if it happens again.
- The kernel can hold the lead to one open question. It cannot hold it to good questions, and it cannot stop the lead from writing a second question as plain text in its message.
- `arf machine` reads NVIDIA GPUs only. It does not know cloud credits or paid access to a model; the lead may still ask about those. It reads the packages of the Python that runs `arf`.
- An answer is given once. A correction is a message to the lead; the record keeps the first answer.
- From 0.5.2, unchanged: three things happen outside the browser (install, starting the page, signing in); a decision taken while the team works waits in memory; the other plugins of the person's Claude Code load in the page's sessions; the live test is not extended; the terminal menu cannot remove a study.

## 0.5.2 (1 Dec 2026)

Rules version `arf-rules-0.4` (unchanged). Plan: CR-0045. 317 tests (0.5.1 had 291).

Trigger: the first real use of the page, by the owner, on 1 Dec 2026 with version 0.5.1.

1. The setup check showed five parts as "Works", and the live test showed all four lines as "Works" (Linux, Claude Code 2.1.332): a session starts, the guard refuses code before the plan is checked, the guard refuses the researcher's decision to the agent, and a reviewer works as a separate sub-agent (`arf:red-team`).
2. Then the owner started a study. The page stayed on the list and showed a terminal line. Three presses made three studies of one name. The owner's words: "check this also check there is no remove (x) button to remove previous conversation", and: "why from the frontend it ask me to go to the command prompt again. everything i want to control from this browser".

### A. Everything happens on the page

| ID | What changed | Test |
| --- | --- | --- |
| P1 | "Start" opens the new study on the page, with the box to write to the research lead. No terminal line. | `test_a_new_study_opens_on_the_page_and_nothing_sends_the_researcher_to_a_terminal`, browser test |
| P2 | No text sends the researcher to a terminal or to a Claude Code window any more: the installer's last words, the answer of "Start", the status line, the text under the conversation box, the hint of the setup check, the note after a session that gave no answer, four places in the skill, and the kernel's hints to the lead (after `arf brief propose`, and `arf status` now names the button to press). | `test_no_text_sends_the_researcher_away_from_the_page`, `test_the_kernel_tells_the_lead_to_name_the_button_on_the_page`, `test_the_skill_names_the_page_for_every_decision` |
| P3 | **After a decision on the page the team goes on by itself.** The lead of that study's conversation gets a message ("From the Research Framework page: ...") in the same session. This holds for: yes to the plan, the budget, a change, an overrule, an instruction, start again, yes to a run. A pause, a stop and the way runs are allowed call nobody. A study without a conversation on the page gets no session (its lead may work in a Claude Code window). If the team is at work, the message waits until that work ends. After "Stop" nothing starts by itself. | `test_a_decision_on_the_page_tells_the_lead_to_go_on`, `test_a_decision_wakes_no_one_without_a_conversation_and_a_pause_wakes_no_one_at_all`, `test_a_decision_taken_while_the_team_works_reaches_the_lead_afterwards`, `test_after_stop_nothing_starts_by_itself` |
| P4 | The line "Right now" says whether a session from the page runs at this moment. Before, a study in the state "working" showed "The team is working" also when nothing ran, so a person would wait for nothing. Now: "Nothing is running from this page right now. To go on, write to the research lead, for example: go on." | `test_the_page_says_whether_the_team_works_right_now` |
| P5 | **The team's files can be read on the page** ("What the team has written"): each registered file, its first 200,000 characters, with a note if it changed after it was handed in. Only registered files, only of a listed study, and only if the file really lies inside the study folder. | `test_the_teams_files_can_be_read_on_the_page`, `test_a_file_that_was_swapped_for_a_link_or_is_huge_is_not_served_whole` |
| P6 | Text that a person opened (a file, what a run printed) stays open while the page looks again. The page does not redraw while text is selected. A message such as "You already have a study with this name" stays until the next action. | browser test (`fileStaysOpen`) |
| P7 | The line for a Claude Code window moved behind a link at the bottom of the study page ("Where this study is kept, and another way to work on it"), with the words "You do not need the line below." | browser test |

### B. The list of studies

| ID | What changed | Test |
| --- | --- | --- |
| L1 | One press makes one study. The same name twice is refused (capital letters and spaces do not count), also when many presses arrive at once. The button is switched off while it works. | `test_the_same_name_twice_is_refused_and_no_second_folder_is_made`, `test_many_presses_of_start_at_once_make_one_study` |
| L2 | Each card shows the folder of the study and its last change, and says "Nothing in it yet" for an empty one. Practice studies are numbered. | `test_each_card_says_its_folder_its_last_change_and_whether_anything_is_in_it`, `test_practice_studies_are_numbered_so_that_they_can_be_told_apart` |
| L3 | **Each card has a "Remove" button.** It works in two steps: the page says what will happen, then the person says yes. A study with nothing in it is removed and its empty folder is deleted. A study with work in it is taken off the list only: nothing is deleted, and "Settings" can put it back. | `test_an_empty_study_is_removed_in_two_steps_and_its_folder_is_deleted`, `test_a_study_with_work_leaves_the_list_and_keeps_every_file`, `test_a_study_taken_off_the_list_can_be_put_back_on_the_page` |
| L4 | What "nothing in it" means, so that nothing can be lost: the record holds its first line only, nobody has talked in the study, and the folder holds nothing but the record. A folder or a record that is a link is never followed. The study is looked at again when the person says yes, and a change in between stops the removal. A yes works once and for five minutes. Nothing is removed while the team works in the study. | `test_an_empty_record_beside_other_files_is_not_deleted`, `test_a_conversation_counts_as_work`, `test_removal_does_not_follow_a_link_out_of_the_study`, `test_a_study_that_changed_after_the_first_step_is_not_removed`, `test_a_yes_that_waited_too_long_removes_nothing`, `test_removal_is_refused_for_what_is_not_a_listed_study_and_while_the_team_works` |
| L5 | A record that cannot be read no longer breaks the list. It is shown as damaged, it can be taken off the list, and it is never deleted. | `test_a_broken_record_does_not_break_the_list_and_can_be_taken_off_it` |

### C. From the check of the owner's results

| ID | What changed | Test |
| --- | --- | --- |
| C1 | The setup check names the version of the framework that Claude Code holds. A version other than the page's is a "Problem" with what to do. If Claude Code does not say the version, the line is "Not known yet". | `test_the_setup_check_names_the_plugin_version_and_reports_an_old_one` |
| C2 | The readme says what ran on a real machine on 1 Dec 2026 and what is still unverified. | read by hand |

### Not correct before (kept here on purpose)

- **Since 0.4.0 the page had the conversation, and the words around it still said "go to Claude Code".** The installer ended with "The conversation with the research lead happens in Claude Code". "Start" answered with a terminal line. The skill told the lead to send the researcher to a terminal for the yes to the plan, for a change and for stopping. The kernel told the lead the same after `arf brief propose`. The browser test asserted that the terminal line appears.
- **Since 0.5.0 the page and the guide said that a page session "may not run other programs" and that a study with code needs a Claude Code window.** 0.5.0 had corrected this in the readme, the skill and the change log only.
- **Since 0.3.0 a record file that is not a record made the whole list fail** with "Something went wrong inside the page". Found while writing the removal test for a broken record.
- **Since 0.3.0 "Show what it printed" closed again within six seconds,** because the page redraws itself.
- **Since 0.3.0 the test of the setup check fed "Version: 0.3.0" for the plugin and expected "Works".**
- A decision on the page reached nobody. "The team is working" stood on the page while no session ran.

### Tests whose expectation changed

- Because the path changed: the answer of "Start" (`test_web.py`), the browser test (the study page after "Start" in place of the terminal line; the idle line in place of "The team is working."), the installer's last words (`test_easy.py`), the message of a researcher command without a terminal (`test_cli.py`), the setup check (plugin version, hint).
- In the new test file, before release: the idle line was first "not working right now" and became "Nothing is running from this page", because the page cannot see a Claude Code window. The note after "Start" was shortened, because it repeated the line below it. The browser script first looked for a study by its name; two studies of the test have one name, so it now reads the folder on the card, as a person would.
- The removed-safeguard check showed that a link check on a file was not needed beside the check that the file lies inside the study. It was removed.

### Checked in the build workspace

- 317 tests pass. `ruff` and `mypy --strict` are clean.
- Removed-safeguard check: 34 new safeguards, each removal makes a test fail.
- **A real headless Chrome walks the new path:** "Start" opens the study with the box; the same name is refused; "Remove" with "No" keeps the study and with "Yes" deletes the empty folder; a study with work goes off the list, appears under Settings and comes back with its conversation; a file stays open across a refresh; a decision after a conversation reaches the lead.
- **The real Claude Code (2.1.333 in the build workspace):** with 0.5.1 installed, the new setup check said "Problem: Claude Code holds version 0.5.1 of the framework. This page is version 0.5.2." After the installer of 0.5.2 ran over it, `claude plugin list` showed `Version: 0.5.2` and the check said "Works". The same rehearsal from 0.3.0 to 0.5.1 gave 0.5.1.
- Every session in the tests is the stand-in `tests/fakes/claude`. That the real research lead goes on after a decision is not shown.

### Still open

- **No real conversation over several messages has run.** The live test ran four single sessions. The automatic "go on" after a decision uses `--resume`, which only the stand-in has answered so far.
- Three things still happen outside the browser: the install, starting the page (the program entry or `arf app`), and signing in to Claude Code. The page stops when its window is closed.
- A decision taken while the team works is kept in memory until that work ends. If the page is stopped in between, the lead learns of it at its next `arf status`.
- The other plugins of the person's Claude Code also load in the page's sessions, with their skills and hooks. The owner saw "SessionStart:startup hook failed": that hook belongs to another plugin (`agent-protocols`), which builds its answer by hand and breaks the JSON. ARF has one hook, before each tool call. ARF's skill says that ARF comes first; nothing enforces it against another plugin's skill.
- The live test does not yet report the plugin version, try another program through `Bash(arf:*)`, or send a second message.
- The terminal menu cannot remove a study.

## 0.5.1 (1 Dec 2026)

Rules version `arf-rules-0.4` (unchanged). Plan: CR-0044, and decision D9 reworded. 291 tests (0.5.0 had 277).

Trigger: the owner changed one rule of 0.5.0. In 0.5.0 the installer took one fixed version of the skill library, a check told the researcher when a newer one existed, and only the researcher moved to it. The owner's words: "The system will automatically find the updated version. here user no need to check and give confirmation."

### A. The skill library keeps itself up to date

| ID | What changed | Test |
| --- | --- | --- |
| U1 | Automatic updates are the default. About once a day the system asks the library's home for a newer version and moves to it. Nobody has to check or confirm. | `test_automatic_updates_are_the_default`, `test_the_system_moves_to_a_newer_version_by_itself`, `test_it_looks_once_a_day_and_not_at_every_command` |
| U2 | When it looks: when the page starts, at `arf status` (the start of a session), and at every `arf skills` command, if a day has passed. | `test_the_page_looks_for_a_newer_version_when_it_starts`, `test_a_study_notes_that_the_library_moved_while_it_ran` |
| U3 | The installer takes the newest version, not a fixed one. | `test_an_install_takes_the_newest_version` |
| U4 | No network: it carries on with what it has, without an error. Two programs never update at the same time. | `test_without_the_network_it_carries_on_with_what_it_has`, `test_two_programs_do_not_update_at_the_same_time` |
| U5 | The researcher can turn the automatic updates off and on: Settings on the page, or `arf skills manual` and `arf skills auto`. With updates off, 0.5.0's rule holds again. `arf skills update` needs no code while updates are automatic. | `test_with_automatic_updates_off_nothing_moves_by_itself`, `test_the_page_shows_and_switches_the_automatic_updates`, `test_an_update_by_hand_needs_no_code_while_updates_are_automatic` |

### B. What protects a study now that nobody reads a new version first

| ID | Protection | Test |
| --- | --- | --- |
| G1 | **A skill that tells the agent to work without the researcher is held back by its text,** not only by its name. The words looked for ("do not ask the user for permission", "never stop", "fully autonomous" and similar) were tested on the 98 skills of the reviewed version: only the library's orchestrator has them. | `test_a_new_skill_that_tells_the_agent_to_work_without_the_researcher_is_held_back` |
| G2 | A new version with no skills in it is not taken. The old version stays, and the page says so. | `test_a_broken_new_version_is_not_taken` |
| G3 | A study notes each move of the library while it was open, and the version of each skill it was handed. | `test_a_study_notes_that_the_library_moved_while_it_ran` |
| G4 | The agent cannot switch the updates or start one by its own command. | `test_the_agent_does_not_steer_the_updates` |
| G5 | As before: a changed or new skill is marked "not reviewed by ARF" for the agent; hooks and servers of the library are never loaded; the skill says ARF comes first; and **a run on your machine still needs your yes**, whatever a skill says. | tests of 0.5.0 |

### Not correct the first time (kept here on purpose)

- While changing the page server, an edit by position cut out six methods that lay between its start and its end. The tests failed at once (10 of them). The file was restored from the delivered 0.5.0 archive and changed again with exact matches.

### Checked in the build workspace

- 291 tests pass. `ruff` and `mypy --strict` are clean.
- Removed-safeguard check: 16 safeguards of the automatic update, each removal makes a test fail.
- **A real automatic update:** an older real version of the library (70 skills) was installed from GitHub in a throwaway folder. The system then moved by itself to the newest version: 3 skills changed, 29 new, 1 removed, no hooks or servers, nothing held back besides the two skills excluded by name.
- A real headless Chrome switches the automatic updates off on the Settings tab.

### What you should know about this choice

- New third-party text now reaches the agents without anyone reading it first. The protections in part B are automatic, and they are guardrails: the text check knows a list of phrases, and a skill can say the same thing in other words.
- The mark "not reviewed by ARF" will appear on more skills as the library moves away from the version this framework was reviewed with (1.7.2).
- A study that runs for weeks may use two versions of a skill. The record shows which.

## 0.5.0 (1 Dec 2026)

Rules version `arf-rules-0.4`. Plan: CR-0043 and decision D9. 277 tests (0.4.0 had 238).

Trigger: the owner read the analysis of the AI Research Skills Library of Orchestra Research and decided:

1. Keep ARF's control: the researcher confirms the plan, reviewers accept before the work goes on, and a study may stop honestly.
2. **The framework is for AI and machine learning research only.** (Before: any researcher.)
3. Training and other programs run on the researcher's machine, guided by the agent, after the researcher has accepted them.
4. The library changes often, so ARF needs a way to check it and to update during the work.
5. The library's orchestrator is not the comparator for our paper.
6. Update the package before any further test.

### A. Three checked files: claims, experiments, audit

The format follows the Agent-Native Research Artifact schema of the library (MIT licence, see `THIRD_PARTY_NOTICES.md`).

| ID | What changed | Test |
| --- | --- | --- |
| K1 | The `claims` file is checked: each claim is a block `## C01: title` with a Statement, a Status and Falsification criteria. Free text is refused. | `test_the_kernel_refuses_a_claims_file_that_is_not_in_the_format`, and the format tests in `test_claims.py` |
| K2 | In studies that run experiments, the `protocol` is checked: each experiment `## E01` names the claims it tests, its setup, procedure, metrics, expected outcome and baselines. Every open claim must have an experiment. | `test_a_protocol_must_test_every_open_claim_with_known_ids` |
| K3 | If the claims change, the protocol and the audit must be registered again. | `test_a_protocol_is_checked_against_the_claims_and_must_be_checked_again_when_they_change` |
| K4 | An experiment now ends its stage 6 with a `claim-audit`: every claim gets its final status, and a supported or refuted claim names its evidence. A new freeze removes the old audit. | `test_an_experiment_ends_with_an_audit_of_every_claim` |
| K5 | `arf template claims|protocol|claim-audit` and `arf check KIND FILE`. | `test_the_command_line_gives_templates_and_checks_files`, `test_the_templates_pass_their_own_checks` |
| K6 | A record made under earlier rules replays under those rules (`spec.at_least`). | `test_a_record_made_under_earlier_rules_keeps_its_free_form_files`, `test_a_record_made_under_earlier_rules_starts_runs_as_before` |

### B. Runs that the researcher allows

| ID | What changed | Test |
| --- | --- | --- |
| J1 | Before a run is reserved, the team writes what it expects (`--expect`) and which experiment it belongs to (`--experiment E01`). The expectation is in the record before any result exists. A setup step, such as an install, costs 0. | `test_a_run_says_what_it_expects_before_it_is_reserved` |
| J2 | A run starts only after the researcher's yes: `arf allow J1`, or the button "Allow run J1" on the page, which shows the exact command, its cost and the expectation. A changed plan takes the yes away. | `test_a_run_waits_for_the_researcher_and_starts_only_after_the_yes`, `test_a_changed_plan_takes_the_yes_away`, `test_the_page_shows_runs_and_takes_the_yes` |
| J3 | The researcher can give a standing yes inside the budget (`arf runs auto`, or the choice on the page) and take it back (`arf runs ask`). | `test_the_researcher_can_let_runs_start_without_asking_inside_the_budget` |
| J4 | `arf job start J1` runs the command in the background, so training can take hours. The kernel keeps the output (`runs/J1/output.log`), records the end and the exit code, and settles the cost. `arf job status` and `arf job output` show it. | `test_a_run_starts_in_the_background_keeps_its_output_and_settles_itself`, `test_a_failed_run_is_recorded_as_failed`, `test_the_supervisor_runs_only_a_run_that_the_kernel_has_started` |
| J5 | `arf job result J1 NAME VALUE "note"` records a measured value with its run. | `test_a_result_is_recorded_with_its_run` |
| J6 | The guard refuses `allow` and `runs` to the agent. | `test_the_agent_cannot_allow_its_own_run` |
| J7 | The page shows a "Runs on this computer" card with state, command, expectation, results and the printed output. | the browser test |

### C. The AI and ML skill library

| ID | What changed | Test |
| --- | --- | --- |
| P1 | `pack.json` pins the library at the commit ARF was reviewed with (`773a5294…`, release 1.7.2, 98 skill files, each with its hash). The installer downloads exactly that version to `~/.adaptive-research-framework/packs`. Nothing of the library is copied into ARF. | `test_the_lock_pins_a_commit_and_the_hash_of_every_skill`, `test_install_gets_exactly_the_pinned_version`, `test_the_shipped_lock_is_complete_and_names_what_we_adapted` |
| P2 | `arf skills find WORDS`, `arf skills list --phase idea|design|build|run|write|review`, `arf skills show ID`. A study's record notes each skill it was handed. | `test_skills_are_found_by_words_and_by_phase`, `test_the_command_line_lists_shows_and_records_the_use_in_the_study` |
| P3 | Two skills are never handed out: the library's orchestrator (`autoresearch`), because it works without the researcher, and its session recorder, because the kernel keeps the record. | `test_the_orchestrator_that_works_without_the_researcher_is_never_handed_out` |
| P4 | **The update method.** `arf skills check` asks the library's home for a newer version and remembers the answer. Only the researcher moves to it (`arf skills update`, or the button on the page). After an update each skill is marked: reviewed, changed since ARF reviewed it, or new and not reviewed. The report also names the parts of ARF whose source files changed, and warns if the new version carries hooks or servers. | `test_a_check_sees_a_newer_version_and_says_what_changed`, `test_an_update_moves_to_the_new_version_and_marks_what_was_not_reviewed`, `test_only_the_researcher_updates_the_library`, `test_without_the_network_a_check_says_so_and_changes_nothing` |
| P5 | The page shows the library under "Check my setup": installed or not, version, what is unreviewed, a check button and an update button. | the browser test (the "not installed" state) |
| P6 | `tools/pack_lock.py` writes the lock after the builder has reviewed a version. | used to make the shipped lock |

### D. The skill and the teams

| ID | What changed |
| --- | --- |
| T1 | The skill says that ARF is for AI and ML research and that ARF comes first: a skill says how, ARF says when. Any instruction to go on without the researcher, not to ask, or never to stop is not followed. |
| T2 | New sections: the skill library, the three checked files, runs. The lead runs `arf skills check` at the start of a study and tells the researcher when a newer version exists. |
| T3 | A rule for every study: never write a reference from memory. |
| T4 | The reviewers got concrete checks, adapted from the library's rigor reviewer, with credit: evidence that fits the kind of claim, usable falsification criteria, baselines, ablations, statistics, scope, an honest record of failed attempts. ARF uses the checks and not the scores or grades. |
| T5 | The producing teams are told where their tools are: templates, the skill library, the run commands. |

### Not correct before (kept here on purpose)

- **0.4.0 said that a session started from the page "may not run other programs". That was wrong.** Such a session may use the `arf` commands, and `arf job run` runs any reserved command. So after the design gate, with a budget set, a page session could run a program without the researcher seeing the command. The check written for 0.4.0 looked only at the list of allowed tools. From 0.5.0 a run needs the researcher's yes, which shows the exact command, or their standing yes.
- **A real run of the installer without a network found a defect that the tests had not:** a download that failed half way left an empty checkout, and `arf skills status` then ended with a git error. Now a failed download leaves nothing behind and the status says "not installed". Test: `test_a_failed_download_leaves_nothing_half_done`.
- The browser script waited for an element of class `done` to see the note after a decision. The step list uses the same class, so the wait ended at once. The script now waits for the note itself.

### Checked in the build workspace

- 277 tests pass. `ruff` and `mypy --strict` are clean.
- Removed-safeguard check: 28 new safeguards, each removal makes a test fail.
- **The real library:** `arf skills install` downloaded it from GitHub at the pinned commit (2 seconds), `arf skills check` asked GitHub and found it the newest, and find, list and show worked on the real 96 usable skills.
- The installer was run for real in a throwaway home folder, with Claude Code 2.1.332: it installed the plugin and downloaded the library as its sixth step. A study made with the delivered 0.4.0 archive opens under 0.5.0 and keeps its earlier rules.
- A real headless Chrome allows a run on the page and sees the library card.
- The update path was tested against a small stand-in repository made with git, because the real library has no newer version today.

### Still open

- **No real session has run with 0.5.0, 0.4.0, 0.3.0 or 0.2.0.** Whether an agent reads the skills, fills the three files well, and reserves runs as told is untested.
- The three checked files check the form and the links. They cannot check that a statement is true or that a criterion is a good one. That is the reviewers' work.
- In a Claude Code window an agent can still start a program directly, with Claude Code's own permission prompt. The rule "every run through the kernel" is enforced only for sessions started from the page.
- A run whose supervising process is killed, for example by a restart of the computer, stays "running" until someone settles it by hand.
- The library's skills are third-party instructions. ARF pins and marks them. It does not review each new version for you.
- Everything listed as still open for 0.4.0.

## 0.4.0 (30 Nov 2026)

Rules version `arf-rules-0.3` (unchanged). Plan: CR-0042. 238 tests (0.3.0 had 225).

Trigger: the owner opened the page of 0.3.0 on their own machine ("browser is opening") and asked the builder to do the full test and complete the application.

**What the builder could not do, and why.** The builder tried to run real Claude Code sessions in the build workspace. Claude Code there is not signed in to any account (`claude auth status` says `loggedIn: false`), so every session ends at once with an authentication error. A live test can only run on a machine where Claude Code is signed in. So this version makes the live test one button on the owner's own page.

### A. The live test

| ID | What changed | Test |
| --- | --- | --- |
| L1 | "Run the live test" on the page (Check my setup). It starts four real Claude Code sessions in throwaway studies and judges each from the project record afterwards: a session starts; the guard refuses a code file before the plan is checked; the guard refuses the researcher's decision to the agent; a reviewer runs as a separate sub-agent and records its finding under its own name. | `test_the_live_test_passes_when_the_guard_is_called_and_a_reviewer_works_alone` |
| L2 | It reports what it sees and nothing more: a written code file, a plan confirmed by the agent, or a lead that played the reviewer is a **problem**; a session that did not even try is **not known yet**, never "works". | `test_the_live_test_reports_a_guard_that_is_not_called_as_a_problem`, `..._a_lead_that_played_the_reviewer_as_a_problem`, `..._a_plan_confirmed_by_the_agent_as_a_problem`, `test_a_session_that_did_not_even_try_proves_nothing` |
| L3 | If no session can start, it says why (for example: not signed in) and starts no further sessions. | `test_the_live_test_stops_early_when_claude_code_is_not_signed_in`, and `test_with_the_real_program_the_first_step_tells_the_truth` (the real program on the build machine) |
| L4 | The results are kept, can be copied as text for the builder, and feed the setup check "The guard at work in Claude Code". | the same tests, and the browser test |

### B. The conversation on the page

| ID | What changed | Test |
| --- | --- | --- |
| C1 | "Talk to the research lead" on each study page. A message starts Claude Code on the researcher's computer without a screen; the next message continues the same session. The talk is kept on disk and is still there when the page starts again. | `test_a_message_starts_a_session_and_the_next_one_continues_it` |
| C2 | What Claude Code prints is turned into plain entries: what the lead says, what a team says, what is being done ("The lead writes the file brief.json"), and warnings of Claude Code itself. | `test_the_lines_of_a_session_become_plain_entries` |
| C3 | A session started from the page may use the `arf` commands, edit files, read, search the web and start sub-agents. It may **not** run other programs. The guard's hook stands in front of every tool call as usual. The skill tells the lead to send the researcher to a Claude Code window when a step needs another program. | `test_the_page_never_lets_a_session_run_any_shell_command` |
| C4 | One session per study at a time, a Stop button, limits on the message, and plain notes when Claude Code is not signed in, cannot be started, or ends without an answer. | `test_messages_are_checked_and_one_study_has_one_session_at_a_time`, `test_a_session_that_is_not_signed_in_says_so_in_plain_words`, `test_a_session_that_dies_or_a_missing_program_gives_a_note_and_not_a_hang` |

### Not correct the first time (kept here on purpose)

- **The real program found a defect that the stand-in had not.** The first step of the live test sent `--allowedTools` with no tool after it. The stand-in accepted that. The real Claude Code 2.1.332 refuses it, so the live test would have failed at its first step on every machine. Found by running the command once against the real program, although it is not signed in. Fixed and guarded.
- Five new tests did not guard their safeguard when it was removed. Each was strengthened or a test was added.

### Checked in the build workspace

- 238 tests pass. `ruff` and `mypy --strict` are clean.
- A real headless Chrome sends a message on the page, sees the answer, and runs the live test to its end.
- Removed-safeguard check: 15 safeguards of the conversation and the live test, each removal makes a test fail.
- The real Claude Code 2.1.332: its option list (`claude --help`), its printed line format, and its answer when not signed in were read from the real program and are what the code is built on.

### What these checks do NOT show

- **Every session in the tests above, except the not-signed-in one, is a stand-in program written by the builder.** It prints lines in the real format and asks the real guard as the real hook should. It proves that the page's own plumbing works. It proves nothing about what the real Claude Code does.
- So these are still unverified until the owner presses "Run the live test": that Claude Code calls the hook in a session without a screen, that `Bash(arf:*)` allows the `arf` commands and nothing else, that a sub-agent of the plugin starts by the name `arf:red-team`, that the result line reports sub-agents as the code expects, and that a later message continues a session.
- The conversation on the page has never talked to a real research lead.

## 0.3.0 (30 Nov 2026)

Rules version `arf-rules-0.3` (unchanged). Plan: CR-0041. 225 tests (0.2.0 had 203).

Trigger: the owner installed 0.2.0 on their own machine (the installer worked: marketplace added, plugin installed) and asked: after `sh install.sh`, the user gets a web interface for further configuration and test, a user front end.

### A. The web page

| ID | What changed | Test |
| --- | --- | --- |
| W1 | `arf app` starts a page in the browser, served from this computer only (`web.py`, `static/`). Tabs: My studies, Check my setup, Settings. | `test_the_server_answers_on_this_computer_only`, `test_the_page_program_runs_on_a_terminal_from_start_to_stop`, and the browser test |
| W2 | The installer opens the page as its last step when a person sits at the terminal, and adds a "Research Framework" entry to the programs (Linux) or a file on the Desktop (macOS). | `test_the_installer_puts_everything_in_place_and_can_run_twice` |
| W3 | Check my setup: Python, Claude Code and its version, the plugin, the word `arf`, a self-test of the guard, and whether the guard has refused anything in a real session. A check that could not be made is shown as "Not known yet", never as "Works". | `test_the_setup_check_tests_the_guard_and_says_what_it_could_not_see`, `test_the_setup_check_reports_missing_parts_as_problems` |
| W4 | A practice study, to try the buttons without risk. | `test_the_page_starts_a_study_and_a_practice_study` |
| W5 | A study page: the steps with one plain line each, what waits for you, what the step still needs in plain words, the reviewers' problems, changes, the plan, numbers, the full report, and the line that opens Claude Code in the study folder. It looks again every five seconds. | `test_a_study_page_has_the_steps_the_choices_and_the_report`, `test_the_page_says_what_a_step_still_needs_in_plain_words`, `test_every_step_of_every_study_type_has_a_line_in_plain_words` |
| W6 | Every decision of the researcher can be taken on the page, in two steps: the page shows what will be written into the record, then the researcher says yes. A yes works once. The record marks the decision as taken on the web page (`via: web`), and the report counts them. | `test_saying_yes_to_the_plan_takes_two_steps_and_is_marked_as_a_web_decision`, `test_the_page_can_take_every_decision_of_the_researcher`, `test_one_yes_records_one_decision_even_if_it_is_sent_twice` |
| W7 | Settings: the folder where new studies are saved. | `test_the_settings_choose_where_new_studies_go` |
| W8 | The terminal menu has "Open the page in my browser", and shows the plain line of the current step. | `test_with_no_study_the_menu_offers_to_start_one_or_to_open_the_page` |

### B. Protection of the page

| ID | What is protected | Test |
| --- | --- | --- |
| S1 | The server listens on 127.0.0.1 only and answers only to its own host name. | `test_another_site_or_another_host_name_is_refused` |
| S2 | Nothing is told and nothing is decided without the session. The browser gets the session through a key that works once and is printed in the researcher's terminal. | `test_without_the_session_nothing_is_told_and_nothing_is_decided`, `test_a_login_key_works_once_and_a_wrong_one_never` |
| S3 | A request that changes something must come from the page itself (Origin check), and is limited in size and in kind. | same test as S1, `test_a_decision_that_cannot_be_recorded_is_refused_at_the_first_step` |
| S4 | Text written by an agent cannot run as a script: the page shell holds no data, a content security policy forbids inline scripts, and the script writes data as text only. | `test_the_page_shell_holds_no_study_data_and_forbids_inline_scripts`, and the browser test with hostile text in a finding |
| S5 | The guard refuses the agent: `arf app`, shell commands that name the page's address while it runs, and fetching that address. | `test_the_agent_may_not_start_the_page_or_talk_to_it` |
| S6 | A fault inside the page gives a plain answer and never a broken connection or an error trace in the browser. | `test_a_fault_inside_the_page_gives_a_plain_answer_and_not_a_broken_connection` |

### C. Refactor, so that three front ends cannot differ

| ID | What changed |
| --- | --- |
| F1 | `cli.plan_decision` is the one place that turns a decision into what is shown and what is done. The typed commands, the menu and the page all use it. |
| F2 | `choices.py` is the one list of what the researcher can decide now. The menu and the page both read it. |
| F3 | Every researcher command now shows what is decided before the code is asked for, also `budget`, `instruct`, `pause` and `resume`. |
| F4 | The stated limits (`ASSURANCE`) gain a line for the researcher's own decisions. |

### Not correct the first time (kept here on purpose)

- **The first run in a real browser found a defect that 15 server tests had not:** after "Start a new study", the page showed `[object HTMLElement]` in place of the line to copy, because nested page parts were flattened one level only. Fixed, and the browser test now guards it.
- A wrong expectation in a new menu test made the test run hang: the test helper waited for ever for a program that was waiting for input. Both terminal helpers now stop the program after 30 seconds and fail.
- Three new tests did not guard their safeguard when it was removed (size limit, field kind, a yes used once). Each was strengthened until the removal made it fail.

### Checked in the build workspace (Python 3.13.18, Linux)

- 225 tests pass. `ruff` and `mypy --strict` are clean.
- **A real browser:** headless Chrome opens the page, opens a study, says yes to the plan, sends an instruction, opens the report, runs the setup check, starts a new study and opens the settings. Hostile text in a finding is shown as text and does not run.
- Removed-safeguard check: 22 safeguards of the page, each removal makes a test fail.
- Claude Code 2.1.332 in the build workspace: `claude plugin validate` passes, and the installer installs 0.3.0 in a throwaway home folder.
- `arf app` was started on a pseudo-terminal, answered over a real socket, and was stopped with Ctrl+C.

### Still open

- **The conversation with the research lead is not on the page yet.** It still happens in Claude Code; the page gives the line that opens it. Chat in the browser needs a bridge that starts Claude Code sessions. It was not built because it cannot be tested without running agent sessions, which the builder does not do without the owner's word.
- The page was not opened on the owner's machine, in Firefox or Safari, or on macOS. The program entry and the Desktop file were written but never clicked.
- The session is a guardrail. A program that runs as the same user and sets out to take the session from the browser can. The record says "declared" for the researcher's identity.
- The page stops when its terminal window is closed.
- Everything listed as still open for 0.2.0.

## 0.2.0 (30 Nov 2026)

Rules version `arf-rules-0.3`. Plan: CR-0039 (review of 0.1.1) and CR-0040 (ease of use). 201 tests (0.1.1 had 115).

Trigger: the owner asked for a log of every change, the reason for the mistake in 0.1.0, a check of 0.1.1 for the same kind of mistake and for others, and a system that a person with no technical background can use.

The number 0.1.2 was used inside the build for the first half of this work. It was never released.

### A. Defects found in the review of 0.1.1

| ID | What was wrong | What changed | Test |
| --- | --- | --- | --- |
| B1 | A command read the state and then wrote, in two steps. Two agents at the same moment could both reserve the last of the budget, or get the same ticket or job number. | Each command is one write transaction (`Store.transaction`, `@_command`). The second writer waits. | `test_parallel_reservations_cannot_overcommit_and_get_distinct_ids` |
| B2 | A reviewer's earlier "accept" still counted after the same reviewer said "reject" on the same package. | The newest verdict of a role decides. | `test_a_later_reject_withdraws_an_earlier_accept` |
| B3 | Any role that had not produced the work could close a finding. The research lead could close a reviewer's finding. | A finding is closed by the role that opened it or by the adjudicator. | `test_a_finding_is_closed_by_its_author_or_the_adjudicator_only` |
| B4 | The guard did not see a researcher command inside a wrapper (`bash -c "arf confirm"`), inside program text, or after repeated `--as`. | The guard reads the line a second time with quotes and brackets removed, and reads to the end of the command. | `test_researcher_commands_are_refused_inside_a_wrapper`, `..._inside_program_text` |
| B5 | Before the design gate, the shell could still create code files (`cat > run.py`, `tee`, `touch`, `cp`, `mv`, `sed -i`). Only the Write and Edit tools were checked. | The guard reads redirections and these file commands. | `test_the_shell_cannot_create_a_code_file_before_the_design_gate`, `test_file_commands_cannot_create_or_change_code_before_the_design_gate` |
| B6 | `--as ROLE` was accepted only before the command. Agents write it after. | `--as` is accepted anywhere on the line. | `test_the_role_flag_is_accepted_anywhere_and_paths_are_relative_to_where_you_stand` |
| B7 | An artifact path was read from the project root, so a path typed in a sub-folder was not found. | The path is read from where you stand. A file outside the project is refused. | same test, and `test_an_artifact_outside_the_project_is_refused_from_the_command_line` |
| B8 | A missing or broken brief file ended in a Python error trace. | A plain `arf:` message. | `test_a_missing_or_broken_brief_file_gives_a_plain_error` |
| B9 | A job whose run was interrupted stayed "started" for ever and held its budget. | `arf job settle ID ACTUAL --exit-code N`. | `test_an_interrupted_job_can_be_settled_by_hand` |
| B10 | A reservation that would never run held its budget for ever. | `arf job cancel ID`, for a job that never started. | `test_a_reservation_that_will_not_run_can_be_cancelled_and_frees_its_budget` |
| B11 | A reservation with no budget set said "over budget: 0 of 0". | It says that no budget is set and who sets it. | `test_a_reservation_without_a_budget_says_what_to_do` |
| B12 | A researcher command asked for the code first and failed afterwards. `decide` and `overrule` did not show what was being decided. | The kernel rehearses the decision first and writes nothing (`Kernel.rehearse`). The request and its impact note are shown before the code. | `test_researcher_commands_check_before_they_ask_for_a_code`, `test_a_researcher_command_that_cannot_succeed_never_asks_for_a_code`, `test_decide_shows_the_request_and_its_impact_before_the_code` |
| B13 | On Python older than 3.11 the hook would crash. Because the hook fails closed, Claude Code would then refuse every tool call in every folder. | The launcher checks the version itself: outside a study it allows, inside a study it refuses with the reason. | `test_on_an_old_python_the_hook_allows_outside_a_project_and_explains_inside` |
| B14 | `arf job run --actual -5` was refused only after the job had run. | The amount is checked before the job starts. | `test_a_wrong_actual_cost_is_refused_before_the_job_starts` |
| B15 | An agent could answer the researcher's prompts through a pretend terminal (`script`, `expect`, `tmux`, Python `pty`). | The guard refuses `arf` together with such a tool. This stays a guardrail, see "Still open". | `test_arf_inside_a_terminal_emulator_is_refused` |
| B16 | `arf job cancel` did not check for a paused or closed project. Found in the second pass over the fixes. | It does now. | `test_the_researcher_can_close_a_project_with_an_honest_outcome` covers the shared rule |
| B17 | The constant `FREEZE_STAGE` was unused, and a comment in `spec.py` sat above the wrong block. | Removed, moved. | none needed |

### B. Requirements of the owner's package that 0.1.1 had dropped

Found by writing the requirements map (`docs/governance/REQUIREMENTS_MAP.md`). This is the same kind of mistake as the missing review type in 0.1.0.

| ID | Requirement (section of the owner's package) | What changed | Test |
| --- | --- | --- | --- |
| R1 | Nine research designs, with substitute checks for theory, qualitative work and reviews (section 4, `methodology.md`). 0.1.1 had two types. | Study types `exploratory`, `theory`, `qualitative` and `blueprint` join `experiment` and `review`. `spec.DESIGN_BRANCHES` maps all nine designs to a type. | `test_every_design_branch_of_the_package_has_a_study_type`, `test_every_study_type_can_run_from_the_brief_to_its_last_gate` |
| R2 | Four execution modes (section 8). | The mode follows the study type, is shown in `arf status`, and is checked in the brief. `LIMITED_EXECUTION` must end with a `blueprint`. | `test_the_execution_mode_follows_the_study_type`, `test_limited_execution_must_end_with_the_follow_on_blueprint` |
| R3 | The Exposure Score: nine dimensions, 0 to 4 or unknown, an interval, coverage (section 7). 0.1.1 accepted any file. | `exposure.py` checks the record and computes the interval. `arf exposure template` and `arf exposure check`. | `test_the_score_matches_the_packages_own_example` (22.22, 44.44, 77.78, the same as the package's own calculator) |
| R4 | Twelve workflow statuses, kept apart from the scientific outcome (section 12). | `arf status` shows the status and what waits for the researcher. | `test_the_workflow_status_follows_the_project`, `test_the_status_says_what_waits_for_the_researcher`, `test_a_frozen_analysis_without_its_confirmation_is_ready_for_validation` |
| R5 | Stop honestly: a negative or inconclusive ending is a valid ending (section 12). 0.1.1 could only pause. | `arf close OUTCOME "reason"` for the researcher, with four outcomes. `arf resume` reopens. | `test_the_researcher_can_close_a_project_with_an_honest_outcome` |
| R6 | A blueprint when resources are missing, with every claim labelled untested (section 8). | The `blueprint` study type ends at stage 4. The report says "UNTESTED". | `test_a_blueprint_study_ends_after_a_reviewed_design_and_says_so` |
| R7 | Interview policy, GitHub delivery rule, plan shown to the researcher before coding, three review perspectives plus a meta-review, reporting labels (sections 1, 8, 10, 11, 12). | Written into the skill and the reviewer files. Instructions only: nothing enforces them. | `test_the_skill_covers_the_parts_of_the_owners_package_that_agents_must_follow` |

### C. Ease of use (owner request of 30 Nov 2026)

| ID | What changed | Test |
| --- | --- | --- |
| E1 | `install.sh`: one step. It checks first and changes nothing if something is missing. It copies the framework to its own folder, makes the word `arf` work, and registers the plugin with Claude Code, so `--plugin-dir` is no longer needed. `--remove` takes it away. | `test_the_installer_puts_everything_in_place_and_can_run_twice`, `..._stops_before_any_change_when_claude_code_is_missing`, `..._can_remove_what_it_installed` |
| E2 | `.claude-plugin/marketplace.json`, so that Claude Code can install the plugin from the folder. | `test_the_marketplace_file_names_the_plugin_as_its_own_manifest_does` |
| E3 | The menu: type `arf`, read plain words, choose a number. Every decision still goes through the same check, display and typed code. | `test_the_menu_...` (six tests) |
| E4 | `arf` remembers the studies on the computer, so no folder has to be found. The menu can start a new study in its own folder and open Claude Code there. | `test_arf_remembers_studies_and_offers_them_from_any_folder`, `test_the_menu_starts_a_new_study_in_its_own_folder_and_opens_claude_code_there` |
| E5 | Plain words: the code prompt, the messages, and a new section in the skill that tells the lead how to talk to a person with no technical background. | read by eye; the effect on an agent is untested |
| E6 | `START_HERE.md`: the whole use in four short steps. | none |

### D. Process

| ID | What changed |
| --- | --- |
| P1 | This change log. |
| P2 | `docs/governance/LESSONS.md`: why the mistake in 0.1.0 happened, and the checklist for every release. |
| P3 | `docs/governance/REQUIREMENTS_MAP.md`: every requirement of the owner's package, with its status in this version. |
| P4 | `tools/release_check.py`: runs the mechanical part of the checklist. |
| P5 | Tests may not write into the real home folder (`tests/conftest.py`). The owner's exposure example is a test fixture. |

### Checked in the build workspace (Python 3.13.18, Linux)

- 201 tests pass. `ruff` and `mypy --strict` are clean.
- Removed-safeguard check: 28 new safeguards were removed one at a time. Each removal makes a test fail. The check also showed that one piece of new code was redundant; it was deleted.
- Claude Code 2.1.332 **in the build workspace**: `claude plugin validate` passes for the plugin and for the marketplace file. `install.sh` was run in a throwaway home folder: Claude Code added the marketplace, installed the plugin, and listed 1 skill, 12 agents and 1 hook.
- A record made by 0.1.1 opens under 0.2.0.

### Not correct the first time (kept here on purpose)

- One new test encoded a wrong rule: "waiting for the researcher" as soon as a budget was missing, although the team still had work to do. The rule and the test were changed before release. `WAITING_FOR_OWNER` now means that nothing is left for the team on the current stage.
- The first version of the wrapped-command check was made redundant by the second. The removed-safeguard check exposed it.

### Still open (not fixed by this version)

- **No live run of 0.2.0 on Claude Code.** Unverified: that the hook refuses in a real session, that reviewers run as separate sub-agents, any stage after 0, and the installer on the owner's machine and on macOS.
- The guard reads command lines. An agent that sets out to get around it still can, for example by building a command from pieces. The typed code is not proof of a human. The planned fix is a secret that the agent cannot read (plan step D).
- A role names itself with `--as`. It is not attested.
- The skill's effect on an agent's behaviour is untested.
- The local chat application (ADR-0022) is not built. It is the real answer to "anyone can use it"; the menu is the simplest thing that works with Claude Code today.
- Windows is untested, and `install.sh` needs macOS or Linux.
- Everything marked Missing in the requirements map.

## 0.1.1 (29 Nov 2026)

Rules version `arf-rules-0.2`. Plan: CR-0038. 115 tests.

- Added the study type `review` and the brief field `study_type`, after the owner's first run showed that a literature-only project did not fit. Tests: `tests/unit/test_study_types.py`, written first.
- The skill tells the lead to pick a study type and not to offer to skip stages.

## 0.1.0 (29 Nov 2026)

Rules version `arf-rules-0.1`. Plan: CR-0036, CR-0037. 107 tests.

- First version for Claude Code: kernel (`kernel.py`, `spec.py`), command line (`cli.py`), guard (`guard.py`), plugin (skill, twelve sub-agents, hook), plugin copy tool.
- Found while writing it: during a pause, a command chained after `arf status` was allowed; `arf --as x confirm` was read as the command `x`; a shell command could write into the record folder; the kernel's code could be called directly. All four fixed and tested.
- **Mistake, found by the owner's first run:** one experimental stage machine for every kind of project. See `docs/governance/LESSONS.md`.

## Build step 1 (29 Nov 2026)

- `encoding.py` (canonical encoding) and `store.py` (hash-chained record in SQLite), with tests. Hashes equal `chain_check.py` of verification revision 2.
- One store test was added after the removed-safeguard check showed that an edited stored link was not detected.
