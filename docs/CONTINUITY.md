# Handoffs and study memory

For platform requirements and Windows or Mac upgrade steps, see [Desktop setup](DESKTOP.md). The shell upgrade examples below use Linux.

For the two execution modes, study-specific approvals, benchmarks and recovery, see [Model assignment](MODEL_ASSIGNMENT.md). Save Single model before changing a Hybrid primary.

ARF 0.24.0 · Linux, macOS and Windows · 13 December 2026

[Tasks and verification](TASKS.md) covers the study list, each team's work and per-file checks. A chat-only model cannot perform verification. Tracked requirements survive clearing chat and switching assistants.

For structured filters, private notes, conflict review, semantic search, cross-study comparison and deletion, read [Memory and deletion](MEMORY_AND_DELETION.md).

[Study files](STUDY_FILES.md) are stored inside the study independently of the selected model. Reattach relevant sources after switching. A Chat only selection requires review of the excerpts before sending. Saving a file does not promote its contents to verified memory.

## When an assistant runs out of usage

1. Check the running turn and any independent research jobs. If a turn still owns the study, wait for it to finish or use **Stop the team** in the original app. A detached job may continue.
2. Open **Next** under the study name, or **Study settings → Study assistant**. Choose Claude Code, Codex, Ollama, vLLM or a different model on the same host. For a local service, check its port and access mode in [Local models](LOCAL_MODELS.md). Check the target account and its data handling before transferring study material.
3. Choose **Save for my next message** to wait, or **Start a fresh session now** to continue immediately. Select **Review handoff**. Check the brief, approvals, budget, task attempts, job IDs and unresolved issues. Review the text under **Read handoff.md**.
4. Confirm. Each confirmation is single-use and expires after five minutes. A changed study, assignment, selection, relevant memory revision or registered evidence can require another preview.
5. Check **Last reported** once the host starts. Check open assignments, run output and the relevant study files before retrying work. If the new host fails, fix its sign-in or choose a different host explicitly. Single model waits for you. Hybrid permits a limited preapproved fallback.

The selected host can receive the checked context, including an excerpt of an unfinished request. The lead can request more context through ARF. A new host session cannot inherit another provider's native thread, hidden reasoning, uncommitted in-memory work, unavailable files or unused credits. The application supplies the handoff as the first study context for a new browser session. It cannot certify what a model understood. Ordinary turns in a healthy native session continue normally.

## What the controls mean

| Control | Meaning |
| --- | --- |
| Settings → Research assistant and model | Defaults and remembered model preferences. The setup test uses the global selection. |
| Next | The study's selected target, including an explicit model or the host default. |
| Running | The requested target of the active turn. Stop it in its original app. |
| Last reported | The host and model from session metadata. A provider may report a concrete name for an alias. A saved change is not a host report. |
| Memory → Handoff | A fresh view of the study, including recent confirmed transfer selections. |
| Memory → Study timeline | A derived event index from the original ledger, including historical studies. Private panel reports and rechecks are omitted. |

New browser studies remember the selection at creation. Old studies and command-line studies follow the default until you explicitly choose a study selection. The browser asks for confirmation before a provider change from a previously used session. For a change to or from a local backend, or a change of local model, port or access within an active conversation following defaults, confirm a study selection in Next. This also applies to clients that omit the optional selection check. Select a study target to pin it. A study selection survives a restart. Automatic notifications never choose a different host just because the default changed.

ARF treats common usage, quota and context error messages as a limit. Generic errors still hold automatic continuation. Detection depends on the error the host reports and cannot predict remaining credits. A stopped, failed or interrupted turn requires an explicit new message or confirmed resume. A saved-only transfer also waits for a message. A paused or closed study needs its normal researcher action before resuming work. A completed study still supports follow-up questions.

## Memory workflow

Open **Memory → Add note**. Enter a short observation, select a category and identify evidence with an artifact kind, a job such as `J1`, or a timeline event such as `E12`. Use a precise locator, for example a table or log excerpt. A timeline event records what happened. It does not establish the truth of an unrelated claim. Choose an artifact where file freshness matters. Exclude secrets, private reasoning and confidential material.

| Category | Appropriate use |
| --- | --- |
| Working | A current task checkpoint or implementation constraint |
| Episodic | A significant observation from a past step |
| Semantic | A definition or supported fact |
| Procedural | A repeatable method or a project preference |
| Decision | The rationale for a decision already recorded in the ledger |
| Negative | A failed approach, conditions and why it failed |
| Prospective | A commitment or follow-up that can later be resolved |

- **All notes** includes proposals and historical records. Open **Source and history** for the source reference, confidence, brief version, related note and review actions.
- **Ready to use** returns verified notes with current sources and no unresolved conflicting wording. The lead's handoff includes up to ten recent usable notes. Other notes remain searchable. Search uses local SQLite FTS5 ranking if available and a word-matching fallback otherwise. Search results are rebuilt from authorized records, with no external embedding service.
- **Pending** includes proposals and open verified commitments. **Needs review** includes proposals, conflicts and stale notes. **Failed approaches** includes historical negative notes regardless of their approval state.
- A changed brief invalidates earlier notes for recall. Artifact references check the registered version, file bytes and frozen inputs. A job reference tracks changes in the recorded job. Event references bind to the specified event hash. The kernel cannot check the scientific meaning of a free-text observation or detect every change to an external source.
- A shared topic is a user-defined assertion key. Different text on the same key is withheld for review, even when only wording changed. ARF also flags conflicting claim values and some opposing or numerically different statements. Review each match against its evidence. Reject a wrong proposal, invalidate an obsolete note, or verify its replacement and supersede the old one. **Resolve** closes a prospective commitment. Each review needs the displayed revision and a reason.
- **Import note** copies one current verified procedural, negative or semantic note from another listed study you own. Enter its ID and inspect the source before confirming. The copy is a new proposal, tied to the destination's timeline with source provenance. Changes in the original do not synchronize. There is no shared pool of study contents.
- **Export Markdown** regenerates seven derived views of usable, non-private notes in `.arf/continuity/knowledge/`. Exports represent that moment. Re-export after changes. Existing exports are not a source for automatic recall.

The timeline is automatic. Curated observations require a proposal and review. ARF does not mine all conversations or invent a verified fact from a model answer. The lead is instructed to propose significant decisions, failures and follow-ups. The researcher can also do so manually.

## Who may do what

| Actor | Access through the managed interfaces |
| --- | --- |
| Researcher | Review all notes with a reason, import eligible notes, export reviewed views and switch the study assistant. |
| Research Lead | Read the study handoff, ranked memory, timeline and targeted dialogue excerpts. Propose notes. Review another author's unimported working or prospective notes only. |
| Producing team | Propose study notes. Read its own and verified shared notes. Check usability before reuse. |
| Reviewer or chair | Propose notes for an assigned review. Read its own role's notes. Other reviewers and the lead cannot retrieve these notes through memory. |

Memory cannot grant permission, pass a gate, approve a brief, dispatch a job, change a budget, count as a result or replace the manuscript review process. The hook and broker enforce managed role boundaries. The local OS account and direct terminal remain trusted. Anyone with account-level access to the files can read them. Keep backups and use separate OS accounts where stronger isolation is required.

## Command-line recovery

From inside the study, the lead can use the following commands. Replace example IDs and evidence with the current values.

```sh
arf handoff
arf status
arf task list
arf job status
arf job output J1
arf panel show
arf memory timeline --limit 12
arf memory recall "evaluation split"
arf memory search "reproducibility"
arf memory history M0001
arf memory conversation "held out"
arf memory failures
arf memory health
arf memory propose negative "The smallest split failed." --source J1 --evidence "Run log, final evaluation" --topic split
```

The conversation query is limited to displayed lead and user messages for this study. It returns up to ten short excerpts per page. Detailed traces, team streams, system logs and provider-private data are excluded. Use `--offset` to page results. The terminal researcher can use `arf memory verify M0001 --revision HASH --reason "Reviewed evidence" --researcher` after substituting the full revision hash, or use the page. The terminal requires a typed challenge for researcher review and export. Private reviewer notes are reviewed on the page.

## Storage, recovery and upgrades

| File | Role |
| --- | --- |
| `.arf/record.db` | Existing authoritative event ledger with unchanged rules and format |
| `.arf/team-tasks.db` | Existing assignment store, when used |
| `.arf/continuity/handoff.md` | Generated checkpoint refreshed after committed changes and on transfer |
| `.arf/continuity/assistant.json` | Study selection, turn state, checkpoint digest and confirmed selections |
| `.arf/continuity/memory.db` | Separate hash-chained memory journal created on the first proposal |
| `.arf/continuity/supervisor.lock` | OS lock for the duration of a managed browser turn and queued notifications |

The handoff lives inside the protected record directory to avoid overwriting a researcher's own `handoff.md`. Read it through `arf handoff`. Post-commit projections are best effort. An unsuccessful refresh cannot roll back a recorded decision. Recovery rebuilds the checkpoint from the ledger and supporting records and checks tracked files. A manually edited Markdown copy is never taken as authority. If verification fails, recover the matching records from backup before transfer. Avoid changing the underlying files while confirming.

Use one local filesystem with working file locks. The lock coordinates ARF browser supervisors sharing the same study path. It cannot stop independent terminals, processes started outside ARF, or old app versions that lack the lock. A lock file can remain after release. Never delete it to force a switch. After a crash, check the previous assistant process and run logs before starting another turn.

Before upgrading, finish or stop browser turns, let research jobs settle, close older ARF servers, and back up all study directories including `.arf` and the application data directory, normally `~/.adaptive-research-framework`. Keep any custom `ARF_HOME`, local study locations, existing host configuration and backups together. Existing chats and optional traces remain in application storage. Detailed tracing, when enabled, can retain the handoff as part of a prompt. Check trace and export settings before handling sensitive material.

Run `sh install-linux.sh --check` in the extracted release. Then run `sh install-linux.sh --no-page` under the existing user account. Start `arf app`, inspect the settings and verify a copied study with `arf verify`, `arf status` and `arf handoff`. Installation does not bulk rewrite studies. The first write, handoff or managed turn creates the necessary continuity files. To roll back, stop the app, preserve a copy of current data and restore a matched pre-upgrade app and data backup. Older releases do not enforce new supervisor controls or understand memory.

## Engineering references

The installer bundles the synchronous modules of [Python FileLock 3.20.3](https://github.com/tox-dev/filelock/tree/3.20.3). The license and upstream file identities are included in `THIRD_PARTY_NOTICES.md`. Search uses [SQLite FTS5](https://www.sqlite.org/fts5.html) through Python's built-in SQLite driver. Neither component requires an additional account or a network call to operate.

