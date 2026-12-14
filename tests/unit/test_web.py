"""The web page (owner request of 30 Nov 2026): after the install, a page in the browser for setup, test and decisions.

Written before the code. `test_browser.py` drives the same page in a real browser.
"""

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from test_guard import _bash, _hook
from test_kernel import BRIEF, _through

from arf_kernel import __version__, guard, home, web
from arf_kernel.kernel import Kernel

PORT = 8737
HOST = {"Host": f"127.0.0.1:{PORT}"}


def _app(**kw: Any) -> tuple[web.App, dict[str, str]]:
    """An app and the headers of a browser that has opened the page from the terminal."""
    app = web.App(PORT, **kw)
    status, headers, _ = app.handle("GET", f"/login?key={app.login_key()}", HOST, b"")
    assert status == 303
    cookie = headers["Set-Cookie"].split(";")[0]
    return app, {
        **HOST,
        "Cookie": cookie,
        "Origin": f"http://127.0.0.1:{PORT}",
        "Content-Type": "application/json",
    }


def _get(app: web.App, session: dict[str, str], target: str) -> Any:
    status, _, body = app.handle("GET", target, session, b"")
    assert status == 200, body
    return json.loads(body)


def _post(app: web.App, session: dict[str, str], target: str, data: dict[str, Any], expect: int = 200) -> Any:
    status, _, body = app.handle("POST", target, session, json.dumps(data).encode())
    assert status == expect, body
    return json.loads(body)


def _study(tmp_path: Path, stage: int | None = None) -> Kernel:
    if stage is None:
        k = Kernel.create(tmp_path, "demo")
        k.brief_propose("research-lead", BRIEF)
    else:
        k = _through(tmp_path, stage)
    home.remember(tmp_path)
    return k


# ---- who may talk to the page ---------------------------------------------------------------------


def test_the_page_shell_holds_no_study_data_and_forbids_inline_scripts(tmp_path: Path) -> None:
    _study(tmp_path)
    app = web.App(PORT)
    status, headers, body = app.handle("GET", "/", HOST, b"")
    assert status == 200 and b"demo" not in body and b"<script>" not in body
    assert (
        "script-src 'self'" in headers["Content-Security-Policy"]
        and "default-src 'none'" in headers["Content-Security-Policy"]
    )
    for name in ("app.js", "app.css"):
        assert app.handle("GET", f"/{name}", HOST, b"")[0] == 200
    script = (Path(web.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    assert "innerHTML" not in script and "document.write" not in script and "eval(" not in script


def test_without_the_session_nothing_is_told_and_nothing_is_decided(tmp_path: Path) -> None:
    _study(tmp_path)
    app, session = _app()
    stranger = {**HOST, "Origin": session["Origin"], "Content-Type": "application/json"}
    assert app.handle("GET", "/api/overview", stranger, b"")[0] == 401
    body = json.dumps({"path": str(tmp_path), "action": "confirm", "fields": {}}).encode()
    assert app.handle("POST", "/api/preview", stranger, body)[0] == 401
    assert app.handle("POST", "/api/preview", {**stranger, "Cookie": "arf_session=guess"}, body)[0] == 401
    assert not Kernel.open(tmp_path).state().brief_confirmed


def test_a_login_key_works_once_and_a_wrong_one_never(tmp_path: Path) -> None:
    app = web.App(PORT)
    key = app.login_key()
    assert app.handle("GET", "/login?key=wrong", HOST, b"")[0] == 403
    assert app.handle("GET", f"/login?key={key}", HOST, b"")[0] == 303
    status, headers, body = app.handle("GET", f"/login?key={key}", HOST, b"")
    assert status == 403 and "Set-Cookie" not in headers
    assert headers["Content-Type"].startswith("text/html") and b"<title>Research Framework</title>" in body
    assert app.handle("GET", "/api/overview", HOST, b"")[0] == 401


def test_another_site_or_another_host_name_is_refused(tmp_path: Path) -> None:
    _study(tmp_path)
    app, session = _app()
    body = json.dumps({"path": str(tmp_path), "action": "confirm", "fields": {}}).encode()
    assert app.handle("POST", "/api/preview", {**session, "Origin": "http://evil.example"}, body)[0] == 403
    assert (
        app.handle("POST", "/api/preview", {k: v for k, v in session.items() if k != "Origin"}, body)[0]
        == 403
    )
    assert app.handle("GET", "/api/overview", {**session, "Host": "evil.example"}, b"")[0] == 403
    long = {"path": str(tmp_path), "action": "instruct", "fields": {"text": "x" * 70000}}
    assert "too much" in _post(app, session, "/api/preview", long, expect=400)["error"]


# ---- what the page shows ---------------------------------------------------------------------------


def test_the_overview_lists_the_studies_in_plain_words(tmp_path: Path) -> None:
    _study(tmp_path)
    app, session = _app()
    seen = _get(app, session, "/api/overview")
    (study,) = seen["studies"]
    assert (study["name"], study["step"], study["total"]) == ("demo", 1, 8)
    assert study["plain"] == "The plan is written. It waits for your yes." and study["waiting"] == 1


def test_a_study_page_has_the_steps_the_choices_and_the_report(tmp_path: Path) -> None:
    k = _study(tmp_path, 1)
    k.finding_open("red-team", 2, "major", "<script>document.title='hacked'</script>")
    app, session = _app()
    seen = _get(app, session, f"/api/study?path={tmp_path}")
    assert [s["state"] for s in seen["steps"]] == [
        "done",
        "done",
        "now",
        "later",
        "later",
        "later",
        "later",
        "later",
    ]
    assert seen["findings"][0]["text"].startswith("<script>")  # sent as data; the page writes it as text
    labels = [c["label"] for c in seen["choices"]]
    assert (
        "Tell the team something" in labels
        and "Pause the work" in labels
        and "Stop the study for good" in labels
    )
    assert "# Project report: demo" in seen["report"] and seen["guard_denials"] == 0
    assert app.handle("GET", "/api/study?path=/etc", session, b"")[0] == 400  # only studies arf knows


# ---- deciding: first see it, then say yes ------------------------------------------------------------


def test_saying_yes_to_the_plan_takes_two_steps_and_is_marked_as_a_web_decision(tmp_path: Path) -> None:
    _study(tmp_path)
    app, session = _app()
    preview = _post(app, session, "/api/preview", {"path": str(tmp_path), "action": "confirm", "fields": {}})
    assert "goal: Test whether algorithm G" in preview["show"]
    assert not Kernel.open(tmp_path).state().brief_confirmed  # looking is not deciding
    done = _post(app, session, "/api/commit", {"nonce": preview["nonce"]})
    assert "confirmed" in done["done"]
    k = Kernel.open(tmp_path)
    assert k.state().brief_confirmed and k.state().web_decisions == 1
    assert [e.body.get("via") for e in k.store.events() if e.body["type"] == "brief.confirm"] == ["web"]
    _post(app, session, "/api/commit", {"nonce": preview["nonce"]}, expect=400)  # a yes is used once


def test_the_page_can_take_every_decision_of_the_researcher(tmp_path: Path) -> None:
    k = _study(tmp_path, 1)
    change = k.change_request("research-lead", "brief", "add a noisy case")
    k.change_impact("research-lead", change, "about 8 more gpu-hours")
    finding = k.finding_open("red-team", 2, "major", "no baseline")
    app, session = _app()

    def decide(action: str, **fields: object) -> str:
        preview = _post(
            app, session, "/api/preview", {"path": str(tmp_path), "action": action, "fields": fields}
        )
        return str(_post(app, session, "/api/commit", {"nonce": preview["nonce"]})["done"])

    decide("decide", change=change, decision="drop")
    decide("budget", limit=25, unit="hours")
    decide("instruct", text="use 500 trials")
    decide("overrule", finding=finding, reason="out of scope for this study")
    decide("pause")
    decide("resume")
    decide("close", outcome="BLOCKED", reason="the data owner said no")
    s = Kernel.open(tmp_path).state()
    assert (s.changes[change]["status"], s.budget_limit, s.instructions, s.closed) == (
        "dropped",
        25,
        ["use 500 trials"],
        "BLOCKED",
    )
    assert s.findings[finding]["status"] != "open" and s.web_decisions == 7


def test_a_decision_that_cannot_be_recorded_is_refused_at_the_first_step(tmp_path: Path) -> None:
    _study(tmp_path, 1)
    app, session = _app()
    for action, fields in (
        ("budget", {"limit": 0, "unit": "hours"}),
        ("resume", {}),
        ("gate", {"stage": 2}),
        ("budget", {"limit": "many", "unit": "x"}),
    ):
        out = _post(
            app,
            session,
            "/api/preview",
            {"path": str(tmp_path), "action": action, "fields": fields},
            expect=400,
        )
        assert out["error"]
    wrong: tuple[tuple[str, dict[str, Any]], ...] = (
        ("budget", {"limit": True, "unit": "hours"}),
        ("instruct", {"text": 5}),
        ("instruct", {}),
    )
    for action, fields in wrong:
        out = _post(
            app,
            session,
            "/api/preview",
            {"path": str(tmp_path), "action": action, "fields": fields},
            expect=400,
        )
        assert out["error"].startswith("Please")
    s = Kernel.open(tmp_path).state()
    assert s.budget_limit == 0 and s.instructions == []


def test_a_fault_inside_the_page_gives_a_plain_answer_and_not_a_broken_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, session = _app()

    def broken() -> dict[str, Any]:
        raise RuntimeError("boom")

    monkeypatch.setattr(app, "_overview", broken)
    status, _, body = app.handle("GET", "/api/overview", session, b"")
    assert status == 500 and "boom" not in body.decode() and json.loads(body)["error"]


# ---- new study, practice study, settings, checks ------------------------------------------------------


def test_the_page_starts_a_study_and_a_practice_study(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    app, session = _app()
    made = _post(app, session, "/api/new-study", {"name": "RAG or fine-tuning?"})
    assert Path(made["path"]).name == "rag-or-fine-tuning" and made["note"] == "Your study is ready."
    practice = _post(app, session, "/api/new-study", {"name": "", "practice": True})
    names = {s["name"]: s for s in _get(app, session, "/api/overview")["studies"]}
    assert names["RAG or fine-tuning?"]["workflow"] == "INTERVIEWING"
    assert (
        names["Practice study"]["workflow"] == "AWAITING_SCOPE_CONFIRMATION"
        and Path(practice["path"]).is_dir()
    )
    _post(app, session, "/api/new-study", {"name": "   "}, expect=400)


def test_the_settings_choose_where_new_studies_go(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARF_STUDIES", raising=False)
    app, session = _app()
    _post(app, session, "/api/settings", {"studies_dir": str(tmp_path / "my work")})
    assert _get(app, session, "/api/overview")["settings"]["studies_dir"] == str(tmp_path / "my work")
    made = _post(app, session, "/api/new-study", {"name": "one"})
    assert Path(made["path"]).parent == tmp_path / "my work"
    _post(app, session, "/api/settings", {"studies_dir": "relative/folder"}, expect=400)


class _Ran:
    def __init__(self, text: str, code: int = 0) -> None:
        self.stdout, self.stderr, self.returncode = text, "", code


def test_the_setup_check_tests_the_guard_and_says_what_it_could_not_see(tmp_path: Path) -> None:
    def run(command: list[str], **_: Any) -> _Ran:
        if command[1:] == ["--version"]:
            return _Ran("2.1.332 (Claude Code)")
        return _Ran(
            f"Installed plugins:\n\n  ❯ arf@arf-tools\n    Version: {__version__}\n    Status: ✔ enabled\n"
        )

    app, session = _app(run=run, which=lambda name: f"/usr/bin/{name}")
    checks = {c["id"]: c for c in _post(app, session, "/api/check", {})["checks"]}
    assert {c: checks[c]["state"] for c in ("python", "claude", "plugin", "word", "guard")} == dict.fromkeys(
        ("python", "claude", "plugin", "word", "guard"), "ok"
    )
    assert checks["live"]["state"] == "unknown" and "live test" in checks["live"]["fix"]
    k = _study(tmp_path, 0)
    k.record_denial("Write", "No code before the design gate.")
    checks = {c["id"]: c for c in _post(app, session, "/api/check", {})["checks"]}
    assert checks["live"]["state"] == "ok" and "1" in checks["live"]["detail"]


def test_the_setup_check_reports_missing_parts_as_problems() -> None:
    def run(command: list[str], **_: Any) -> _Ran:
        return _Ran("2.1.100 (Claude Code)") if command[1:] == ["--version"] else _Ran("Installed plugins:\n")

    app, session = _app(run=run, which=lambda name: "/usr/bin/claude" if name == "claude" else None)
    checks = {c["id"]: c for c in _post(app, session, "/api/check", {})["checks"]}
    assert checks["claude"]["state"] == "problem" and "2.1.295" in checks["claude"]["fix"]
    assert checks["plugin"]["state"] == "problem" and checks["word"]["state"] == "problem"


# ---- the agent and the page ------------------------------------------------------------------------------


def test_the_agent_may_not_start_the_page_or_talk_to_it(tmp_path: Path) -> None:
    _through(tmp_path, 0)
    home.save_app_port(PORT)
    for command in (
        "arf app",
        "arf app --no-browser",
        "xdg-open arf-open://browser",
        f"curl -s http://127.0.0.1:{PORT}/api/overview",
        f"wget -qO- localhost:{PORT}/login?key=x",
    ):
        assert _bash(tmp_path, command) == "deny", command
    assert guard.decide(_hook(tmp_path, "WebFetch", url=f"http://127.0.0.1:{PORT}/"))[0] == "deny"
    assert _bash(tmp_path, "curl -s http://127.0.0.1:3000/health") == "allow"
    home.save_app_port(None)
    assert _bash(tmp_path, f"curl -s http://127.0.0.1:{PORT}/") == "allow"  # nothing of ARF listens there now


# ---- over a real socket ---------------------------------------------------------------------------------


def test_the_server_answers_on_this_computer_only(tmp_path: Path) -> None:
    _study(tmp_path)
    server, app = web.make_server(0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert server.server_address[0] == "127.0.0.1"
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
        opener.open(f"http://127.0.0.1:{port}/login?key={app.login_key()}", timeout=5)
        seen = json.loads(opener.open(f"http://127.0.0.1:{port}/api/overview", timeout=5).read())
        assert seen["studies"][0]["name"] == "demo"
        with pytest.raises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/overview", timeout=5)
        assert refused.value.code == 401
    finally:
        server.shutdown()
        server.server_close()


# ---- plain words -------------------------------------------------------------------------------------------


def test_every_step_of_every_study_type_has_a_line_in_plain_words() -> None:
    from arf_kernel import choices, spec

    for name, stages in spec.PROFILES.items():
        for stage in stages:
            assert choices.STEP_PLAIN.get(stage["name"]), f"{name}: {stage['name']}"


def test_the_page_says_what_a_step_still_needs_in_plain_words(tmp_path: Path) -> None:
    k = _study(tmp_path)
    k.finding_open("red-team", 0, "major", "no baseline")
    app, session = _app()
    seen = _get(app, session, f"/api/study?path={tmp_path}")
    assert seen["blockers"] == [
        "You have not said yes to the plan yet.",
        "A problem the reviewers found is still open: F1.",
    ]
    assert seen["steps"][0]["plain"] == "You and the research lead agree on the plan."
    (tmp_path / "x").mkdir()
    _through(tmp_path / "x", 1)
    home.remember(tmp_path / "x")
    needs = _get(app, session, f"/api/study?path={tmp_path / 'x'}")["blockers"]
    assert (
        "The team has not delivered yet: claims." in needs
        and "The reviewer has not accepted the work yet: adjudicator." in needs
    )
    assert not any("arf " in line or "gate" in line or "artifact" in line for line in needs)


def test_the_page_program_explains_itself_without_a_terminal(tmp_path: Path) -> None:
    import subprocess
    import sys

    arf = [sys.executable, str(Path(web.__file__).resolve().parents[2] / "plugin" / "bin" / "arf")]
    out = subprocess.run(
        [*arf, "app"], cwd=tmp_path, input="", capture_output=True, text=True, check=False, timeout=30
    )
    assert out.returncode == 1 and "your own terminal" in out.stderr
    assert home.app_port() is None


def test_the_page_program_runs_on_a_terminal_from_start_to_stop(tmp_path: Path) -> None:
    import os
    import pty
    import re
    import select
    import signal
    import sys
    import time

    _study(tmp_path)
    arf = [sys.executable, str(Path(web.__file__).resolve().parents[2] / "plugin" / "bin" / "arf")]
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(arf[0], [*arf, "app", "--no-browser"])
    seen, url, deadline = "", None, time.time() + 30
    try:
        while url is None and time.time() < deadline:
            if select.select([fd], [], [], 0.5)[0]:
                seen += os.read(fd, 4096).decode("utf-8", "replace")
                found = re.search(r"(http://127\.0\.0\.1:(\d+)/login\?key=\S+)", seen)
                url = found.group(1) if found else None
        assert url, seen
        port = int(url.split(":")[2].split("/")[0])
        assert home.app_port() == port  # the guard can now refuse the agent this address
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
        assert b"Research Framework" in opener.open(url, timeout=10).read()
        assert (
            json.loads(opener.open(f"http://127.0.0.1:{port}/api/overview", timeout=10).read())["studies"][0][
                "name"
            ]
            == "demo"
        )
    finally:
        os.kill(pid, signal.SIGINT)
        end = time.time() + 10
        while time.time() < end and os.waitpid(pid, os.WNOHANG) == (0, 0):
            time.sleep(0.1)
    assert home.app_port() is None  # stopping the page removes the address


def test_one_yes_records_one_decision_even_if_it_is_sent_twice(tmp_path: Path) -> None:
    _study(tmp_path, 1)
    app, session = _app()
    preview = _post(
        app,
        session,
        "/api/preview",
        {"path": str(tmp_path), "action": "instruct", "fields": {"text": "use 500 trials"}},
    )
    _post(app, session, "/api/commit", {"nonce": preview["nonce"]})
    _post(app, session, "/api/commit", {"nonce": preview["nonce"]}, expect=400)
    assert Kernel.open(tmp_path).state().instructions == ["use 500 trials"]
