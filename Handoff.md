# Adaptive Research Framework · Linux engineering handoff

**Maintainer** Wahid · **Developer team** Codex and Claude Code · **Starting point** ARF 0.24.0

Use [the first Linux issue and onboarding prompts](.dev/linux-acceptance.md) before starting changes. Follow [the issue workflow](.dev/issue-cycle.md) for each fix. Read [the developer agreement](AGENTS.md) and [private reporting instructions](SECURITY.md) first.

## 1. What was imported

The supplied `arf-0.24.0-linux-rf.tar.gz` contains the Linux release source. Its SHA-256 was `e5cacbe822e720493d34f5db4436bb399931876e1511d98ac54b2b2695123092`. Its 437 listed files plus `PACKAGE-MANIFEST.json` form the 438-file source baseline. The setup creates new local Git history. The original development commits and the identity of the running server build cannot be inferred from this archive.

| Location under `/home/wahid/projects/Adaptive_research` | Purpose |
| --- | --- |
| `arf-dev/` | Main Git checkout. The first commit holds the source and the local `v0.24.0` tag. The second adds development instructions, templates and Linux CI. |
| `arf-dev-work/` | Separate worktrees for issue writers and detached reviews. |
| `ARF-Team/` | Setup material. Maintain the active team instructions inside `arf-dev/` after import. |
| `downloads/` | Original input archives. Keep them separate from Git. |
| `backups/` and `releases/` | Space for owner-managed backups and approved builds. Creating folders alone provides no backup or release. |

Leave the installed application and real research data untouched. The study-specific `.arf/continuity/handoff.md` is private. This repository handoff describes developer work. Never include private studies, saved permissions, provider configurations, raw traces or credentials in the repository.

**Scope is Linux only.** The original shared source includes Windows and macOS support. Preserve it and flag any likely side effects. Native checks and releases for those systems are out of scope. A Linux result cannot certify another platform.

## 2. How the team works

Wahid selects the issue, scope and authorized test environment. He starts the CLI sessions, reviews evidence, controls Git and GitHub writes and decides whether to merge or release. One writer owns a change, usually Codex. The other assistant independently reviews the exact candidate in a fresh session. Worktrees separate files and share Git metadata and user permissions. Use a dedicated development environment without access to production for tests.

The development team is separate from the models assigned inside an ARF study. Opening a GitHub issue does not launch either CLI. The Linux test workflow is `.github/workflows/arf-linux-suite.yml`. Its test results and the human merge decision are separate. Give the assistants only a sanitized ticket. Each delegated check retains its original requirement ID.

At the start of each assignment, confirm the expected folder, branch and revision.

```bash
pwd
git status --short --branch
git rev-parse HEAD
git worktree list
git log -1 --oneline
python3 --version
```

On a fresh import, `git diff --stat v0.24.0 HEAD` should show only developer files. Later commits may contain application changes. Keep the original tag fixed. If an installed version is relevant, Wahid can report it separately from the browser's **Local workspace** label and check for an old shell alias with `type -a arf`.

## 3. Where to work

Paths in the middle rows are relative to `src/arf_kernel/`.

| Responsibility | Starting points |
| --- | --- |
| Version, dependencies and release notes | `pyproject.toml`, `src/arf_kernel/__init__.py`, `plugin/.claude-plugin/plugin.json`, `README.md`, `CHANGELOG.md` |
| CLI, state and permissions | `cli.py`, `kernel.py`, `store.py`, `guard.py`, `permissions.py` |
| Browser and settings | `web.py`, `static/app.js` |
| Study history, context and obligations | `retention.py`, `continuity.py`, `checklist.py`, `tasks.py`, `attachments.py`, `memory.py`, `retrieval.py` |
| Providers and sessions | `assistants.py`, `sessions.py`, `codex_host.py`, `codex_rpc.py`, `codex_session.py`, `local_models.py` |
| Routing and peer review | `routing_service.py`, `routing_providers.py`, `routing_evidence.py`, `routing/`, `panel.py` |
| Research teams at repository root | `plugin/agents/`, `plugin/skills/`, `plugin/hooks/` |
| Linux installation and packaging at repository root | `install-linux.sh`, `install.sh`, `install.py`, `tools/package_release.py` |
| Checks at repository root | `tools/release_check.py`, `tools/desktop_smoke.py`, `tests/unit/`, `tests/browser/` |

Edit the kernel under `src/arf_kernel/`. In a writer checkout, confirm there are no unexpected local changes in the generated copy before running `python3 -B tools/build_plugin.py`. It replaces `plugin/lib/arf_kernel/` and writes templates. Inspect the entire diff and run `python3 -IB tools/check_local_skills.py`. Update the skill catalog only for an intentional, reviewed change. The packager creates a fresh manifest for each archive. Keep the original inventory available at the baseline tag.

## 4. Workflows a local correction must preserve

1. **Research decisions.** Authorize only the exact brief that the human previewed. Reject stale confirmation tokens, changed protocols and changed evidence. The model cannot consent for the researcher. Keep role checks and the independent review chain.
2. **Task coverage.** Track requirements globally, per team and per subagent. For 20 documents, identify each document, the pages required, the real retrieval evidence and verification status. A missing document blocks a claim that all 20 were checked. Document access cannot prove comprehension. Apply the same standard to all tasks.
3. **Study continuity.** Settings supplies defaults for new studies. Existing studies keep their own pins. Next describes the intended assistant. Last reported reflects an actual response. Finish or stop a turn, review the handoff and explicitly confirm before transferring content.
4. **Memory.** Preserve study scoping, permissions, verification status, uncertainty and conflicting evidence. Crossing project boundaries requires authorization. Maintain the distinction between an uploaded source, a working note and a verified finding.
5. **Provider selection.** A fresh install leaves the model blank. Preserve Claude Code, Codex, Ollama and vLLM. A failed save must retain the last working choice. Chat only and Research tools have different privileges. Keep local connections on the approved loopback endpoint.
6. **Hybrid.** Preserve Single model. The primary, specialists and independent verification roles require eligible, explicitly approved identities. Keep verifier independence, disagreement handling, model fallback consent and resource limits. Do not silently re-run work when an interrupted action has an uncertain outcome.
7. **Claude and Codex.** Keep model identity, session, isolated worker and diagnostic receipt validation. A matching Claude UI notice can occur before initialization. A native invocation of the synthetic diagnostic operation must stay blocked. Preserve the Codex `arf` tool namespace. Keep the prior grants when a new approval fails. Do not bypass a rejection by editing `routing-providers.json`.
8. **History and storage.** Keep Chat clear, Trash, Restore, Forget and permanent deletion distinct. Permanent recursive deletion remains disabled on Windows in this candidate. Check study ownership and fresh confirmation before any supported destructive action. Protect real files from link, junction and cross-directory mistakes.
9. **Linux.** Keep the shell launcher, desktop entry, upgrades, UTF-8 paths, owner-only permissions and cancellation working. Keep the browser workspace monochrome and local. Document potential effects on other platforms without removing their code.
10. **Jobs and research records.** A rejected job must not reserve a budget. Preserve evidence identities, experiment freezes and researcher approvals. Check independently running jobs before a restart. A changed application cannot change the interpretation of prior study records silently.

## 5. Linux checks

Run tests only in a prepared, disposable Linux environment with synthetic data. Python 3.11 or newer runs the application. The CI reference uses Python 3.12. Review `.dev/requirements-ci.txt` and the Linux workflow for the exact dependencies and environment. Full coverage needs Node, Chrome or Chromium, Poppler and Python test packages. Keep virtual environments and test outputs outside the repository.

For a clean checkout, these two checks use the Python standard library. The second builds the Linux package, verifies its contents, installs twice in temporary profiles and exercises local HTTP, Hybrid and study history with a simulated model. It needs permission to bind loopback ports.

```bash
python3 -IB tools/release_check.py --static
python3 -IB tools/desktop_smoke.py
```

Run the issue-specific regression and nearby tests in addition to the Linux suite. From the repository root in Bash with the approved test environment active, use the following. Inspect each command's outcome. A stopped run leaves later checks untested.

```bash
(
  set -euo pipefail
  tmp="$(mktemp -d)"
  export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 MLFLOW_DISABLE_TELEMETRY=true
  export MYPY_CACHE_DIR="$tmp/mypy" RUFF_CACHE_DIR="$tmp/ruff"
  export ARF_HOME="$tmp/home" ARF_STUDIES="$tmp/studies" ARF_LIBRARIES="$tmp/libraries.json"
  printf '%s\n' '{"libraries":[]}' > "$ARF_LIBRARIES"
  browser="$(command -v google-chrome || command -v chromium || command -v chromium-browser)"
  export CHROME="$browser" CHROMIUM="$browser"
  PYTHONPATH="$(python3 -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
  export PYTHONPATH
  python3 -m ruff check .
  python3 -m ruff format --check .
  python3 -m mypy src tests
  python3 -m pytest -ra -p no:cacheprovider \
    --deselect=tests/unit/test_sessions.py::test_with_the_real_program_the_first_step_tells_the_truth
)
```

The deselected test uses a real Claude session. Record it as excluded. Obtain separate consent for any provider call, including a synthetic probe, and state the possible usage cost. Record missing dependencies, unexpected skips, failures and any checks you could not run. A past test count cannot certify today's commit.

## 6. Build a private Linux candidate

Use a clean, reviewed revision in a disposable environment. The packager scans its source folders, so build from a clean export to exclude untracked files. Review `git status` first. The following Bash commands create a temporary candidate and leave it available for inspection.

```bash
(
  set -euo pipefail
  test "$(uname -s)" = Linux
  test -z "$(git status --porcelain)"
  git rev-parse HEAD
  candidate="$(mktemp -d)"
  mkdir "$candidate/source"
  git archive HEAD | tar -xf - -C "$candidate/source"
  cd "$candidate/source"
  python3 -IB tools/release_check.py --static
  python3 -B tools/package_release.py "$candidate/out" --target linux
  sha256sum "$candidate"/out/*.tar.gz
  python3 -IB tools/desktop_smoke.py "$candidate"/out/*.tar.gz
  printf 'Tested Linux candidate in %s\n' "$candidate/out"
)
```

The packager names the file `arf-0.24.0-linux.tar.gz` at the original version. Compare the manifest and file modes as well as the archive digest. A changed compressed digest needs investigation even when contents match. A new release requires its own version, metadata, changelog, generated plugin, checksums, review and recovery evidence. Never overwrite a published version. Deployment requires a separate owner decision.

## 7. Checkpoint for every issue

Record the following in the private issue or a sanitized handoff. Never store API keys, raw session IDs, cookies, private source data or private data paths.

| Item | Value to supply |
| --- | --- |
| Issue and scope | ID, exclusions, affected users, owner |
| Baseline | OS, Python, application version, base commit and writer branch |
| Obligations | ID, owner, required check, evidence, status and blockers for each child |
| Patch | Changed files, generated files, compatibility, storage effects |
| Test record | Exact commands, results, failures, skips, unverified scenarios |
| Review | Base and head, findings, verdict, unresolved risks |
| Recovery | Known safe backup, steps tested, remaining assumptions |
| Next action | Current task, successor and approvals still needed |

If a quota expires, stop the old writer before a successor starts. Inspect the diff, checkpoint, outstanding jobs and test outputs. Continue in one owned worktree. Any new commit invalidates the prior review. Wahid decides what can merge or ship.
