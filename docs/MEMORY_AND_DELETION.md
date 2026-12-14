# Study memory, comparison and deletion

ARF 0.15.0 for Linux · 12 December 2026

This cumulative upgrade reads the previous study ledger, assignment store and memory journal in place. Stop old browser servers, finish assistant turns and let jobs settle. Back up every study including its `.arf` directory and the application data directory, usually `~/.adaptive-research-framework`. Follow [the installation and recovery instructions](CONTINUITY.md). Preserve any custom `ARF_HOME` or `ARF_STUDIES`. Test a copy first. Restore matching app and data backups for rollback. Never run an older app against new private notes. Older versions do not enforce the new visibility rules.

## Record an observation

1. In a study open **Memory → Add note**. Pick a category. Describe the observation and identify its evidence with a registered artifact, job or event ID and a precise locator.
2. Optionally add tags separated by commas. A **topic** groups statements about one assertion. **Claim** and **Value** capture a comparable observation. Put the measurement conditions in the claim, for example `Test accuracy on fold A` with value `81%`. Use different claims for different conditions.
3. Use **Only me** to withhold the note from managed assistants, other studies, handoffs and Markdown exports. This is application-level access control. The trusted local OS account can still read the journal.
4. Save the proposal. Check **Source and history** against the actual evidence. Verify only supported observations. A proposal never approves work. The verified view requires a current source, a current brief and no unresolved conflicts.

The timeline comes from recorded events. Curated memory comes from explicit proposals and reviews. The seven categories, handoff and lead, producing team and reviewer permissions are described in [CONTINUITY.md](CONTINUITY.md). Private observations and reviewer notes are separate from shared study assertions. Producer tools can see their own proposals and verified study notes. Even a competing hidden proposal can withhold a verified observation. Its contents stay hidden.

## Find and verify knowledge

Use **Filter by category, tag, source or status** to combine exact case-insensitive filters. Select **Ready to use** for verified keyword matches. **Semantic search** can also find related terms. **Needs review** shows pending, stale or conflicting notes. **All notes** retains review history. **Study timeline** ignores note filters.

```sh
arf memory recall --category procedural --tag split
arf memory semantic "replication" --confidence high
arf memory search --source E12 --state proposed
arf memory history M0001
arf memory conflicts
arf memory health
```

- A changed brief, changed registered file or frozen input, or changed job record can withhold a note. The journal chain and recorded references are checked locally. An event hash establishes that a record exists. It cannot establish that a scientific conclusion is correct.
- Two different statements under one topic or different values under one claim are held for review. Additional English heuristics check an otherwise matching statement with opposite polarity or a changed single number. They can flag legitimate differences and miss paraphrases, units, multiple measurements and implicit contradictions. A match is a reason to investigate.
- Open **Conflicts → Compare**. Read both observations and evidence. Reject a bad proposal, invalidate obsolete knowledge, or verify a replacement and supersede the old note. If both verified observations are valid under different conditions, use **Different contexts → Keep both** with an explanation. This decision applies to that pair alone and leaves an audit entry. A future stale source or a new competing note still blocks reuse.
- The browser and managed CLI use the same role filtering before search. A handoff contains up to ten recent usable shared notes. Re-export Markdown after review. Existing files in the knowledge directory are static snapshots.

## Local semantic retrieval

The default engine combines SQLite FTS5 ranking or a keyword fallback, a compact English research vocabulary, TF-IDF cosine similarity and context learned from nearby terms within authorized notes. It rebuilds from eligible records for each request. No shared vector store, account, model download or external embedding call is required. The interface identifies matching signals. Ranking scores are relative and carry no confidence guarantee. Unseen terminology in a small corpus may require exact keywords, tags or claim names.

**Optional latent semantic analysis** uses the installed [scikit-learn](https://github.com/scikit-learn/scikit-learn) implementation of TF-IDF, truncated SVD and cosine similarity. For a separate environment, install the optional `lsa` extra from this source package or make scikit-learn available to the Python interpreter that runs ARF. The regression test used scikit-learn 1.8.0. Set `ARF_MEMORY_LSA=1` before starting the app or running the CLI. This setting is optional and the Linux installer leaves the Python environment alone.

```sh
ARF_MEMORY_LSA=1 arf app
ARF_MEMORY_LSA=1 arf memory semantic "reproducible evaluation"
```

The engine line includes **LSA** when it is active. It learns only from the current results corpus, with 4–5,000 eligible documents and sufficient features. Small or degenerate corpora, unavailable packages and larger queries use the built-in engine. No pretrained language model is bundled. Use exact terms for identifiers and for languages outside the English vocabulary.

## Compare studies once

1. Open the receiving study and choose **Memory → Compare studies**. Every search starts with no standing access grant. Select up to eight other listed studies, enter a query and press **Search selected studies**. The selection lasts only in the current dialog.
2. Results include at most 24 current verified, shared procedural, semantic or negative notes. Imported copies, reviewer material, private notes, raw chats, files and unreviewed or stale observations are excluded. No assistant can run a browser comparison through its memory commands.
3. Choose **Review import**. Check both study paths, the observation and the evidence locator. **Import as proposal** rechecks the source revision, eligibility and receiving ledger, and copies the note with provenance. The destination has to review it before recall. The original single-ID **Import note** workflow remains available.
4. A copy has its own lifecycle. Later changes, invalidation or deletion in the source do not update the copy. Recheck it against local evidence. Search across studies never feeds results directly into a running host.

## Delete a conversation or a study

| Path | What changes | Recovery |
| --- | --- | --- |
| **Conversation history → Clear chat history** or **My studies → Clear chat** | Clears saved ARF messages, provider session pointers and transfer history, local per-study raw turns and exported MLflow traces. Disables detailed tracing for that study. Keeps the model selection, research files, notes, tasks, ledger, instructions and recorded decisions. The next conversation starts a new session. | Restore from backup only |
| **My studies → Delete study → Move to Trash** | Removes the entry from active navigation and comparison. The directory stays in place. No timed deletion. | **My studies → Trash → Restore** |
| **Trash → Delete permanently** | Removes the entire eligible study directory, including unregistered files, research records, notes and handoff. Also clears local chat and traces. Check the exact path, counts and backup first. | Type the exact name and confirm. No undo |
| **Trash → Forget and keep files** | Removes the listing, local chat and traces. Keeps the research directory and its memory. Opening the folder from the CLI can list it again. | Research remains on disk |
| **Hide from list…** or legacy **Remove…** | Retains the existing preview. A used study stays on disk with its history. A genuinely empty dedicated browser study may be removed after confirmation. | Restore hidden studies under Settings |

Permanent deletion is restricted to identifiable browser-created study folders. For 0.12 studies the older browser selection, linked-evidence mode, generated folder name and configured parent must match. Moved folders, external projects and folders with links, shared files, nested studies, mounts or repositories can require manual handling. Use **Forget and keep files** to avoid recursive deletion. Stop active assistants and reference checks. Settle outstanding runs and running team tasks before removal.

A preview expires after five minutes and works once. ARF rechecks the study identity, ledger, chat and relevant file inventory. The folder inventory checks filesystem identity, timestamps and sizes. Leave the folder untouched during confirmation. An independent terminal or another program can change files outside ARF's locks. If trace deletion cannot be verified, check the local MLflow environment. A filesystem failure can leave partial cleanup. Keep backups until verification is complete.

These actions cover the local study and ARF's study-specific history. They do not erase provider-side conversations, shared diagnostic logs, external files, backups or copies already imported elsewhere. The local MLflow database may retain the empty experiment. Deletion is not forensic erasure. Close other tabs with open messages or drafts.

