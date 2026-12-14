# Model assignment in ARF 0.24.0

Linux, macOS and Windows · 13 December 2026

**Start with Single model.** Existing studies retain their settings, study pins and original task records. A new installation still asks you to select an assistant. Nothing in this release buys a plan, signs into a provider, starts a model server or downloads weights.

| Choice | How work runs | What you have to configure |
| --- | --- | --- |
| Single model | ARF uses the existing assistant and its normal conversation and team mechanism. The underlying CLI may choose its own internal subagent model. | Your usual selection. A local Chat only choice remains advisory. |
| Hybrid | ARF dispatches each managed role through a separate tool-checked worker, records its reported identity and checks its permissions. | A named primary, a specialist selection, and an independent verification model. Approve all participating models first. |

Automatic specialist selection, fallback and two-opinion review are optional Hybrid settings. The browser coordinates Hybrid turns. A separate CLI session run by hand or a native agent outside ARF does not participate in that routing policy. Keep other writers out of a study while it is running.

## Retest a failed Hybrid approval after upgrading to 0.24.0

Stop active turns and check independent jobs before closing ARF. Install the new release with the same operating system account. Keep the existing ARF home, studies and provider logins. The standalone 0.23.1 diagnostic is version-specific. Use the 0.24.0 browser approval dialog for the retest.

Check **Manage approvals** first. The count is shared across every provider and does not identify the selected model. Keep working approvals, including Codex. A successful standalone diagnostic does not save an approval. Use the browser to approve a missing model. The test must complete the diagnostic operation and return its receipt on the next request.

1. Check the workspace version. Open **Settings → Configure model assignment → Approved models**. Keep other role edits for later.
2. Choose a provider and **Discover models**. Select the exact model, review the synthetic test and choose **Test and approve**. Test each failed selection individually. The provider may count the test toward usage.
3. Verify that each successful approval appears in **Manage approvals**. Reapproving an existing model will not add another row. If a test fails, record the displayed error and CLI version. Keep raw CLI streams, login keys and account files private.
4. Once the intended models pass, select **Hybrid**, set the roles and review the data-sharing confirmation before saving. An existing study has a separate control next to **Next**.

| Result | Meaning |
| --- | --- |
| Answer without calling echo_check | The worker returned text without requesting the one-time function. No receipt was issued. |
| Missing exact receipt | The worker invoked the function but failed to return its result correctly. |
| External, duplicate or malformed plugin | The isolated session reported a plugin other than an accepted built-in descriptor. The session stops. Keep your regular Claude Code installation intact. |
| Unrecognized built-in | ARF requires a compatibility review of this built-in ID. No provider grant is issued. |
| Missing or different session ID | The named event lacks the request ID or belongs to another session. ARF stops the exchange and leaves existing approvals in place. |
| Arrived before initialization | ARF received an unexpected event before Claude confirmed its capabilities. Share only the displayed error and the CLI version. |
| Unexpected Claude UI notification | The UI event did not match the supported redraw format. No action is taken. |
| Claude tried echo_check directly | Claude attempted a native operation. ARF stops even if Claude later reports a successful response. Leave the model unassigned if this persists. Do not grant extra native tools. |
| Blocking, tagged or malformed notice | A notice may carry an intervention or a configuration warning. Check the displayed reason. Do not disable safeguards. |
| Warning or interruption | Review the warning in Claude Code. ARF does not resend the request or switch accounts. |

### How Claude session checks work

Each isolated request receives its own [session ID](https://code.claude.com/docs/en/cli-reference). The earlier worker learned this ID only at initialization. Claude Code 2.1.333 can send a [UI redraw notification](https://github.com/anthropics/claude-code/issues/99211) earlier. ARF now checks the ID before handling this notice and discards its display metadata. The notice cannot initialize the worker or invoke a tool. ARF still checks the initialization record, account, model, permissions, plugin inventory and final result before acting on a request.

For Claude Code, the first [structured response](https://code.claude.com/docs/en/agent-sdk/structured-outputs#recognize-the-structuredoutput-tool-call) must request the diagnostic operation from ARF. ARF checks the random input and returns a separate receipt. The next response must include that receipt. A successful CLI exit alone cannot approve the model.

Claude can send [informational messages](https://code.claude.com/docs/en/agent-sdk/typescript#sdkinformationalmessage) during either step. ARF accepts ordinary display messages in the verified session and discards their text. It checks levels, fields, blocking flags and tool links. Recognized hook and interruption wording can also stop processing. Text checks are supplementary and cannot recognize every wording or language. Notices cannot authorize a tool, supply the receipt or trigger a fallback.

For Codex, ARF declares only the current role's tools directly in the `arf` namespace. A model may still see its CLI's own controls. ARF rejects unexpected requests and keeps the tool broker, account, session, sandbox and model checks in place. For Claude Code, a built-in record must match the known name, built-in path and source exactly. ARF checks the rest of the session independently on every step. The worker uses a temporary plugin directory and leaves normal Claude settings in place.

Implementation references include [Codex 0.174.0 namespace handling](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/core/src/tools/spec_plan_tests.rs#L2611-L2654), [Claude Code built-in mods](https://code.claude.com/docs/en/plugins/mods/overview), [plugin settings](https://code.claude.com/docs/en/settings-reference) and [environment variables](https://code.claude.com/docs/en/env-vars).

## If New study defaults reports a provider storage error

In 0.23.0, a group-writable application directory could trigger a provider file error before the file existed. The failure occurs while opening local settings and does not require a model request. On Windows and macOS follow [Desktop setup](DESKTOP.md) for storage checks. On Linux use the account that starts ARF and run these read-only commands.

```sh
d="${ARF_HOME:-$HOME/.adaptive-research-framework}"
whoami
umask
stat -c '%A %a %U:%G links=%h %n' -- "$d" "$d/routing-providers.json"
```

- A missing `routing-providers.json` is expected until a model is first approved. Do not create an empty file.
- For the private default folder with no provider file, the 0.24.0 Linux installer corrects group write access when the current user owns the directory and other users cannot write. It changes only that directory. It never recursively changes permissions or ownership.
- For a custom `ARF_HOME`, use a private directory owned by the ARF account. The installer does not change an existing custom location. If the directory is shared, consult its owner before changing permissions.
- If provider data exists, check its origin and integrity first. A normal saved file is a regular, single-link file owned by the ARF account with mode `0600` inside a directory such as `0700`. A previously writable location with provider data needs manual review. If records are damaged, preserve the original and restore a verified backup. Keep provider contents and credentials private.

After correcting permissions, reopen **Settings → Configure model assignment**. A successful load shows the approved-model list or an empty list for first use.

## Set it up

1. Save a specific primary under **Settings → Research assistant and model**. Use **Next** for an existing study. Hybrid local primaries require **Research tools**. A model that passes chat but fails the tool exchange can still be used in Single model with Chat only. Embedding-only models cannot work as research agents.
2. Open **Settings → Configure model assignment** for future studies or select the **Single model** or **Hybrid** control beside **Next** in an existing study. Practice studies start in Single model. Existing studies never inherit a new Hybrid plan by opening them.
3. Expand **Approved models**. Choose a provider, select **Discover models** and pick one model. Review the one-time synthetic tool test, check the consent box and select **Test and approve**. Repeat for every model, including the primary. These tests can consume provider quota. Merely viewing assignments does not start inference.
4. Choose **Hybrid**. Assign the specialist and independent verifier. Configure individual teams or additional controls if needed. Select **Review changes**. Read the list of recipients, authorize data sharing and save.
5. Test a disposable study with a small input. Ask for a coding or writing assignment and its independent verification. Check **Tasks** for the owner, evidence and verification. Check **Activity and handoffs** for actual models, attempts, tool calls, holds and panel decisions. An answer alone never verifies a task.

**Next** remains the configured primary. **Last reported** can show the exact model behind a Claude alias or the fallback used for the last lead answer. A specialist's model appears in assignment history. To change a primary, first finish or stop the turn, reconcile any unresolved operations and save **Single model** in that same scope. Change the primary, then approve and save the desired Hybrid plan again. Changing assignments starts fresh worker contexts and preserves the conversation record.

## Role boundaries

| Category | Roles | Dispatch rule |
| --- | --- | --- |
| Primary | Research Lead | Owns coordination and delegation. The primary stays fixed unless its approved fallback is eligible. |
| Specialist | Research, architecture, coding, experiment and writing teams | A specific team override wins. Otherwise the assigned specialist runs, or automatic selection ranks eligible candidates. |
| Independent verification | Criticism, review panel roles, chairs, evidence verifier and adjudicator | A model distinct from the configured producers. Targeted verification also checks the recorded author of each submission. |

A primary and a specialist may share a model. Use three distinct models if you want distinct capabilities. A second verifier is needed when the usual verifier produced the work. A reviewer cannot give itself a different role, edit a plan or directly assign teams. The lead registers delegated obligations before dispatch. If a provider stops, unfinished work stays visible in both the study and team checklists.

ARF-managed workers get role instructions and the relevant order. Delegated workers do not inherit the lead's conversation. The broker provides structured study commands and authorized file operations. Hybrid does not expose the underlying CLI's general shell, native delegation or arbitrary browsing tools. Research commands can access the network. Retain Single model for work that depends on native host features outside the broker.

For targeted checks the lead assigns `Verify T1` or `Verify W1` to the required verifier. Reassign existing unfinished work with `Work T1` using the actual ID. Pre-upgrade or Single model submissions lack Hybrid author receipts. Finish them through their original workflow or reopen and resubmit the work in Hybrid. ARF will never manufacture a producer identity to let a check pass.

## Optional controls

### Fallback models

A category has no fallback until you select one. An explicit availability or capacity signal can cause one attempt on that approved alternative before the first tool request. A backup can receive the original prompt, available context and a scoped handoff. Do not select a remote backup for data that must stay on your computer.

Permission failures, changed credentials or model identities, malformed replies, cancellations, exhausted budgets, ambiguous failures and activity after a tool request stop work. Provider responses vary. An unrecognized quota error can require manual intervention. A child failure cannot trigger a replay of the parent assignment.

### Review disagreements

**Require two independent reviews** asks two separate approved models to read the same evidence, without each other's opinions or study tools. The panel checks submissions in targeted Hybrid verification. A reviewer cannot be an author. Choose a separate adjudicator to resolve disagreement. A split without an eligible judge remains open. A negative decision returns the submission for revision. A positive decision still requires ARF's regular verifier, including required page receipts and team findings.

The evidence packet contains complete UTF-8 work outputs, approved team inputs where applicable and paths and hashes for uploaded sources. It is limited to 128 KiB. Each panel opinion needs a specific rationale and an exact quotation of at least 12 characters from output text. The journal keeps verdicts, hashes and citation positions. PDF reading stays with the ordinary verifier. Unsupported or oversized work products pause panel review. Split the work into smaller reviewable outputs or review the setting explicitly.

Model identifiers and available digests can rule out known collisions. Two serving names cannot establish that weights, training data or reasoning are independent. Keep human review for consequential decisions.

### Specialist selection and benchmarks

Each authorized benchmark uses a small synthetic task and a one-use test tool. No study material is needed. The seven workloads cover primary reasoning, the five specialist teams and verification. A correct tool exchange earns 20 points. Each of five exact checks earns 16. Passing requires at least 84 and every critical check. Results expire after 30 days and bind to the provider, model identity, account or endpoint, workload and protocol version. A new attempt supersedes an old measurement.

**Select specialists by benchmark results** uses only the assigned specialist, explicit specialist overrides and the approved specialist backup. The backup is also a candidate for initial dispatch. Role overrides remain fixed. The highest passing score wins, then remaining attempts, then provider and model name. With no eligible result the work pauses. Automatic fallback also requires a fresh passing score. Benchmarking the primary or verifier does not let the system replace either. Scores indicate performance on the fixture alone.

### Resource limits

Optional ceilings cover total study attempts, attempts per role, study tool calls and seconds per attempt. Set positive integers up to 1,000,000. Blank fields add no extra ceiling. Existing provider, research-run and broker limits continue to apply. Failed attempts, panel votes, fallbacks and interrupted worker reservations count. Limits persist across restarts and mode changes. Setting a ceiling below current use does not restore spent capacity.

Time checks are cooperative. They can stop the next operation and reject late replies, but cannot forcibly stop server-side generation or a dispatched job. A lead's elapsed time includes time spent waiting for children. The app does not know your remaining subscription credits or guarantee a token or money cap. Setup probes and synthetic benchmarks are separate from study work.

## Recovery and backup

1. Stop the turn. Check the authoritative task board, output files and job IDs. Resolve reserved or dispatched jobs first. A client disconnect is not proof that server work stopped.
2. Open the study model control and expand **Activity and handoffs**. Inspect the role, operation and task IDs. Confirm only after checking the result and that all affected workers stopped. Then select **Reconcile holds**. This closes abandoned reservations and records the reviewed handoff. It never reruns a job or verifies a task.
3. Confirm the model settings. Send a fresh message to continue using the existing task IDs. If the evidence changed again, review it again. Revoke an approval from **Approved models** to prevent future use in every study until approved again.

Back up each entire study including `.arf/continuity/routing/` and the whole ARF home directory, normally `~/.adaptive-research-framework/`. Copy paired databases and identity files together while the app is stopped. The approval inventory and benchmark history are shared across studies. Clearing a chat retains obligations, routing receipts and usage. Purging a managed study removes its local study records. Provider-side logs and independent backups have separate retention.

Hybrid uses personal Claude Code or ChatGPT-backed Codex CLI sessions where supported, or existing Ollama and vLLM loopback services. Claude aliases resolve during approval and pin a full model identity. If the CLI cannot confirm the account, model or required worker isolation, ARF pauses. A local URL alone does not guarantee offline computation. Check provider settings and network permissions before sending private data.

See [local models](LOCAL_MODELS.md), [task verification](TASKS.md), [handoffs](CONTINUITY.md) and [retention](MEMORY_AND_DELETION.md).

