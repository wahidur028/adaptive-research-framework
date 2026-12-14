# ARF 0.24.0 · Tasks and verification

For platform requirements and Windows or Mac upgrade steps, see [Desktop setup](DESKTOP.md). The shell upgrade examples below use Linux.

For the two execution modes, study-specific approvals, benchmarks and recovery, see [Model assignment](MODEL_ASSIGNMENT.md). Save Single model before changing a Hybrid primary.

13 December 2026

The Research Lead owns the whole study. Each of the 16 named team and review roles owns its assigned work. ARF stores a single checklist with a study view and a view for each role. A task can appear in both views and counts once in the study total.

## Start with the decision you need

1. In the study composer, choose **Before decision** if you need each item checked before the next approval. Choose **By final step** for work that depends on an earlier approval, such as running an experiment after approval of the design.
2. Give each requested action its own line. Select individual files or a folder. Send the message. Merely importing a folder does not create a review obligation.
3. Open **Tasks** beside **Memory**. Compare the number of file reviews with the number you intended to send. Inspect the list of actions separately. Use **Add tasks** for omissions and **Add step** for dependencies within an assignment. Use a specific step deadline when the work belongs to an intermediate gate. Review and confirm the proposed change.
4. Filter by team, status or search term. Expand a row to inspect its owner, inputs, prerequisites, evidence, checks and history. Use **Refresh** for the current status. The label beside each chat reply records the status when the reply arrived.
5. Resolve gaps before relying on the result. The owner can report partial progress or a block. The verifier can return a delivery for correction. Only the researcher can waive or reopen a requirement through the study page. Each action requires a reason and a fresh confirmation.

**Example.** Send 20 PDFs with one instruction to produce a comparison table. Expect 20 file reviews and a separate table task. If one file is unreadable, the count stays at 19 of 20 verified. Waiving the last review allows an explicit exception and leaves the count at 19 of 20 with one waiver. Never describe this as a review of all 20.

## What enters the list

| Source | Registration |
| --- | --- |
| **Auto tasks** | Captures explicit lists, selected files and likely work requests. Uses English wording to infer some deadlines. Conversational questions, short interview replies and summary requests on finished studies can stay outside the list. |
| **Before decision** or **By final step** | Explicitly tracks the request and selected files for this send. Use these modes for critical instructions, multilingual requests or ambiguous prose. |
| **Discussion only** | Skips adding this message and its files. Existing requirements remain. |
| Researcher instructions and accepted changes | Register work with the lead. The lead reconciles further commitments against the list. |
| Named team orders | The managed tool or hook records work before dispatch. Newline-separated instructions, including reviewer tasks, become individual requirements. |
| Existing team assignments | Active legacy W assignments and newly tracked W work appear in the list. Already approved historical assignments and old chat messages are not converted retroactively. Add any continuing requirements explicitly. |

Separate lines, numbered items and semicolons followed by whitespace can split a request. A header can become a task. Prose can contain several obligations that the parser cannot distinguish. Check the resulting scope. The framework cannot enforce an instruction that was never recorded. Repeating a new request can create new tasks. Use existing IDs when continuing a prior order.

Folder selections expand recursively to eligible files. Overlapping paths are counted once per message. Skipped uploads, files outside the selection, unsupported paths and files added later require attention. The board represents registered paths, not a live directory subscription. Confirm that the upload succeeded and the file count matches.

## How work moves between people and teams

| Responsibility | Required action |
| --- | --- |
| Research Lead | Compare the request with study and team lists, register missing steps, assign owners, request independent checks and report remaining gaps. |
| Assigned role | Check its local list and the overall study before starting and returning. Register required substeps, inspect sources, submit specific evidence or record the block. |
| Evidence verifier | Inspect submitted work, sources and evidence. Verify each requirement or return it with the defect. |
| Adjudicator | Independently verify work produced by the evidence verifier. |
| Researcher | Decide scope changes, approve runs and study decisions, waive or reopen tasks. |
| ARF kernel | Check role permissions, dependencies, current evidence and deadlines at controlled transitions. Keep history, computed counts and decisions separate. |

A child must close before its parent can be submitted or verified. A decision-critical child blocks the study even if the parent has a later deadline. Substeps inherit their parent's deadline unless made more urgent. An unresolved task with no parent still counts in its team's list and the overall study. A waived parent does not waive its children. Verified, waived, unresolved and file-review counts remain separate.

A team reply saying “done” has no effect on the checklist. ARF labels replies as interim while work remains. The lead should give the verified count, missing IDs, owners, reasons, next actions and any waivers before making a recommendation. A limited result must be described with its actual scope.

### Decision rules

- **Before decision** blocks brief confirmation, accepting changes, positive review verdicts, panel configuration and key panel decisions, finding overrides, new spending authority, automatic run permission, reservation, allowance and dispatch. The supervisor rechecks run prerequisites before starting. Existing processes are not killed by adding a task.
- **By step** blocks the specified gate and later gates. The page numbers steps from one. A deadline for the current decision also applies at the current step.
- **By final step** allows the intervening approvals needed to do the work. Any unresolved registered item prevents final completion.
- ARF can still receive corrections and report partial results. Researchers retain pause, refusal and stop controls. Stopping an incomplete study records a stopped outcome.
- A changed file, returned result or reopened dependency can make a previously checked task and its dependents stale. Earlier approval records remain in history. Inspect the current status again before use.

## Operating instructions for the lead and team

Use the study directory. The examples use sample IDs and `STAMP` as a placeholder. Get the latest stamp with `todo show` before each update. Managed tool sessions supply their own acting role. An explicit `--as` must match it.

```sh
arf handoff
arf status
arf todo list
arf todo list --offset 30
arf --as research-team todo list --mine
arf todo show T1
```

A list page contains up to 30 items. Inspect the matched count and continue until every item is accounted for. Use `todo show` for full titles and history. Checklist T identifiers and review ticket identifiers belong to different commands. A checklist check never grants a stage review verdict.

### Register and route work

```sh
arf todo add "Reconcile cohort counts" --owner research-team --due decision
arf todo add "Write the comparison" --due final --depends T1
arf --as research-team todo child T1 "Check missing cohort IDs" --critical
```

For a new managed assignment, give the lead's team tool an order like this, substituting the correct parent ID.

```text
Parent T1
Critical: Check exclusions against the original cohort
Recalculate the sample totals
```

Without an explicit parent, ARF links orders to a single eligible open lead root when there is exactly one. Otherwise it registers them as separate study requirements. Select a parent explicitly when the relationship matters. For existing assignments, send exactly `Work T2 T3` to their owner, or `Verify T2 T3` to the designated verifier. Send the command alone, without extra text. A role can register its own children. Only the Research Lead or researcher can assign someone else.

### Deliver, check and correct

```sh
arf --as research-team todo show T3
arf --as research-team todo start T3 --stamp STAMP
arf --as research-team todo submit T3 --output outputs/cohort.md --location "Table 2, row 4" --note "Two missing identifiers reconciled against the register" --stamp STAMP
arf --as evidence-verifier todo show T3
arf --as evidence-verifier todo verify T3 --note "Recounted the IDs and matched both entries to the source rows" --stamp STAMP
```

The output must be an existing nonempty work product within the study, outside uploads and private folders. Write the actual report before submission. For a shared output, give each source a distinct evidence location. A changed shared report can invalidate every task that cites it. A read-only reviewer can cite the inspected manuscript or results and put the finding in the note. The reviewer cannot edit the work. If a suitable record is missing, ask the lead to preserve it and check it before submission.

Use `todo partial` for unfinished work, `todo block` for an obstacle or `todo return` as the verifier for defective submissions. Supply an ID, a reason with `--note` and the latest `--stamp`. Use `todo start` after correcting a stale source or returned task. Recheck affected downstream work.

For W assignments, keep the existing `arf task start`, `checkpoint`, `block`, `finish` and `retry` workflow with the proper role and attempt number. The team must close registered child steps before delivery. A produced W file enters independent review. For several listed checks the verifier supplies a separate `--check "finding"` for each check in `todo show W1` order, plus `--note` and `--stamp`. A missing or repeated finding cannot clear a multi-check assignment. Each check is part of its W assignment. Register steps separately with `todo child` when each needs its own lifecycle.

### PDF review and other material

For tracked PDFs install Poppler utilities if missing. On Ubuntu or Debian the package is `poppler-utils`. Both `pdfinfo` and `pdftotext` must be available on the ARF machine.

```sh
arf --as research-team todo read T4 --page 1 --end 3 --stamp STAMP
```

The owner starts the file task and retrieves all pages. After submission the verifier independently retrieves all pages using its own role. Each request covers up to five pages and 18,000 extracted characters. Refresh the stamp each time. Blank, scanned, protected or unreadable pages can prevent verification. Record a partial review or block, then arrange OCR or an explicit scope decision. Inspect figures and tables separately when the text layer misses them.

Page receipts demonstrate text retrieval. They cannot establish understanding, scientific accuracy or inspection of a visual figure. Other formats rely on the named role's evidence and separate review. ARF cannot establish that every line of a spreadsheet was read. Register row groups, files, test cases or other units separately where coverage matters.

## Continuity and limits

- The checklist is local to one study. The study view aggregates all its roles. It does not merge unrelated studies. The checkpoint and assistant switch use the current task state. Reread the handoff, then both lists. A stale confirmation must be reviewed again.
- **Chat only** can discuss supplied excerpts. It cannot inspect study files on demand, run tools or verify work. Tasks registered from chat stay open until a tool-enabled assistant performs them or the researcher changes scope. Use **Next** to switch.
- Clearing chat preserves tracked instructions, file names, evidence, notes and history. These can appear in study reports and be available to study roles. Avoid including credentials or confidential personal details in task text. Back up the whole study, including its local records and source files.
- The task history uses an append-only hash chain within the study database and references the team assignment database. ARF checks its integrity. Missing or damaged records block controlled completion. Restore a consistent backup before continuing.
- The command broker and managed hooks check declared roles. Direct shell access, an unhooked agent or a person with write access to the study directory are outside that boundary. A role is not an authenticated individual. Several roles may run on the same model. Independent human review remains necessary for consequential decisions.
- The page preserves the model's original words and adds an audit label. A model can still make a misleading textual claim. Use the current board and inspected evidence for decisions.

## Upgrade from 0.18.0

Stop the app after active work has settled. Back up the complete study directories, settings, and previous installation. Keep the original 0.18.0 package. Under the same Linux account, from the directory containing the new archive, run the following.

```sh
sha256sum arf-0.24.0-linux-rf.tar.gz
tar -xzf arf-0.24.0-linux-rf.tar.gz
cd arf-0.24.0
sh ./install-linux.sh --check
sh ./install-linux.sh --no-page
"$HOME/.local/bin/arf" app
```

Compare the digest to the release verification note before installing. The full launcher path avoids an old `arf` shell alias. Confirm **v0.24.0**, the selected assistant in **Next**, the handoff, files, memory and **Tasks**. Review an existing study before authorizing new work. No new subscription or model selection is required on upgrade.

For rollback, stop the app, preserve the latest study data separately, reinstall the previous package and use matching pre-upgrade backups. An older runtime does not enforce the new Hybrid controls. Keep any newer work available for deliberate reconciliation.

