# Fix a Linux issue with Codex and Claude Code

Start with [the read-only Linux baseline](linux-acceptance.md). For a fix, use a private repository with an existing `origin/main`. Wahid controls Git and GitHub writes. Opening an issue does not start either CLI. The Linux CI workflow runs on pull requests targeting `main` or a manual dispatch when Actions is enabled.

Use Bash in a development environment with disposable test profiles, no production data and no live provider credentials available to test processes. Worktrees share repository metadata and user permissions. Review what each assistant may receive before using private source. Keep tool approvals on.

## 1. Owner opens an issue

Select **Issues → New issue**. For sensitive reports use [SECURITY.md](../SECURITY.md). Provide a sanitized reproduction, expected and current behavior, affected versions and exclusions. Assign a stable ID to each requirement. Include a negative test, neighboring workflows to preserve and recovery when data is involved.

This example uses issue **27**, Codex writing and Claude Code reviewing. Substitute your actual issue number. To reverse roles, use `writer=claude`, launch `claude` for writing and `codex` for review.

## 2. Owner creates one writer worktree

Keep this owner terminal open. Check the destination locally. If an issue branch or worktree already exists, inspect it before starting another.

```bash
cd /home/wahid/projects/Adaptive_research/arf-dev
git status --short --branch
git remote -v
git worktree list
```

Confirm `origin` is your intended private repository. Change the issue number below. The example creates `arf-dev-work/27-codex` and branch `work/27-codex` from the remote main branch.

```bash
issue=27
writer=codex
root=/home/wahid/projects/Adaptive_research/arf-dev
work="$root-work"
key="$issue-$writer"
branch="work/$key"
writer_dir="$work/$key"
(
  set -euo pipefail
  cd "$root"
  [[ "$issue" =~ ^[1-9][0-9]*$ ]]
  [[ "$writer" = codex || "$writer" = claude ]]
  test "$(git branch --show-current)" = main
  test -z "$(git status --porcelain)"
  git fetch origin
  test -z "$(git branch --list --all "work/$issue-*" "remotes/origin/work/$issue-*")"
  test ! -L "$work"
  mkdir -p "$work"
  test ! -e "$writer_dir"
  test ! -L "$writer_dir"
  git worktree add --no-track -b "$branch" "$writer_dir" origin/main
  git rev-parse origin/main
  printf 'Writer folder %s\n' "$writer_dir"
)
```

Proceed only if the final line printed the writer folder. Copy the base SHA and exact path.

## 3. Owner starts the writer

In another terminal open the printed folder. For the example, run the following.

```bash
cd /home/wahid/projects/Adaptive_research/arf-dev-work/27-codex && codex
```

Replace all bracketed placeholders. Authorize only the tests appropriate for the prepared development environment.

> Read AGENTS.md, Handoff.md, SECURITY.md and .dev/issue-cycle.md. You are the only writer for Linux issue [number], branch [branch], folder [path], base [SHA]. Reproduce the problem with synthetic data. Track every requirement and delegated check, identify neighboring workflows, add a failing regression where possible, then implement the scoped correction. Preserve other platform code. I authorize [tests]. Report each requirement, changed paths, exact tests, failures, skips, risks and recovery steps. Leave changes unstaged. No commits, GitHub writes, dependency installs, live probes or deployment. The sanitized ticket follows. [Paste text.]

If quota runs out, stop the old writer before continuing. Check pending changes and jobs. Transfer exclusive control of the same folder with the original branch, base, changed paths, completed and pending IDs, tests and uncertainties. If both assistants contributed to implementation, arrange a separate independent reviewer.

## 4. Owner inspects and commits

Wait for the writer to stop. In the owner terminal inspect all changed and untracked files. Review any changes to scripts before executing them. Run the focused regression and adjacent tests, then the Linux checks from [Handoff.md](../Handoff.md). Keep missing or failed checks visible.

```bash
cd "$writer_dir"
git status --short --branch
git diff --check
git diff
python3 -IB tools/release_check.py --static
```

Stage only reviewed files using `git add -- path/to/file` with each real path. Include reviewed regression tests and regenerated copies as applicable. Inspect the staged diff and remaining changes.

```bash
git diff --cached --check
git diff --cached
git status --short
```

After accepting the staged scope, commit as owner. Replace the example summary.

```bash
git commit -m "Preserve pending study tasks after restart (#$issue)"
git rev-parse HEAD
```

## 5. Owner creates a detached review worktree

Run this in the same owner terminal. The review snapshot must include the current remote base and the complete candidate.

```bash
(
  set -euo pipefail
  cd "$root"
  git fetch origin
  test "$(git -C "$writer_dir" branch --show-current)" = "$branch"
  test -z "$(git -C "$writer_dir" status --porcelain)"
  base="$(git rev-parse origin/main)"
  head="$(git rev-parse "refs/heads/$branch")"
  test "$head" != "$base"
  git merge-base --is-ancestor "$base" "$head"
  review="$work/review-$key-${head:0:12}"
  git worktree add --detach "$review" "$head"
  printf 'Base %s\nHead %s\nReview folder %s\n' "$base" "$head" "$review"
)
```

If no final review path appeared, inspect the failure. If main has advanced, integrate the changes deliberately in the writer branch, retest and repeat. Preserve pending work.

## 6. Owner starts the independent reviewer

In a fresh terminal change to the exact review folder printed above and run `claude`. Share the sanitized ticket and commit IDs before the writer's conclusions.

> Read AGENTS.md, Handoff.md, SECURITY.md and .dev/issue-cycle.md. Independently review Linux issue [number]. Base [full base SHA], head [full head SHA]. Verify the detached checkout. Derive your own test plan before inspecting the full diff with git diff BASE...HEAD using the supplied IDs. Check affected callers, neighboring workflows, approvals, role boundaries, data preservation, cancellation, recovery and risks to shared code. I authorize [isolated tests]. Leave the checkout unchanged. No commits, remote actions, installations, signed-in probes or deployment. Return both SHAs, evidence by requirement ID and a verdict of ready for owner review, changes required or blocked. The sanitized ticket follows. [Paste text.]

If changes are needed, return findings to the writer. Repeat steps 4–6 for a new head. A changed base or head invalidates the prior verdict. Keep old verdicts as historical evidence.

## 7. Owner publishes only the reviewed change

Check the private destination, Actions permissions and any usage charges. Once the owner accepts the review, run the following in the same owner terminal. Paste the **full** base and head from the review report at the prompts. The script stops if either revision differs.

```bash
(
  set -euo pipefail
  cd "$root"
  read -r -p 'Reviewed base SHA > ' reviewed_base
  read -r -p 'Reviewed head SHA > ' reviewed_head
  git fetch origin
  test "$(git rev-parse origin/main)" = "$reviewed_base"
  test "$(git -C "$writer_dir" branch --show-current)" = "$branch"
  test -z "$(git -C "$writer_dir" status --porcelain)"
  test "$(git rev-parse "refs/heads/$branch")" = "$reviewed_head"
  git push origin "$reviewed_head:refs/heads/$branch"
)
```

In GitHub use **Pull requests → New pull request**. Choose base `main` and the issue branch. Link it with `Refs #27` using the actual number. Supply the checklist, verified commit IDs, review findings, risks and recovery plan. Check the PR base and head again and inspect the actual CI revision and results. A missing check stays unresolved. Two sessions sharing one GitHub account do not count as two GitHub approvals.

Wahid decides to merge, request changes or hold. After a merge, confirm the merged revision and tests before closing the issue. To update local `main`, return to the clean main checkout and run `git fetch origin` followed by `git merge --ff-only origin/main`. Stop on divergence. Deployment and rollback require separate approval and matching backups.

Before cleanup inspect `git worktree list` and each folder's status, including local evidence you want to retain. Use `git worktree remove` with each exact completed worktree path only after the owner confirms integration. Do not force removal.
