"""Ease of use (owner request of 30 Nov 2026): one install step, one word to type, plain choices by number.

Written before the code. The installer is run against a stand-in for the `claude` program, so these
tests show what the installer asks Claude Code to do. They do not show that Claude Code did it.
"""

import json
import os
import pty
import re
import select
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from test_guard import _bash
from test_kernel import BRIEF, _through

from arf_kernel import home
from arf_kernel.kernel import Kernel

ROOT = Path(__file__).resolve().parents[2]
ARF = [sys.executable, str(ROOT / "plugin" / "bin" / "arf")]
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX terminal and shell")


def _dialogue(
    cwd: Path, steps: list[tuple[str, str]], args: tuple[str, ...] = (), env: dict[str, str] | None = None
) -> tuple[int, str]:
    """Run arf on a pseudo-terminal. Each step waits for its pattern in the new output, then types its reply.

    The reply CODE types the four-digit code that the step's pattern captured.
    """
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execve(ARF[0], [*ARF, *args], {**os.environ, **(env or {})})
    seen, mark, todo, deadline = "", 0, list(steps), time.time() + 30
    while time.time() < deadline:
        if not select.select([fd], [], [], 0.5)[0]:
            continue
        try:
            chunk = os.read(fd, 4096).decode("utf-8", "replace")
        except OSError:
            break
        if not chunk:
            break
        seen += chunk
        while todo:
            found = re.search(todo[0][0], seen[mark:], re.S)
            if not found:
                break
            reply = found.group(1) if todo[0][1] == "CODE" else todo[0][1]
            mark += found.end()
            os.write(fd, (reply + "\n").encode())
            todo.pop(0)
    if (
        todo or time.time() >= deadline
    ):  # the program still waits for an answer: stop it, do not hang the test run
        os.kill(pid, signal.SIGKILL)
    _, status = os.waitpid(pid, 0)
    assert not todo, f"the dialogue stopped before: {todo[0][0]!r}\n{seen}"
    return os.waitstatus_to_exitcode(status), seen


def _proposed(tmp_path: Path) -> Kernel:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", BRIEF)
    return k


# ---- the menu: `arf` with nothing after it -------------------------------------------------------


def test_the_menu_lets_the_researcher_say_yes_to_the_plan_by_number(tmp_path: Path) -> None:
    _proposed(tmp_path)
    code, seen = _dialogue(
        tmp_path,
        [(r"1\s+Say yes to the plan.*Number: ", "1"), (r"type (\d{4}): ", "CODE"), (r"Number: ", "0")],
    )
    assert (
        code == 0
        and "Step 1 of 8" in seen
        and "Waiting for you" in seen
        and "Brief version 1 confirmed" in seen
    )
    assert Kernel.open(tmp_path).state().brief_confirmed


def test_the_menu_survives_a_wrong_number_a_wrong_code_and_an_empty_line(tmp_path: Path) -> None:
    _proposed(tmp_path)
    steps = [
        (r"Number: ", "77"),
        (r"Number: ", ""),
        (r"Number: ", "abc"),
        (r"Number: ", "1"),
        (r"type (\d{4}): ", "nope"),
        (r"Number: ", "0"),
    ]
    code, seen = _dialogue(tmp_path, steps)
    assert code == 0 and "did not match" in seen and not Kernel.open(tmp_path).state().brief_confirmed


def test_the_menu_decides_a_change_and_shows_the_impact_first(tmp_path: Path) -> None:
    k = _through(tmp_path, 1)
    change = k.change_request("research-lead", "brief", "Add a noisy case at 10 dB")
    k.change_impact("research-lead", change, "about 8 more gpu-hours")
    steps = [
        (r"1\s+Decide on change C1.*Number: ", "1"),
        (r"1\s+Yes.*2\s+No.*Number: ", "2"),
        (r"type (\d{4}): ", "CODE"),
        (r"Number: ", "0"),
    ]
    code, seen = _dialogue(tmp_path, steps)
    assert code == 0 and seen.index("about 8 more gpu-hours") < seen.index("type ")
    assert Kernel.open(tmp_path).state().changes[change]["status"] == "dropped"


def test_the_menu_sets_a_budget_pauses_and_gives_an_instruction(tmp_path: Path) -> None:
    _through(tmp_path, 1)
    steps = [
        (r"(\d+)\s+Set the budget", "CODE"), (r"How much can the team use\?.*: ", "25"), (r"What do you count\?.*: ", "hours"), (r"type (\d{4}): ", "CODE"),
        (r"(\d+)\s+Tell the team something", "CODE"), (r"What should the team know\?.*: ", "use 500 trials"), (r"type (\d{4}): ", "CODE"),
        (r"(\d+)\s+Pause the work", "CODE"), (r"type (\d{4}): ", "CODE"),
        (r"(\d+)\s+Start the work again", "CODE"), (r"type (\d{4}): ", "CODE"),
        (r"Number: ", "0"),
    ]  # fmt: skip
    code, _ = _dialogue(tmp_path, steps)
    s = Kernel.open(tmp_path).state()
    assert code == 0 and (s.budget_limit, s.budget_unit, s.instructions, s.paused) == (
        25,
        "hours",
        ["use 500 trials"],
        False,
    )


def test_the_menu_stops_a_study_with_an_honest_outcome(tmp_path: Path) -> None:
    _through(tmp_path, 1)
    steps = [
        (r"(\d+)\s+Stop the study for good", "CODE"),
        (r"Number: ", "1"),
        (r"Why\?.*: ", "no claim survived"),
        (r"type (\d{4}): ", "CODE"),
        (r"Number: ", "0"),
    ]
    code, seen = _dialogue(tmp_path, steps)
    s = Kernel.open(tmp_path).state()
    assert code == 0 and s.closed == "STOPPED_INCONCLUSIVE" and "Open the study again" in seen


def test_without_a_terminal_the_menu_explains_itself_and_changes_nothing(tmp_path: Path) -> None:
    _proposed(tmp_path)
    out = subprocess.run(ARF, cwd=tmp_path, input="1\n", capture_output=True, text=True, check=False)
    assert out.returncode == 1 and "your own terminal" in out.stderr
    assert not Kernel.open(tmp_path).state().brief_confirmed


# ---- no need to find the folder: arf remembers the studies ------------------------------------------


def test_arf_remembers_studies_and_offers_them_from_any_folder(tmp_path: Path) -> None:
    one, two, elsewhere = tmp_path / "one", tmp_path / "two", tmp_path / "elsewhere"
    for folder in (one, two, elsewhere):
        folder.mkdir()
    subprocess.run([*ARF, "init", "first study"], cwd=one, check=True, capture_output=True)
    subprocess.run([*ARF, "init", "second study"], cwd=two, check=True, capture_output=True)
    assert [p.name for p in home.known()] == ["one", "two"]
    code, seen = _dialogue(
        elsewhere,
        [(r"1\s+first study.*2\s+second study.*Number: ", "2"), (r"Your study: second study.*Number: ", "0")],
    )
    assert code == 0
    (two / ".arf" / "record.db").unlink()  # a study folder that was deleted is forgotten, not an error
    assert [p.name for p in home.known()] == ["one"]


def test_with_no_study_the_menu_offers_to_start_one_or_to_open_the_page(tmp_path: Path) -> None:
    code, seen = _dialogue(
        tmp_path, [(r"1\s+Start a new study.*2\s+Open the page in my browser.*Number: ", "0")]
    )
    assert code == 0 and "no study yet" in seen.lower()


def test_the_menu_starts_a_new_study_in_its_own_folder_and_opens_claude_code_there(tmp_path: Path) -> None:
    tools, studies = tmp_path / "tools", tmp_path / "studies"
    tools.mkdir()
    (tools / "claude").write_text(f'#!/bin/sh\npwd > "{tmp_path}/opened-in"\n', encoding="utf-8")
    (tools / "claude").chmod(0o755)
    env = {"PATH": f"{tools}:{os.environ['PATH']}", "ARF_STUDIES": str(studies)}
    steps = [(r"(\d+)\s+Start a new study", "CODE"), (r"name.*: ", "RAG or fine-tuning?")]
    code, seen = _dialogue(tmp_path, steps, env=env)
    folder = studies / "rag-or-fine-tuning"
    assert code == 0 and folder.is_dir() and "/arf:research" in seen
    assert Path((tmp_path / "opened-in").read_text(encoding="utf-8").strip()).resolve() == folder.resolve()


def test_starting_a_study_without_claude_code_says_what_to_do(tmp_path: Path) -> None:
    env = {"PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin", "ARF_STUDIES": str(tmp_path / "studies")}
    code, seen = _dialogue(
        tmp_path, [(r"(\d+)\s+Start a new study", "CODE"), (r"name.*: ", "My study")], env=env
    )
    assert code == 0 and "Claude Code" in seen and (tmp_path / "studies" / "my-study").is_dir()


# ---- the guard: an agent may not drive the menu through a pretend terminal -----------------------------


@pytest.mark.parametrize(
    "command",
    [
        "script -qc arf /dev/null",
        "printf '1\\n' | unbuffer -p arf",
        "expect -c 'spawn arf'",
        "tmux new -d arf",
    ],
)
def test_arf_inside_a_terminal_emulator_is_refused(tmp_path: Path, command: str) -> None:
    _through(tmp_path, 0)
    assert _bash(tmp_path, command) == "deny"
    assert _bash(tmp_path, "arf status") == "allow" and _bash(tmp_path, "python3 script.py") == "allow"


# ---- one install step -------------------------------------------------------------------------------


def _install(
    tmp_path: Path, *args: str, with_claude: bool = True
) -> tuple[subprocess.CompletedProcess[str], Path, Path]:
    fake_home, tools = tmp_path / "home", tmp_path / "tools"
    fake_home.mkdir(exist_ok=True)
    tools.mkdir(exist_ok=True)
    log = tmp_path / "claude.log"
    if with_claude:
        (tools / "claude").write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n', encoding="utf-8")
        (tools / "claude").chmod(0o755)
    env = {
        "HOME": str(fake_home),
        "PATH": f"{tools}:{Path(sys.executable).parent}:/usr/bin:/bin",
        "SHELL": "/bin/bash",
        "ARF_NO_PACK": "1",
    }
    out = subprocess.run(
        ["sh", str(ROOT / "install.sh"), *args],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return out, fake_home, log


def test_the_installer_puts_everything_in_place_and_can_run_twice(tmp_path: Path) -> None:
    for _ in range(2):
        out, fake_home, log = _install(tmp_path)
        assert out.returncode == 0, out.stdout + out.stderr
    app = fake_home / ".adaptive-research-framework" / "app"
    assert (app / "plugin" / "bin" / "arf").is_file() and (
        app / ".claude-plugin" / "marketplace.json"
    ).is_file()
    asked = log.read_text(encoding="utf-8").splitlines()
    assert asked[-2:] == [f"plugin marketplace add {app}", "plugin install arf@arf-tools"]
    word = fake_home / ".local" / "bin" / "arf"
    env = {"HOME": str(fake_home), "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin"}
    ran = subprocess.run(
        [str(word), "exposure", "template"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0 and json.loads(ran.stdout)["dimensions"]
    profile = (fake_home / ".bashrc").read_text(encoding="utf-8")
    assert profile.count(".local/bin") == 1  # added once, although the installer ran twice
    assert "Everything happens on that page" in out.stdout and "arf app" in out.stdout
    assert "/arf:research" not in out.stdout  # the installer does not send the person to Claude Code any more
    assert "starting" not in out.stdout  # with no terminal, the installer does not start the page
    if sys.platform == "darwin":
        launcher = (fake_home / "Applications/Research Framework.command").read_text(encoding="utf-8")
        assert str(word) in launcher and " app" in launcher
    else:
        launcher = (fake_home / ".local" / "share" / "applications" / "research-framework.desktop").read_text(
            encoding="utf-8"
        )
        assert f"Exec={word} app" in launcher and "Terminal=true" in launcher


def test_the_installer_handles_missing_assistants(tmp_path: Path) -> None:
    out, fake_home, _ = _install(tmp_path, with_claude=False)
    assert out.returncode == 0, out.stdout + out.stderr
    assert (fake_home / ".local/bin/arf").is_file()
    assert not (fake_home / ".adaptive-research-framework/hosts/codex").exists()
    if sys.platform == "linux":
        assert "Set up Codex" in out.stdout


def test_the_installer_can_remove_what_it_installed(tmp_path: Path) -> None:
    _install(tmp_path)
    out, fake_home, log = _install(tmp_path, "--remove")
    assert out.returncode == 0
    assert not (fake_home / ".local" / "bin" / "arf").exists()
    assert not (fake_home / ".adaptive-research-framework" / "app").exists()
    assert not (fake_home / ".local" / "share" / "applications" / "research-framework.desktop").exists()
    assert log.read_text(encoding="utf-8").splitlines()[-1] == "plugin marketplace remove arf-tools"


def test_the_marketplace_file_names_the_plugin_as_its_own_manifest_does() -> None:
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert market["name"] == "arf-tools" and market["owner"]["name"]
    assert market["plugins"] == [
        {"name": manifest["name"], "source": "./plugin", "description": manifest["description"]}
    ]
