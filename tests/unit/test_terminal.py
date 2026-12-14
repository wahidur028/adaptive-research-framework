"""The researcher's commands on a real terminal: the typed code is checked."""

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

ARF = [sys.executable, str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf")]


def _on_terminal(cwd: Path, args: list[str], answer: str | None) -> tuple[int, str]:
    """Run arf on a pseudo-terminal. ``answer`` None types the code that is shown; anything else is typed as is."""
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execv(ARF[0], [*ARF, *args])
    seen, sent, deadline = "", False, time.time() + 30
    while True:
        if not select.select([fd], [], [], 0.5)[0]:
            if time.time() > deadline:  # the program waits for something this helper does not answer
                os.kill(pid, signal.SIGKILL)
                break
            continue
        try:
            chunk = os.read(fd, 4096).decode("utf-8", "replace")
        except OSError:
            break
        if not chunk:
            break
        seen += chunk
        code = re.search(r"type (\d{4}):", seen)
        if code and not sent:
            os.write(fd, ((code.group(1) if answer is None else answer) + "\n").encode())
            sent = True
    _, status = os.waitpid(pid, 0)
    return os.waitstatus_to_exitcode(status), seen


@pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX pseudo-terminal")
def test_confirm_on_a_terminal_shows_the_brief_and_needs_the_right_code(tmp_path: Path) -> None:
    subprocess.run([*ARF, "init", "demo"], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "brief.json").write_text(json.dumps({"goal": "test G against OMP"}), encoding="utf-8")
    subprocess.run([*ARF, "brief", "propose", "brief.json"], cwd=tmp_path, check=True, capture_output=True)

    code, seen = _on_terminal(tmp_path, ["confirm"], answer="0000x")
    assert code == 1 and "did not match" in seen
    status = json.loads(
        subprocess.run(
            [*ARF, "status", "--json"], cwd=tmp_path, capture_output=True, text=True, check=True
        ).stdout
    )
    assert status["brief"]["confirmed"] is False

    code, seen = _on_terminal(tmp_path, ["confirm"], answer=None)
    assert code == 0 and "goal: test G against OMP" in seen and "confirmed" in seen
    status = json.loads(
        subprocess.run(
            [*ARF, "status", "--json"], cwd=tmp_path, capture_output=True, text=True, check=True
        ).stdout
    )
    assert status["brief"]["confirmed"] is True
