# ARF 0.24.0 · Desktop installation and first study

**Windows and macOS are pilot builds.** The shared application has been exercised on Linux. Native Windows and Mac results are pending. Use a disposable study before entrusting either build with research. Each download includes the Python source, a launcher and a local browser workspace. No compiled installer, Windows signature, Apple signature or notarization is included.

## Choose one package

| Computer | Download | Where to run the commands |
| --- | --- | --- |
| Windows, native x64 pilot | `arf-0.24.0-windows-rf.zip` | PowerShell |
| Mac, Apple silicon or Intel pilot | `arf-0.24.0-macos-rf.zip` | Terminal |
| Linux | `arf-0.24.0-linux-rf.tar.gz` | Terminal |

Install [Python](https://www.python.org/downloads/) 3.11 or newer for your operating system. **Prefer Python 3.13 or later on Windows** for its support for private directory creation. Use an ordinary user account with a private local folder, ideally NTFS on Windows or APFS on macOS. The study uses SQLite, file locks and hard links. Avoid shared, synchronized or network folders, including redirected OneDrive paths, junctions and exFAT drives.

Do not upload your research, ARF home or provider credentials to GitHub. Install per computer and per user. Each workspace listens on that machine's loopback interface. Opening ARF on a second machine starts a separate workspace. There is no automatic server sync or cross-computer migration.

### Before upgrading

1. Stop or finish assistant turns. Inspect independent jobs, which can outlive the page. Close the old app with Ctrl+C in its original terminal when safe.
2. Back up the entire application data directory, all study folders including hidden `.arf` records and any external data while writers are stopped. Defaults are `.adaptive-research-framework` and `research-studies` under your user folder. Check `ARF_HOME`, `ARF_STUDIES` and Settings for custom locations.
3. Keep the old download. Verify the expected SHA-256 from a trusted copy of the supplied checksums. A checksum can detect changed bytes. It cannot authenticate a sender on its own.
4. Extract into a new folder. Keep all files together, including the hidden plugin metadata. Use the same account to upgrade. Do not reset the old installation.

## Windows

1. In Downloads, right-click the ZIP and select **Extract All**. Open the folder containing `Install-ARF.cmd` and `PLATFORM.md`. Click File Explorer’s address bar, type `powershell` and press Enter.
2. Run the check. Only continue if `ready_to_install` is true. Missing provider paths are expected on a fresh computer.

```powershell
.\Install-ARF.cmd --check
```

3. Run the installer. Alternatively, double-click `Install-ARF.cmd` after checking the package. Keep the console open while you work.

```powershell
.\Install-ARF.cmd
```

4. Reopen using **Research Framework** from Start if available, or double-click `Research Framework.cmd` in your ARF home. The PowerShell command for the default location is

```powershell
& "$HOME\.adaptive-research-framework\arf.cmd" app
```

For a custom `ARF_HOME`, use the exact command printed by the installer. Windows stores versioned app copies under `versions` and updates the user launcher. It leaves earlier versions available. The app does not require a system-wide PATH change. If the Python launcher is missing or points to an old release, check `py -3 --version` or `python --version` and reopen PowerShell after installing Python.

**Only for Claude Code in Single model mode.** Install native [Claude Code](https://code.claude.com/docs/en/setup) and [Git for Windows](https://git-scm.com/download/win) with Git Bash, then sign in to Claude Code. From the extracted folder, close ARF first and run

```powershell
.\Install-ARF.cmd --check --register
.\Install-ARF.cmd --register
```

This registers `arf@arf-tools` with Claude Code. Repeat for a new ARF version. On a registration conflict, inspect `claude plugin list` and the existing `arf-tools` marketplace with the owner before changing anything. ARF checks that the plugin is enabled for this version. A visible model list alone cannot establish that the guard is active.

## macOS

1. Expand the ZIP in Finder. Open Terminal, type `cd ` with a space, drag the folder containing `Install-ARF.command` into Terminal, and press Return.
2. Run the first command and confirm `ready_to_install` is true. Then run the second command.

```sh
sh ./Install-ARF.command --check
sh ./Install-ARF.command
```

3. Keep Terminal open. Reopen the app from your user folder under `Applications/Research Framework.command` or use

```sh
"$HOME/.local/bin/arf" app
```

If macOS blocks an untrusted download, stop and verify its provenance with the maintainer. Do not disable operating system protections. The launcher searches the common Homebrew and python.org locations. If the check reports an old Python, review `command -v python3` and `python3 --version`. Use a permanent Python installation because the app saves the interpreter path.

macOS and Linux register the ARF plugin when Claude Code is detected. To skip registration for a Codex or local-only install, add `--no-register`. To enable Claude later, rerun the normal installation with Claude Code installed and signed in. Adding `--no-page` on any platform installs without opening the browser.

## Linux

From the directory containing the verified archive run

```sh
tar -xzf arf-0.24.0-linux-rf.tar.gz
cd arf-0.24.0
sh ./install-linux.sh --check
```

If the check passes, run `sh ./install-linux.sh`. To open again, use `"$HOME/.local/bin/arf" app`. This full path also avoids an old shell alias. Use `type -a arf` to identify a stale command.

## First launch and assistant choice

A fresh profile opens **Settings**. No model or subscription is selected. Existing preferences, study pins or an explicitly set `ARF_DEFAULT_ASSISTANT` can affect what appears after an upgrade. The installer checks prerequisites. It does not verify your account, every file permission or model capability.

| Selection | What to do |
| --- | --- |
| Codex | Install and sign in to the [Codex CLI](https://developers.openai.com/codex/cli/) separately on Windows or macOS. Reopen ARF and refresh models. Automatic **Set up Codex** is limited to supported Linux hosts. |
| Claude Code | Use the installed and signed-in CLI. For Single model, register the plugin and verify the guard. Read the Windows instructions above. |
| Ollama | Install [Ollama](https://ollama.com/download) separately, start it and load a generation model. ARF connects to `127.0.0.1:11434` by default. Start with **Chat only** if tool capability is uncertain. |
| vLLM | Use an existing compatible local server, normally at `127.0.0.1:8000`. Its platform and hardware support are separate. The ZIP does not install a model server or make vLLM available on every OS. |

1. Choose **Settings → Research assistant and model**, select the provider and refresh its model list. On Windows ARF uses native `codex.exe` or `claude.exe`. Batch wrappers alone are insufficient. Keep the provider executable on the user PATH.
2. Choose a model. **Chat only** can discuss approved excerpts. **Research tools** requires a successful tool exchange. An embedding model cannot serve as the research assistant. Click **Save assistant and model**. A failed save leaves the old default in place.
3. Use **Check my setup**. The live test and model approval tests can consume provider quota. Authorize them only for the intended account. Never share a login URL, cookie or raw provider log.
4. Start with **Single model** and a disposable study. Add a text file with **Files**, then a small folder with **Folder**. Ask the lead to list the obligations. Check tasks, files and evidence before confirming a decision. Close and reopen the app and check that the same study appears.
5. Settings applies to new studies. To change an existing study, finish the current turn, use **Next**, review the handoff, then confirm. **Last reported** reflects a previous successful model response until the next valid response.
6. For **Hybrid**, use **Configure model assignment → Approved models**. Discover and test every participating model, including the primary. Assign a specialist and an independent verifier distinct from all production models. Confirm provider access separately for each study. Unverified sessions and missing tool receipts remain on hold. Read `docs/MODEL_ASSIGNMENT.md`.

## Differences and recovery

- **Windows permission hold.** Check the ARF home, `routing-providers.json` if present and the Windows temporary directory under **Properties → Security**. Hybrid requires an owner-controlled private local folder. Broad inherited access, links or an unsupported access list can block Hybrid. Keep existing approvals intact. Use a private profile or ask the administrator to review the exact directory. Never grant Everyone access, disable checks or create an empty provider file.
- **Mac or Linux permission hold.** Inspect the owner and mode of the ARF folder and existing approvals file. The usual private values are `0700` and `0600` respectively. Avoid changing ownership or permissions recursively.
- **Windows jobs.** Approved runs require `--argv` with a JSON array of literal arguments to a native executable. ARF rejects shell strings and batch scripts before reserving the job. Existing POSIX jobs keep their original execution rules. Do not assume a Linux command will run on another operating system.
- **PDF and reports.** Text extraction may need `pdfinfo` and `pdftotext` on PATH. If automatic PDF export cannot find a supported browser, use **Open PDF preview → Save as PDF**. Check that every requested file and page has evidence. Imported files alone do not prove review.
- **Study removal.** Use **Delete study** to move it to Trash. **Restore** returns it. **Forget and keep files** leaves the folder on disk. Permanent removal through ARF is unavailable on Windows because the protected recursive deletion operation is unavailable. Other platforms also require an eligible, managed study and a fresh confirmation.
- **No browser.** Reopen from a normal interactive terminal. Keep the console open. Use the one-time local address printed there privately. The Linux reconnect shortcut is separate from the Windows and Mac launchers.
- **Failed upgrade.** Stop further writes. Preserve the failed installation and the backup. Restore the matching previous program, settings and studies together in an isolated profile, verify model selections and unresolved work, then decide whether to resume. Reinstalling code alone does not restore data.

## Maintainer acceptance check

From the extracted package run `py -3 -IB tools/desktop_smoke.py` on Windows or `python3 -IB tools/desktop_smoke.py` on macOS or Linux. This builds a local archive, checks the inventory, installs twice into a disposable profile, and uses a simulated model over loopback. It does not sign in, send study material to a provider or approve a real account. A successful result prints both install and reinstall passes.

Before wider distribution, record native OS, CPU, Python, browser and CLI versions. Check real interactive launch and reopening, sign-in, a guard refusal, approved and rejected tools, study switches, attachments with spaces and Unicode, a pending task across restart and recovery. Check the intended accounts only with the owner's authorization. Verify upgrade and rollback on copies. Keep known failures and untested combinations explicit. Native release approval is a separate decision.

Technical references include [Python directory creation](https://docs.python.org/3/library/os.html#os.mkdir), [protected directory deletion](https://docs.python.org/3/library/shutil.html#shutil.rmtree.avoids_symlink_attacks) and [Windows access control](https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-getnamedsecurityinfow).
