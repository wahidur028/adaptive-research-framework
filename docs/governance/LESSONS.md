# Lessons: why version 0.1.0 was wrong, and what is checked from now on

Written on 30 Nov 2026 at the owner's request: "think why you made this mistake at the first steps, why you did not check at the beginning."

## What happened

Version 0.1.0 had one stage machine, built for experiments. It asked every project for code, a baseline and a confirmation run. The owner's first project was a practitioner article from published work. It did not fit. The research lead offered to stop at stage 2 or to leave the framework.

The owner's own package already said what to do. Section 4: for theory, qualitative work and reviews, use proof, credibility, appraisal or synthesis checks, and do not force an experimental split on every field. Section 8 defines a mode for non-empirical work. The requirement was written down. The build dropped it.

## Why it happened

1. **The build started from a summary, not from the source.** The stage table was copied into the rules. The sentences under the table, which say how the table changes for other kinds of research, were not. The summary was the builder's own, so it had the builder's blind spot.

2. **The step that would have caught it was in the plan, and it was moved.** The plan has a deliverable for exactly this: a requirements map, "so that nothing is dropped". It was scheduled with the legacy freeze. When the build order changed to deliver a usable version sooner, the legacy freeze was put back, and the requirements map went with it. Nobody decided to skip the map. It was lost as a side effect of a reorder.

3. **The record of that reorder was incomplete.** CR-0037 listed six places where 0.1.0 was simpler than the plan. Each was a simplification the builder knew about. A requirement dropped without noticing cannot appear on such a list. The list looked complete, and that was misleading.

4. **The tests came from the design, not from the users.** Every test walked the one experimental path. No test asked whether a different kind of project could finish. A full pass showed that the code matched the design. It could not show that the design matched the requirement.

5. **The strongest check had the same blind spot.** The removed-safeguard check proves that each written rule is guarded by a test. It cannot find a rule that was never written.

6. **The wording ran ahead of the evidence.** The request said "final" and "ready to use". The reply listed limits, but it did not say "only experiments fit", because that limit was not known.

The second review found the same pattern in the defects of 0.1.1. The budget race existed because the tests used one process, although sub-agents run in parallel. The guard gaps existed because the guard was tested against the commands the builder thought of. In each case the test asked "does it do what was built?" and not "what else can happen?".

## What is checked at every release from now on

Each line names where the check lives. `python3 tools/release_check.py` runs the mechanical ones.

| # | Check | Where |
| --- | --- | --- |
| 1 | **Requirements map first, from the source text.** Every requirement of the owner's package has a row and a status. A dropped requirement is listed in the README and logged as a change request. Dropping is the owner's decision. | `docs/governance/REQUIREMENTS_MAP.md`; the release tool fails on a row without a valid status |
| 2 | **Every kind of project can finish.** Each study type is run from the brief to its last gate. Each research design of the package maps to a study type. | `test_every_study_type_can_run_from_the_brief_to_its_last_gate`, `test_every_design_branch_of_the_package_has_a_study_type` |
| 3 | **Abuse cases before code.** For each guard rule, the tests include the wrapped, padded and indirect forms, not only the plain one. | `tests/unit/test_review_of_0_1_1.py`, `test_guard.py`, `test_easy.py` |
| 4 | **More than one writer.** Each command that checks and then writes is tested with several processes at once. | `test_parallel_reservations_cannot_overcommit_and_get_distinct_ids` |
| 5 | **Wrong input.** Each command gets a missing file, a broken file and a wrong argument. The answer is one plain line, never an error trace. | `test_a_missing_or_broken_brief_file_gives_a_plain_error` and the tests beside it |
| 6 | **Tests first.** If a test is changed after its code, the change log says so. | `CHANGELOG.md`, section "Not correct the first time" |
| 7 | **Removed-safeguard check** for every new safeguard. | run by hand before release; the count is in the change log |
| 8 | **Old records open.** A record from the release before must open and continue. | `test_a_record_made_under_earlier_rules_still_opens`, and the real archive before packaging |
| 9 | **Clean copy.** All checks are run again from the unzipped delivery. Versions agree. The plugin copy equals the source. `claude plugin validate` passes where Claude Code is present. | `tools/release_check.py` |
| 10 | **Words match evidence.** Nothing is called final, ready or verified unless a run on that host showed it. The README lists what is unverified. | `README.md`, "Read this before you rely on it" |
| 11 | **Every change has a line** in the change log, with its reason and its test. | `CHANGELOG.md`; the release tool fails if the version has no entry |
| 12 | **A reorder moves its checks with it.** When the build order changes, every check that belonged to a moved step is either done now or named as skipped, with the owner's agreement. | the change request for the reorder |
| 13 | **A page is tested in a real browser.** Tests of the server show what the server sends. Only a browser shows what a person sees. | `tests/unit/test_browser.py`; a skip is reported as a skip |
| 14 | **A test helper never waits for ever.** Each helper that drives a program has a time limit and stops the program. | `_dialogue`, `_on_terminal` |
| 15 | **A command for a real program is run once against that program.** A stand-in accepts what its author believes. Even a program that cannot do the whole job (not signed in, no network) checks the command line and the format of the answer. | `test_with_the_real_program_the_first_step_tells_the_truth`; the change log says which results come from a stand-in |
| 16 | **A third-party library is pinned, and its changes are seen.** The lock holds the commit and the hash of each file. A skill that changed or is new is marked for the agent and the researcher. The parts of ARF that were built from library files are listed, so that a change in their source is reported. Before a new lock is written, the builder reads what changed. | `src/arf_kernel/pack.json`, `packs.adapted_drift`, `tools/pack_lock.py` |
| 17 | **A sentence about what a part "cannot do" is checked against every path, not one.** 0.4.0 said a page session could not run programs, because its tool list had no shell. The `arf job` command was a second path. | `CHANGELOG.md`, 0.5.0, "Not correct before" |
| 18 | **After a feature is added, the whole first-use path is walked again, word by word.** 0.4.0 put the conversation on the page. The installer's last words, the "Start" button, the status line, the skill and the kernel's hints still sent the person to a terminal or to Claude Code. The owner found it on the first real use: "why from the frontend it ask me to go to the command prompt again". The browser test had pinned the old path, because it was written from the code. Now the browser test follows the path of `START_HERE.md`, and a test lists the sentences that must not come back. | `test_no_text_sends_the_researcher_away_from_the_page`, `tests/browser/drive.mjs` |
| 19 | **Everything a person can make, they can tell apart and remove. Every button is pressed twice.** "Start" made a new study at each press, three studies had one name and looked the same, and no study could be removed. No test had pressed a button twice or asked how a thing goes away. | `test_the_same_name_twice_is_refused_and_no_second_folder_is_made`, `test_many_presses_of_start_at_once_make_one_study`, the removal tests |
| 20 | **A corrected statement is searched for in every file, and the search is kept as a test.** 0.5.0 corrected "a page session may not run other programs" in the readme, the skill and the change log. The page and the guide kept the old sentence for two versions. | `test_no_text_sends_the_researcher_away_from_the_page` (the list `RETIRED`) |
| 21 | **A status word is checked against what a person will do with it.** "The team is working" stood on the page while no session ran, so a person would wait for nothing. A decision on the page reached nobody. Each status line is now read as an instruction: what will the person do next, and is that right? | `test_the_page_says_whether_the_team_works_right_now`, `test_a_decision_on_the_page_tells_the_lead_to_go_on` |
| 22 | **A fake in a test must not hold a value that the code would have to refuse.** The setup-check test fed "Version: 0.3.0" for the plugin and expected "Works", for five versions. Nobody had asked what the check should say about an old plugin. | `test_the_setup_check_names_the_plugin_version_and_reports_an_old_one` |
| 23 | **What the owner requires of an agent is built into the kernel where that is possible. A sentence in the skill is not a rule.** The skill said "ask one question if one point is missing, otherwise two to four connected questions". The real lead sent three questions in one message, and one of them asked for the hardware. Now the kernel takes one open question at a time, only the researcher can answer it, and `arf machine` gives the lead the hardware. | `test_a_second_question_waits_until_the_first_is_answered`, `test_the_agent_cannot_answer_its_own_question`, `test_the_machine_report_names_the_gpu_and_its_memory` |
| 24 | **The words of a person never stand where a program reads its options.** The page gave each message to Claude Code as an argument. The real program reads an argument that starts with a dash as an option and stops with "unknown option". A list answer such as "- a" is ordinary. Text goes in through the program's input. | `test_a_message_that_starts_with_a_dash_is_answered`, `test_the_message_is_not_a_command_line_argument`; measured on the real program |
| 25 | **When a program that we start stops, its last words and its exit code are kept and shown.** The page sent the error output of Claude Code to nowhere. The first real failure, "The session ended without an answer", could not be explained by anyone. | `test_when_a_session_stops_the_page_says_what_claude_code_said`, `test_a_stop_reported_by_claude_code_is_shown_with_its_reason` |
| 26 | **A stand-in copies the measured failures of the real program, not only its good day.** The stand-in took any message in any form. It now stops on a dash as the real one does, reads its input as the real one does, and reports a lost conversation in the field where the real one reports it. Each was measured first on Claude Code 2.1.333. | header of `tests/fakes/claude`; `test_a_conversation_that_claude_code_lost_starts_again_from_the_record` |
| 27 | **A button stands where the eye is when it is needed.** The lead ended its plan with "press Say yes to the plan". The button was there, at the top of the page, above a long conversation. The owner at the end of the conversation saw no button: "the next button to go for the next task is not there". Each thing that the person must do next is shown in one fixed place, right under the last message. | browser test: `nextIsUnderTalk`, `goOn` |
| 28 | **A page is judged as a whole by a person who did not build it, before the owner has to.** The page grew card by card over five versions. Each card passed its test, and the whole was a long column of everything at once. The browser test now also looks at where things stand, and the builder reads a screenshot of each main state before a release. | screenshots `ARF_SHOTS`, browser test: `width` |
| 29 | **What the person can set in the host, they can set and see here.** The page started Claude Code and never said which model worked or let the person choose one. | `test_the_settings_keep_the_model_and_refuse_what_is_not_a_model_name`, `test_a_session_uses_the_chosen_model_and_the_page_shows_the_model_that_worked` |
| 30 | **Before a thing of a known kind is built, the maker's own guide for that kind is read, and the thing is tested against it.** Our skill was one file for ten versions. Anthropic's guide to writing skills is public, and the library adopted on 1 Dec already had the better form. The builder took content and never looked at form. | `tests/unit/test_skill_folder.py`: the main file under 500 lines, references one level deep with contents and a checklist, templates, examples, at least three scenarios |
| 31 | **Every file that the team must write has a form to start from and a guide to write it by.** The real lead of 1 Dec searched for the form of the plan. A new kind of file without a template and a guide fails a test. | `test_every_artifact_kind_of_every_study_type_has_a_template_and_so_has_the_plan`, `test_the_protocol_guide_follows_the_study_type` |
| 32 | **No test reaches the network.** The first run of the new tests downloaded two real libraries. The shared test setup now points every outside source at an empty list; a test that needs a library builds its own with git. | `tests/conftest.py`, `_no_real_libraries` |
| 33 | **A text names only what exists, in the kernel's words.** A guide said "fatal" where the kernel says "critical". Every command, guide, template, example and library skill that a text names is looked up by a test. | `test_a_guide_names_only_commands_guides_templates_and_examples_that_exist`, `test_the_skill_names_in_the_library_guide_are_skills_that_arf_lists`, `test_the_reviewing_guide_uses_the_kernels_words_for_the_weight_of_a_finding` |
| 34 | **A third-party text is called "reviewed" only if it was read.** 47 skills were chosen from four libraries. The builder read the descriptions and headings of all, searched all by program, and read one in full. The product says "listed". A licence that limits the use keeps its library off until the owner of the computer decides. | `THIRD_PARTY_NOTICES.md`, point 4; `test_the_shipped_list_is_complete_and_keeps_limited_licences_off` |
| 35 | **A test of a calculation shows the hand calculation, and data that should vary is checked to vary.** One expected value was wrong in the test while the code was right; one "same output" test used twenty equal numbers. | `tests/unit/test_stats.py` |
| 36 | **Every state that takes time is walked on the page: a session at work, a run in progress, a decision that waits, nothing.** "The team works" meant "a session runs". A run that the team had started was not counted, so the page asked the person to go on while the team waited for a machine. No test had a run in progress on the page. | `test_while_a_run_is_in_progress_the_page_says_that_the_team_works`, the browser test (a study with a live run) |
| 37 | **When the team waits for a machine, the system wakes the team, not the person.** A lead said "I will report when J24 finishes", and nothing lives between two messages, so it could not. | `test_when_a_run_ends_the_page_tells_the_lead_by_itself` |
| 38 | **A text that asks a person to decide is written from their side, to a named standard, and a program checks what a program can check.** "This is what will be written into the record of your study" is the system speaking about itself. Each text had passed a test that held its wording. | `tests/unit/test_plain_words.py`; the rules are in `choices.py` |
| 39 | **What the person must give to the team, they can give on the page.** "Put long material into a file in the study folder" sent them to their file manager, against the rule of 1 Dec. The list of retired sentences only looked for the word "terminal". | the upload tests; `RETIRED` in `test_everything_on_the_page.py` |
| 40 | **What the computer can tell is not asked, and not fetched again.** In 0.5.3 this rule was applied to questions about hardware. It was not applied to installs and downloads. | `tests/unit/test_have.py` |
| 41 | **A file format is checked with a reader that is stricter than the host's.** Three front matters were invalid for a strict reader since the first version; the one host we had read them anyway. | `tools/check_local_skills.py`, `front()`; the release check runs it |
| 42 | **When a new kind is added, every text that speaks of the old kind is read again.** The study types came in 0.1.1. Four texts still spoke as if every study ran experiments. A second reviewer found the kinds of conflict; when a reviewer's patch is absent, their findings are searched for in our own files. | `test_the_four_instruction_conflicts_stay_corrected` |
| 43 | **The expected answer of a test never ships where the tested agent can read it.** The scenarios of 0.6.0 were inside the plugin. | `test_the_expected_answers_of_the_scenarios_do_not_ship_with_the_skill` |
| 44 | **A rule is tried on what is known to be coming, not only on what is here.** Version 0.7.0 named the owner's two packages as expected. Its checker would have refused the first one on three counts (the house parts, the house description, an `agents` folder), although the contract said that these packages stay byte for byte. | `test_the_checker_passes_it_without_the_house_parts`, `test_the_file_of_the_other_host_is_let_in_and_nothing_else_is` |
| 45 | **What the owner sends is kept byte for byte, and a test holds its hashes from the archive.** The builder does not tidy the owner's material or bring it into the house form. Where ARF's rules and the material differ, the agent's file says which one wins. | `test_the_plugin_holds_the_package_byte_for_byte`, `test_a_changed_byte_is_named_even_after_the_catalog_was_written_again` |
| 46 | **Every form of a link is checked, not only the form that our own files use.** The link check of 0.7.0 read paths in back-ticks. Markdown links and links to a heading were never checked. | `test_every_link_and_every_heading_link_in_a_bundled_skill_resolves`, `test_a_link_out_of_the_skill_folder_is_refused` |
| 47 | **When the builder asks the owner for a file, it gives the exact file name and says what the file is not.** "The patch" was answered with the record about the patch, and the owner had to ask which files were meant. | Read by the builder in its closing message; `docs/skills/received-2026-12-02/README.md` names each file that came and each that did not |
| 48 | **A safeguard is taken out one condition at a time, and a test that fails must fail for the stated reason.** `except (A, B)` taken out as a whole hid that one of the two had no test since 0.7.0. A new test passed because its target file was missing from the test's copy, not because the rule worked. | The removed-safeguard check of each version; `test_a_record_that_fails_its_check_still_lets_a_file_and_a_guide_be_read` |
| 49 | **A test of a page waits for the thing it checks, not for a neighbour that usually changes with it, and a failing page test says what the page showed.** The browser test took "the working line left the conversation" for "the page shows the next step". It failed about one run in four, and the release checks of three versions happened to pass. A test that fails once is run again many times and explained before it is called a pass. | `tests/browser/drive.mjs` waits for the button and for the redrawn page; the assertion prints the box that the page showed; 18 of 18 runs on 2 Dec 2026 |

## What the first real use of the page found (1 Dec 2026)

The live test passed, and ten minutes later the owner was stuck on the first screen: "Start" showed a terminal line, three presses made three studies of one name, and nothing could be removed. Then: "everything i want to control from this browser".

Why the checks of 0.3.0 to 0.5.1 did not find it:

1. **The path was built in layers and never read as one.** 0.3.0 made the page for setup and decisions and sent the conversation to Claude Code. 0.4.0 added the conversation to the page and left the old words in the installer, the "Start" answer, the status line, the skill and the kernel. Each layer passed its own tests.
2. **The browser test was written from the code.** It asserted that the terminal line appears after "Start". A test that pins a defect protects it.
3. **No test used the page as a person does:** press twice, make two things, want one gone, wait and see whether anything happens.
4. **The requirement existed and was read too narrowly.** "As easy as possible, like an elementary school student can use it" (30 Nov) was taken as plain words and big buttons. It also means: one place, one path, nothing to type.

Checks 18 to 22 above come from this.

## What the first real conversation found (1 Dec 2026, version 0.5.2)

The first message worked. The lead then asked three questions at once, one of them about the hardware, and the next step ended with "The session ended without an answer". The owner: "questions should be come one after another from surface level to detail ... how a senior scientist drive a junior to find best problem. You have hardware access then why you asking that."

Why the checks did not find it:

1. **The behaviour of the lead was left to a sentence.** No test can show what a real model does with a skill. What can be shown is what the kernel refuses. One question at a time is now a refusal, not a request.
2. **The stand-in was kinder than the real program.** It never failed on input, so the tests never saw a session that stops at once.
3. **A failure had no voice.** Error output was thrown away at the one place where a person would need it.
4. **"It cannot run other programs" was claimed a third time** (0.4.0, 0.5.0, 0.5.2), each time from the tool list. The real lead ran `ls`: Claude Code allows its own read-only commands. The sentence now says what was seen.

Checks 23 to 26 above come from this.

## What the owner's pointer to structured skills found (2 Dec 2026)

The owner looked at another library and said: one main file and beside it folders for scripts, references, expected output and assets, "that is the write form to build the skill files. not just a simple .md file now we have".

Why the builder had not done this:

1. **Content was taken, form was not.** On 1 Dec the builder read a library of 98 skills to decide which to hand out. Most of them had a references folder. The question "what does a well-built skill look like, and is ours one?" was never asked.
2. **The maker's guide was not read.** Anthropic publishes how to write a skill. It was fetched for the first time on 2 Dec, after the owner's message.
3. **A signal from real use was seen and not acted on.** In the first full interview the lead ran `arf brief --help; arf template brief` to find the form of the plan. There was none. The builder noted it and moved on to the page.
4. **The skill said what to produce and never how to do it well.** "Write the protocol" is a step. How many seeds, what to pair, what a fair baseline is: that was left to the model's memory.

Checks 30 to 35 above come from this.

## What a real study with runs found, and what a second reviewer found (2 Dec 2026, version 0.7.0)

The owner ran a real study past the plan, set a budget on the page and had the team start runs. Six points came back in one message. A second reviewer (GPT) sent a contract for building skills and a report.

Why the builder had not seen these:

1. **The page was tested up to the first decision, never through a run.** The browser test had a run that waited for a yes. It never had a run in progress. The builder's own list of open points said "the yes to the plan and everything after it has not run for real" for three versions, and the page code for those later states was written without ever being walked.
2. **The words were tested for being there, not for being understood.** A test that holds a sentence makes the sentence permanent. Nobody had read the confirm step as a person who does not know what "the record" is.
3. **A rule was applied to the case that prompted it and not to its neighbours.** "Do not ask what the computer can tell" was written for hardware questions. "Everything on the page" was written for decisions. Downloads and files are the same rules.
4. **One reader, one host.** The front matter was only ever read by Claude Code, which is lenient.
5. **The builder reviewed its own skill text.** The four conflicts between study types and instructions were there for the reading. A second reviewer, who did not write them, found the kinds at once.

Checks 36 to 43 above come from this.

## What the owner's writing package found (2 Dec 2026, version 0.7.1)

The owner sent two files after 0.7.0 and asked whether these were the ones that the builder had meant. One was the writing package. The other was the second reviewer's record about its patch, not the patch.

Why the builder had not seen these:

1. **The rules for bundled skills were written for the six skills that were there.** The seventh was named in the same file as "expected". Nobody tried the rules on a stand-in for it, so three of them would have refused the owner's own package.
2. **The builder checked the link form that it writes itself.** Its own skills name files in back-ticks. A package from someone else uses Markdown links, as most do.
3. **The closing message named the files in the body and not in the request.** "Attach the patch and the two writing packages" leaves the reader to find the names.
4. **The removed-safeguard check took whole lines out.** A line with two conditions needs two removals.
5. **A test that passes most of the time was counted as a test that passes.** The browser test had a race since 0.5.4. Each release check ran it once. The second release check of this version was the first to hit it.

Checks 44 to 49 above come from this.

## What this checklist cannot do

- It cannot find a requirement that nobody wrote down. Only use by real people does that. The owner's first run found in ten minutes what 107 tests had not.
- It does not test what the skill makes an agent do. Twelve scenarios are written (`evals/skills/research/`); running them needs a signed-in host (plan step F).
- It does not replace an independent review. The builder wrote the code, the tests and this checklist.
