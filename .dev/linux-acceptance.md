# First assignment · Establish the ARF 0.24.0 Linux baseline

Start locally, before connecting GitHub if you prefer. This assignment produces two reports and no source changes. Once the private repository is ready, use the checklist below as the body of the first issue. For later fixes use [the issue workflow](issue-cycle.md).

## 1. Owner checks the import

Run these commands in Bash as the project owner. They assume the initial two commits are still on `main`. Review the changed filenames before continuing. The source tag points to the first commit. The second commit should add developer files only.

```bash
cd /home/wahid/projects/Adaptive_research/arf-dev
git status --short --branch
git log -2 --oneline
git rev-parse 'v0.24.0^{commit}'
git rev-parse HEAD
git diff --name-status v0.24.0 HEAD
sha256sum ../downloads/arf-0.24.0-linux-rf.tar.gz
```

Check the archive digest against [Handoff.md](../Handoff.md). If your checkout has pending changes or a different history, inspect them before proceeding. Keep personal paths and account details out of GitHub reports. Check what source each provider can receive. Use a development account without production data or a disposable VM for running tests.

## 2. Codex inspects first

Open a terminal in the clean checkout.

```bash
cd /home/wahid/projects/Adaptive_research/arf-dev && codex
```

Paste this assignment.

> You are the first Linux examiner for ARF 0.24.0. Read AGENTS.md, Handoff.md, SECURITY.md and .dev/linux-acceptance.md. This assignment is read-only. Check the clean main branch, record the full v0.24.0 and HEAD commits, and inspect the import. Report L1–L9 individually. Run only the local static check. Give exact proposed commands for the remaining checks. Distinguish evidence from assumptions. Leave files, Git history, accounts and services alone. No GitHub actions, dependency installs, provider probes, releases or deployment.

Save the sanitized report privately. End the first session. Confirm `git status --short --branch` is unchanged. If a test environment is ready, the owner may authorize the separate checks below.

## 3. Claude Code checks independently

Use a fresh session on the same clean commit. Keep the first report private until the independent report is complete.

```bash
cd /home/wahid/projects/Adaptive_research/arf-dev && claude
```

Paste this assignment.

> Independently review the original ARF 0.24.0 Linux import. Read CLAUDE.md, AGENTS.md, Handoff.md, SECURITY.md and .dev/linux-acceptance.md. Verify clean main, the full v0.24.0 and HEAD commits and their diff. Make your own checklist for L1–L9. Run only the local static check. Return evidence, gaps, risks and a verdict for the baseline. Keep the checkout read-only. No changes, separate provider probes, installs, GitHub actions or deployment.

If either commit differs between reports, reconcile the revisions and repeat the affected checks. This initial comparison is read-only. Every proposed code fix gets its own writer and detached review worktrees.

## 4. First private issue checklist

**Title** — Establish the Linux 0.24.0 baseline and record unverified workflows

Use only disposable profiles and synthetic research. For every ID give a responsible person, exact command or observation, result and remaining risks. A source inspection alone cannot establish runtime behavior.

- [ ] **L1** Verify the source tag, current commit, archive SHA-256, launcher and manifest. Confirm the initial import preserves all 438 files.
- [ ] **L2** Record Linux, Python and test environment versions. Run static checks, lint, formatting, type checks and Linux tests. List all failures, skips and deselections.
- [ ] **L3** Verify the Linux build, temporary installation, reinstallation, launcher and study recovery. Confirm the generated plugin matches the editable source.
- [ ] **L4** Check a blank first launch, model selection, stale brief and protocol refusal, study pins, handoff and access boundaries with simulated providers.
- [ ] **L5** Check Single and Hybrid, reviewer independence, failed approvals preserving prior grants, budget limits and cancellation.
- [ ] **L6** Test multiple attachments and a nested folder with 20 distinct documents. Check that one missing item blocks an all-complete claim. Reconcile delegated work after a restart.
- [ ] **L7** Verify memory scope, retained evidence, Trash, Restore, Forget and authorized removal. Rehearse recovery only on disposable data.
- [ ] **L8** Distinguish simulated checks from signed-in use. Record live provider tests as excluded unless separately authorized. Leave Windows and macOS native checks out of scope.
- [ ] **L9** Compare both reports against the same commit. Record unresolved evidence, owners and follow-up issues. Report sensitive concerns privately under [SECURITY.md](../SECURITY.md).

## 5. Owner authorizes testing and decides

The two initial prompts authorize only `python3 -IB tools/release_check.py --static`. For more evidence, the owner can run the tests in [Handoff.md](../Handoff.md) sections 5 and 6 or separately authorize the following assignment in a prepared, isolated test environment.

> Continue the read-only Linux baseline for the same commit. I authorize the isolated synthetic tests and temporary Linux build in Handoff.md sections 5 and 6. Use the existing test environment. No package installation on my account, live provider calls, production access or external writes. Return exact results, exclusions and every unresolved L1–L9 item. Stop if the commit differs or isolation is unavailable.

A missing test remains open. If both reports disagree, check the commands and underlying evidence. Record decisions in the issue and create a separate issue for each needed fix. No merge or release follows automatically.
