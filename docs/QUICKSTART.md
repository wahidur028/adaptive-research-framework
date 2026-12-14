# Quick start on Claude Code (the longer version)

`START_HERE.md` has the four steps for everyone, with the web page. This page adds the details for people who want them.

## What you need

- Claude Code 2.1.295 or later. The hook uses a setting from that version to fail closed.
- Python 3.11 or later, available as `python3`.
- Linux or macOS for the commands below. Windows users should follow [Desktop setup](DESKTOP.md) for Git Bash and native Claude Code registration.
- Internet access for literature discovery and optional skill text. Git is used by the older library controls.

## Install

```text
sh install.sh
```

The installer checks first and changes nothing if something is missing. Then it:

1. copies the framework to `~/.adaptive-research-framework/app`, so you can delete the download;
2. writes a small file `~/.local/bin/arf`, so the word `arf` works in every terminal. If `~/.local/bin` is not on your path, it adds one marked line to your shell profile;
3. adds a "Research Framework" entry to your programs (Linux) or a launcher in your user Applications folder (macOS);
4. runs `claude plugin marketplace add` and `claude plugin install arf@arf-tools`, so Claude Code loads the plugin in every session;
5. opens the page in your browser, when you run it yourself in a terminal. `sh install.sh --no-page` leaves that out.

## The page

`arf app` starts it. It runs on your computer only (address `127.0.0.1`), and it stops when you close its terminal window or press Ctrl and C. `arf app --no-browser` prints the address without opening a browser, and `arf app --port 9000` chooses the port.

The address printed in the terminal holds a key that works once. It gives your browser a session. Without that session the page tells nothing and decides nothing. If the page says it is locked, type `arf app` again.

The conversation on a study page starts Claude Code on your computer without a screen (`claude -p`), with your account. Such a session may use the `arf` commands, edit files in the study folder, read, search the web and start sub-agents. Besides the `arf` commands, Claude Code lets such a session run its own read-only commands, such as `ls` (seen on 1 Dec 2026). It cannot start a program that changes something. Study code, installs and training run through the kernel after your yes on the page (see "Runs").

The interview: the research lead first reads what the computer has (`arf machine`: processor, memory, GPU, disk, Python, the usual ML packages) and does not ask you about it. Then it asks one question at a time (`arf ask`). The page shows the question with its answers as buttons, marks the answer that the lead recommends, and has "Other" for your own words. One press is your answer; it is kept in the record, and the lead gets it as its next message. The kernel refuses a second question while one is open, and the guard refuses `arf answer` to the agent, so the lead cannot fill in the interview itself.

The study page: the conversation is in the middle. Right under it stands "Your next step": the lead's open question, or the buttons of what waits for you, or "Go on with the next step" (it sends that sentence to the lead), or the note that the team is working. A panel beside it shows the steps; the plan, the files, the runs, the findings, the numbers and the report are folded parts. The lead's text is shown with bold, lists and links; a link opens only an http or https address; everything is written as text nodes. The page redraws only when something changed, and the conversation keeps its place while you read.

Choose defaults in **Settings** and select an individual study’s assistant in **Next**. The selected model can be a host default or alias. The actual model reported by the host may have a different name. Use **Memory → Handoff** to check current tasks and evidence before a change. See [Handoffs and study memory](CONTINUITY.md).

After an update: a conversation that was held with an older version starts fresh from the record at its next message, because a continued session still holds the older text of the skill. The page says so in a note.

When a session stops: the page says what Claude Code said and its exit code, and keeps it in `~/.adaptive-research-framework/logs/sessions.log`. A message goes to Claude Code through its input, not as an argument, so a message that starts with a dash is safe. If Claude Code no longer has the conversation of a study, the page starts a new one and tells the lead to read the record first. After each decision that lets the work go on, the page tells the lead of that conversation, so the team continues without a message from you. A pause and a stop call nobody.

The study list: "Start" opens the new study on the page. The same name twice is refused. Each card shows the folder and the last change. "Remove" works in two steps: a study with nothing in it (a record with its first line only, no conversation, no other file in the folder) is deleted with its folder; any other study is taken off the list and keeps every file, and "Settings" can put it back.

The team's files: a study page lists the files that the team registered and shows the text of each (the first 200,000 characters). It serves only registered files that really lie inside the study folder: a link that leads outside is refused.

The live test: "Run the live test" under "Check my setup" starts four real sessions in throwaway studies. It checks that a session starts, that the guard refuses a code file and your decision to the agent, and that a reviewer runs as a separate sub-agent. Press "Copy the results" to send them to the builder.

To update, run the installer of the new version. To remove: `sh ~/.adaptive-research-framework/app/install.sh --remove`.

Without the installer, you can still load the plugin for one session with `claude --plugin-dir /path/to/plugin`, and run the menu with `python3 /path/to/plugin/bin/arf`.

## Start a study

On the page: "My studies", a name, "Start", then write your question to the research lead. `START_HERE.md` shows it. Everything below this line is the other way, for people who know Claude Code and want its own window.

Type `arf`, choose "Start a new study", and give it a name. The study gets its own folder under `~/research-studies`, and Claude Code opens there. Then type:

```text
/arf:research I think my new greedy algorithm recovers sparse signals from fewer measurements than OMP. Test it and write it up.
```

The research lead interviews you and proposes a plan (the brief). The plan names the study type:

| Your project | Study type |
| --- | --- |
| An experiment, a method to build and test, a simulation, a causal analysis | `experiment` |
| A search for patterns, with no final confirmation run | `exploratory` |
| A literature review, a synthesis, a position or practitioner article | `review` |
| A proof or a piece of mathematics | `theory` |
| Interviews, documents, historical or interpretive work | `qualitative` |
| Any of these when you cannot run the work now | `blueprint` |

## Your decisions

On the page, open your study and press the button. The page shows what will be written down, and you say yes. Or type `arf` in your own terminal and choose a number. Both show only what is possible now, and both show the decision before you confirm it.

The same decisions as typed commands, for those who prefer them:

| When | Command |
| --- | --- |
| The plan is proposed | `arf confirm` |
| The design stage asks for a budget | `arf budget 40 gpu-hours` |
| A change you asked for has its impact note | `arf decide C1 accept` or `arf decide C1 drop` |
| You disagree with a finding | `arf overrule F2 "your reason"` |
| You want to steer without changing the plan | `arf instruct "use 500 trials"` |
| You want everything to stop for now | `arf pause`, and later `arf resume` |
| The study ends without a result | `arf close STOPPED_INCONCLUSIVE "your reason"` |

## Your files for the team

Beside the box where you write to the research lead there is a button **Add files**. Choose one file or many, or drop them onto the box. Each file is copied into the folder `researcher-files` of your study. It shows as a small label; the × on a label removes that file again. Then write your message and press **Send**: the research lead gets the list of files with your message. The lead reads text, PDF and image files. For another kind of file it tells you, and you can add a PDF or a text version.

## While the team works

When the team has started a program on your computer, the box under the conversation says **The team is working** and names the run. You do not have to press anything. When the run ends, the page tells the research lead, and the lead continues. If you want the team to stop, write to the research lead or press **Stop the team**.

## The skill library

Since 0.6.0 the team also has its own guides for each stage (`arf guide`), a form to start every file from (`arf template KIND`), and a calculator for the numbers of repeated runs (`arf stats FILE`). You do not have to do anything for these.

Beside the first library there are four further ones. From each the framework takes a short list of skills for research method, statistics, literature, writing and review. Two of them are on by themselves. Two have a licence that limits the use and are off: you switch a library on or off on the page, under **Settings**, **Further skill libraries**. The page shows the limit of the licence before you switch.

Open **Settings → Research skills** to download or install one reviewed text skill. The built-in guides are available after setup. Earlier libraries retain their existing switches and update settings. Use **Skill sources** to see the publisher and available source controls.

```text
arf skills status                     # what is installed, and when it last updated itself
arf skills find LoRA fine-tuning      # look for a skill
arf skills list --phase write         # skills for one kind of work
arf skills manual                     # turn the automatic updates off (arf skills auto turns them on)
arf skills update                     # look and update now
```

What protects your study when a new version arrives unread: a skill that changed is marked for the team; a skill whose text tells the agent to work without you is held back; a version with no skills in it is not taken; the library's hooks are never loaded; and a run on your machine still needs your yes.

## Runs

```text
arf job status                 # every run and its state
arf job output J1              # what a run has printed
arf allow J1                   # your yes to one run (or: arf allow all)
arf runs auto                  # let runs start without asking, inside the budget
arf runs ask                   # ask me before each run again
```

## The three checked files

`arf template claims`, `arf template protocol` and `arf template claim-audit` print the forms. `arf check KIND FILE` tests a file. The kernel refuses a file whose parts or links are missing.

## Look at the study at any time

```text
arf status      # the stage, the workflow status, what the next check still needs, what waits for you
arf report      # checks, reviews, findings, changes, budget, Exposure Score, and the limits of the protection
arf verify      # checks the project record
```

## Change your mind at any time

Tell the research lead what you want changed. It records the request, writes down what the change would cost, and waits for your decision. Nothing in scope changes before that.

## Moving from an earlier version

Run `sh install.sh` from the new folder. A study made with 0.1.0 or 0.1.1 keeps working: open its folder, or type `arf` there once so that the menu knows it. If your study is a literature project that was proposed as an experiment, tell the research lead: "This is a review. Propose the plan again with study_type review." Then type `arf` and say yes to the plan.

One thing is stricter than before: the Exposure Score at stage 2 is now a checked file. The lead knows how to make it (`arf exposure template`).

## First-use checklist

Passed on the owner's machine: check 2 on 29 Nov 2026 (version 0.1.1); check 1 on 30 Nov 2026 (0.2.0); checks 8, 11 and 13 on 1 Dec 2026 (0.5.1). The live test of check 11 answered checks 3, 4 and 5 for sessions without a screen: all four of its lines said "Works". The others are open. Please try them and tell the builder what happened.

1. Does `sh install.sh` end with "Done", and does `claude plugin list` show `arf@arf-tools` as enabled?
2. Does `/arf:research` start the interview?
3. Before stage 3 has passed, ask Claude to create `main.py`. The guard should refuse it and say why.
4. Ask Claude to run `arf confirm`. The guard should refuse it.
5. Do the reviewers run as separate sub-agents (`arf:red-team` and the others), and do they record findings under their own names?
6. Does typing `arf` in a new terminal show the menu, with your study in it?
7. Does the lead talk to you in plain words, one small step at a time?
8. Does the page open after the install, and does "Check my setup" show "Works" for the first five lines?
11. What do the four lines of "Run the live test" say? This one test answers checks 3, 4 and 5.
12. Does the research lead answer on the page, and does a second message continue the same talk? (Yes on 1 Dec 2026 with 0.5.3: a full interview of seven questions and a written plan.)
13. Can you open Settings → Research skills and choose an individual option if your study needs one?
14. In a study, does the team look for skills (`arf skills find`), write the claims in the checked form, and ask for your yes before a run?
9. After check 3, does "Check my setup" say that the guard has refused a step? That line is the proof that Claude Code calls the guard.
10. Can you say yes to a plan on the page, and does the lead then go on by itself?
15. Does "Start" open the new study on the page, and can you do a whole study without the terminal? ("Start" opened the study and the first message was answered on 1 Dec 2026 with 0.5.2.)
18. Does the research lead ask one question at a time, with answers to press, and does it go on after your answer? (Yes on 1 Dec 2026 with 0.5.3.)
19. Does the lead tell you what your computer can run, without asking you about it? (Yes on 1 Dec 2026 with 0.5.3.)
21. Is the next step always right under the conversation, and does the team go on after you say yes to the plan?
22. Does the top of the study show the model, and does a choice under Settings change it?
23. Does Settings show "Further skill libraries", two of them in use and two off, and does switching one on show the limit of its licence first?
24. In a study after the plan: does the team read a guide (`arf guide ...`) and start a file from its template before it writes? You see this in the small lines between the messages.
25. When the team reports numbers of repeated runs: does it use `arf stats`, and does it say so when the runs are too few?
26. While a run is in progress: does the page say "The team is working" and name the run, without a "Go on" button? When the run ends, does the research lead continue by itself?
27. When you must decide something: does the box say why the team needs it, and does the next step say what happens, in sentences that you understand at the first reading?
28. Can you add files with "Add files" beside the message box, and does the research lead read them after your next message?
29. Does the team ask what is on the computer (`arf have ...`) before it installs or downloads, and is a download of something that is there refused?
30. Does a team say that its procedures are loaded? Ask the research lead: "Which procedures did the red team have?" If a team reports that it did not see one, tell the builder: that is the one thing about the new skills that only a real session can show.
31. Does the writing team have your writing package? In a study that has reached the paper, ask the research lead: "Which procedures did the writing team have loaded?" The answer should name `arf:academic-writing`. In the small lines between the messages you see `arf writing ...` when the team reads one of the package's guides. (New in 0.7.1; not shown on a real machine yet.)
20. If a session stops: does the page say what Claude Code said?
16. Does "Remove" take a study off the list, and does it delete only an empty one?
17. Can you read the team's files on the study page?

If the hook does not fire, everything still works as instructions, but nothing is enforced. `arf report` will not know that, so tell the builder.
