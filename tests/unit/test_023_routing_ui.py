"""Browser coverage for the ARF assignment editor. No provider credentials or network required."""

from __future__ import annotations

import json
import os
import shutil
import threading
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_assistants import FAKES
from test_web import _study

from arf_kernel import continuity, home, routing_service, web
from arf_kernel.routing.limits import Limits
from arf_kernel.routing.models import Target
from arf_kernel.routing.policy import Catalog, Grant
from arf_kernel.routing.settings import Settings
from arf_kernel.routing.state import RoutingStore

STATIC = Path(__file__).resolve().parents[2] / "src" / "arf_kernel" / "static"
CODEX = {"host": "codex", "model": "lead"}
SPECIALIST = {"host": "ollama", "model": "writer"}
VERIFIER = {"host": "claude", "model": "review"}
SECOND = {"host": "codex", "model": "review-two"}
CODE = {"host": "vllm", "model": "coder"}
INVENTORY = [
    CODEX,
    {**SPECIALIST, "mode": "tools"},
    VERIFIER,
    SECOND,
    {**CODE, "mode": "tools"},
    {"host": "ollama", "model": "LEAD:latest", "mode": "tools"},
    {"host": "ollama", "model": "assistant-only", "mode": "chat"},
    {"host": "ollama", "model": "text-embedding-3", "mode": "tools"},
    {"host": "codex", "model": "unavailable", "disabled": True},
]
HYBRID = {"mode": "hybrid", "specialist": SPECIALIST, "verification": VERIFIER}


@pytest.fixture(scope="module")
def browser() -> Iterator[Any]:
    pw = pytest.importorskip("playwright.sync_api")
    chrome = os.environ.get("CHROMIUM") or shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome:
        pytest.skip("Chromium is required to run the editor tests")
    with pw.sync_playwright() as runner:
        client = runner.chromium.launch(executable_path=chrome, headless=True, args=["--disable-gpu"])
        yield client
        client.close()


@pytest.fixture()
def page(browser: Any) -> Iterator[Any]:
    tab = browser.new_page(viewport={"width": 720, "height": 980})
    errors: list[str] = []
    tab.on("pageerror", lambda err: errors.append(str(err)))
    tab.set_default_timeout(3000)
    tab.set_content('<main id="app" style="padding:16px"></main>')
    tab.add_style_tag(path=str(STATIC / "routing.css"))
    tab.add_script_tag(path=str(STATIC / "routing.js"))
    yield tab
    tab.close()
    assert not errors


def mount(tab: Any, **kwargs: Any) -> None:
    tab.evaluate(
        """opts => {
            window.saved = [];
            window.editor = ARFRouting.mount(document.getElementById("app"), {
                ...opts,
                onSave: async (value, consent) => {
                    if (window.forceError) throw new Error("Selection changed. Refresh settings.");
                    if (window.slowSave) await new Promise(done => window.resume = done);
                    window.saved.push([value, consent]);
                }
            });
        }""",
        {"scope": "study", "primary": CODEX, "choices": INVENTORY, **kwargs},
    )


def choose(tab: Any, label: str, item: dict[str, str]) -> None:
    tab.get_by_label(label, exact=True).select_option(
        json.dumps([item["host"], item["model"]], separators=(",", ":"))
    )


def click(tab: Any, text: str) -> None:
    tab.get_by_role("button", name=text, exact=True).click()


def test_single_keeps_current_selection_and_needs_no_extra_provider(page: Any) -> None:
    mount(page, scope="global")
    assert page.get_by_role("radio", name="Single model").is_checked()
    assert "Existing studies keep their settings" in page.inner_text("main")
    assert "Codex · lead" in page.inner_text("main")
    assert not page.locator("select:visible").count()
    click(page, "Review changes")
    assert page.evaluate("saved") == []
    assert not page.locator(".ar-summary input[type=checkbox]").is_visible()
    click(page, "Confirm and save")
    assert page.evaluate("saved") == [[{"mode": "single"}, False]]
    assert page.get_by_role("status").inner_text() == "Model assignment saved."


def test_hybrid_requires_named_models_and_provider_consent(page: Any) -> None:
    mount(page)
    page.get_by_text("Hybrid", exact=True).click()
    assert page.get_by_role("radio", name="Hybrid").is_checked()
    available = page.get_by_label("Specialist model", exact=True).locator("option").all_text_contents()
    assert all(
        not any(tag in text for tag in ("assistant-only", "embedding", "unavailable")) for text in available
    )
    click(page, "Review changes")
    assert page.locator("select[aria-invalid=true]").count() == 2
    choose(page, "Specialist model", SPECIALIST)
    choose(page, "Independent verification", {"host": "ollama", "model": "LEAD:latest"})
    click(page, "Review changes")
    assert "even on another provider" in page.inner_text("main")
    choose(page, "Independent verification", VERIFIER)
    page.locator(".ar-overrides summary").click()
    choose(page, "Coding", VERIFIER)
    click(page, "Review changes")
    assert "even on another provider" in page.inner_text("main")
    choose(page, "Coding", CODE)
    choose(page, "Second verifier (optional)", VERIFIER)
    click(page, "Review changes")
    assert "second verifier must differ" in page.inner_text("main")
    choose(page, "Second verifier (optional)", SECOND)
    click(page, "Review changes")
    for label in ("Ollama · writer", "vLLM · coder", "Codex · review-two", "Claude Code · review"):
        assert label in page.inner_text("main")
    assert page.get_by_role("button", name="Confirm and save").is_disabled()
    page.get_by_role("checkbox").check()
    click(page, "Back to settings")
    click(page, "Review changes")
    assert not page.get_by_role("checkbox").is_checked()
    assert page.evaluate("saved") == []
    page.get_by_role("checkbox").check()
    click(page, "Confirm and save")
    expected = {**HYBRID, "overrides": {"coding-team": CODE}, "second_verifier": SECOND}
    assert page.evaluate("saved") == [[expected, True]]


def test_stale_inventory_and_invalid_primary_cannot_silently_fallback(page: Any) -> None:
    mount(page, value=HYBRID, choices=[CODEX, VERIFIER])
    assert "This selection is unavailable" in page.inner_text("main")
    click(page, "Review changes")
    assert page.evaluate("saved") == []
    assert page.get_by_role("button", name="Review changes").is_visible()
    page.get_by_text("Single model", exact=True).click()
    click(page, "Review changes")
    assert "removes the separate" in page.inner_text("main")
    click(page, "Confirm and save")
    assert page.evaluate("saved") == [[{"mode": "single"}, False]]
    mount(page, primary={**SPECIALIST, "mode": "chat"})
    page.get_by_text("Hybrid", exact=True).click()
    assert page.get_by_role("button", name="Review changes").is_disabled()
    mount(page, primary=None)
    assert page.get_by_role("button", name="Review changes").is_disabled()
    assert "Choose an assistant and model first." in page.inner_text("main")


def test_error_double_save_and_stale_response(page: Any) -> None:
    mount(page, value=HYBRID)
    click(page, "Review changes")
    page.get_by_role("checkbox").check()
    page.evaluate("window.forceError = true")
    click(page, "Confirm and save")
    assert "Refresh settings" in page.get_by_role("alert").inner_text()
    assert not page.get_by_role("checkbox").is_checked()
    assert page.evaluate("saved") == []
    page.evaluate("window.forceError = false; window.slowSave = true")
    page.get_by_role("checkbox").check()
    click(page, "Confirm and save")
    assert page.get_by_role("button", name="Confirm and save").is_disabled()
    assert page.get_by_role("button", name="Back to settings").is_disabled()
    mount(page)
    page.evaluate("window.resume()")
    assert page.locator(".ar-status").text_content() == ""
    assert page.locator(".arf-routing").count() == 1
    page.evaluate("editor.destroy()")
    assert page.locator(".arf-routing").count() == 0


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_keyboard_and_mobile_with_untrusted_model_labels(page: Any, scheme: str) -> None:
    page.set_viewport_size({"width": 320, "height": 730})
    page.emulate_media(color_scheme=scheme)
    name = "<img/src=x/onerror=alert(1)>" + "x" * 165
    mount(page, primary={"host": "codex", "model": name}, value=HYBRID)
    page.get_by_role("radio", name="Hybrid").focus()
    page.keyboard.press("ArrowLeft")
    assert page.get_by_role("radio", name="Single model").is_checked()
    page.keyboard.press("ArrowRight")
    assert page.get_by_role("radio", name="Hybrid").is_checked()
    page.locator(".ar-overrides summary").click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    click(page, "Review changes")
    assert name in page.inner_text("main")
    assert not page.locator("img").count()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("saved") == []


def test_hybrid_save_reaches_python_store_and_survives_restart(page: Any, tmp_path: Path) -> None:
    grants = [
        Grant(Target(p["host"], p["model"]), "approved-" + p["host"], p["model"], True)
        for p in (CODEX, SPECIALIST, VERIFIER, SECOND, CODE)
    ]
    path = tmp_path / "stored.db"
    active = SimpleNamespace(**CODEX)

    def handler() -> Settings:
        return Settings.from_host(
            RoutingStore(path), Catalog(grants), scope_id="study-one", context="approval-1", choice=active
        )

    def save(token: str, value: dict[str, Any], consent: bool) -> None:
        handler().save(expected=token, value=value, consent=consent)

    page.expose_function("saveForm", save)

    def show() -> None:
        page.evaluate(
            """data=>{window.editor=ARFRouting.mount(document.querySelector('#app'),{
        ...data,onSave:(candidate,consent)=>saveForm(data.expected,candidate,consent)
        })}""",
            handler().form(),
        )

    show()
    page.get_by_text("Hybrid", exact=True).click()
    choose(page, "Specialist model", SPECIALIST)
    choose(page, "Independent verification", VERIFIER)
    click(page, "Review changes")
    page.get_by_role("checkbox").check()
    click(page, "Confirm and save")
    page.wait_for_function("()=>!document.querySelector('.ar-edit').hidden")
    assert handler().form()["value"] == HYBRID
    show()
    assert page.get_by_role("radio", name="Hybrid").is_checked()
    page.get_by_text("Single model", exact=True).click()
    click(page, "Review changes")
    click(page, "Confirm and save")
    page.wait_for_function("()=>!document.querySelector('.ar-edit').hidden")
    assert handler().form()["value"] == {"mode": "single"}


def test_busy_view_disables_review(page: Any) -> None:
    mount(page, busy=True)
    assert page.get_by_role("button", name="Review changes").is_disabled()
    assert "turn is active" in page.inner_text("main")


def expand(tab: Any, title: str) -> None:
    tab.locator("summary").filter(has_text=title).click()


def test_independent_panel_and_authorized_fallbacks(page: Any) -> None:
    judge = {"host": "claude", "model": "adjudicator"}
    reserve = {"host": "codex", "model": "reserve"}
    mount(page, value=HYBRID, choices=[*INVENTORY, judge, reserve])
    expand(page, "Review disagreements")
    page.get_by_label("Require two independent reviews").check()
    click(page, "Review changes")
    assert "Choose a second independent reviewer" in page.inner_text("main")
    choose(page, "Second verifier (required)", SPECIALIST)
    assert "Verification needs a different model" in page.inner_text("main")
    choose(page, "Second verifier (required)", SECOND)
    choose(page, "Adjudicator (optional)", SECOND)
    assert "The adjudicator must differ" in page.inner_text("main")
    choose(page, "Adjudicator (optional)", judge)
    expand(page, "Fallback models")
    choose(page, "Specialist fallback", SPECIALIST)
    assert "Choose another model for fallback" in page.inner_text("main")
    choose(page, "Specialist fallback", CODE)
    choose(page, "Verification fallback", SECOND)
    assert "Choose a different verification fallback" in page.inner_text("main")
    choose(page, "Verification fallback", reserve)
    expand(page, "Specialist selection and benchmarks")
    page.get_by_label("Select specialists by benchmark results").check()
    assert "Candidate models · Ollama · writer, vLLM · coder" in page.inner_text("main")
    click(page, "Review changes")
    assert "Two independent opinions" in page.inner_text(".ar-summary")
    assert "Claude Code · adjudicator" in page.inner_text(".ar-summary")
    assert "Specialist fallback" in page.inner_text(".ar-summary")
    assert "Verification fallback" in page.inner_text(".ar-summary")
    assert "Automatic among" in page.inner_text(".ar-summary")
    assert page.get_by_role("button", name="Confirm and save").is_disabled()
    page.get_by_role("checkbox").check()
    click(page, "Confirm and save")
    config = {
        **HYBRID,
        "second_verifier": SECOND,
        "automation": {
            "panel": True,
            "adjudicator": judge,
            "automatic": True,
            "fallback": {"specialist": CODE, "verification": reserve},
        },
    }
    assert page.evaluate("saved") == [[config, True]]
    mount(page, value=config, choices=[*INVENTORY, judge, reserve])
    assert page.evaluate("editor.getValue()") == config
    page.get_by_text("Single model", exact=True).click()
    click(page, "Review changes")
    click(page, "Confirm and save")
    assert page.evaluate("saved") == [[{"mode": "single"}, False]]
    page.get_by_text("Hybrid", exact=True).click()
    assert "automation" not in page.evaluate("editor.getValue()")


def test_limits_are_positive_integers_and_clearing_removes_automation(page: Any) -> None:
    mount(page, value=HYBRID)
    expand(page, "Resource limits")
    attempts = page.get_by_label("Study attempts")
    for invalid in ["1.5", "-1", "0", "1000001", "1e2", "NaN"]:
        attempts.fill(invalid)
        click(page, "Review changes")
        assert attempts.get_attribute("aria-invalid") == "true"
        assert page.evaluate("saved") == []
    attempts.fill("1000000")
    page.get_by_label("Attempts per role").fill("1")
    page.get_by_label("Tool calls").fill("23")
    page.get_by_label("Time limit (seconds)").fill("60")
    click(page, "Review changes")
    assert "1000000" in page.inner_text(".ar-summary")
    page.get_by_role("checkbox").check()
    click(page, "Confirm and save")
    config = {
        **HYBRID,
        "automation": {
            "limits": {"study_attempts": 1000000, "role_attempts": 1, "tool_calls": 23, "wall_seconds": 60}
        },
    }
    assert page.evaluate("saved") == [[config, True]]
    mount(page, value=config)
    assert attempts.input_value() == "1000000"
    for entry in page.locator(".ar-field input").all():
        entry.fill("")
    assert page.evaluate("editor.getValue()") == HYBRID


def test_benchmark_needs_fresh_permission_for_each_model_and_task(page: Any) -> None:
    page.evaluate(
        """options => {
            window.tests = [];
            window.editor = ARFRouting.mount(document.querySelector('#app'), {
                ...options, onSave: () => {}, onBenchmark: async data => {
                    tests.push(data);
                    return {...data.target, workload: data.workload, score: 86, passed: true,
                      ...(window.mismatch ? {model:"other"} : {})};
                }
            });
        }""",
        {
            "scope": "global",
            "primary": CODEX,
            "choices": INVENTORY,
            "value": HYBRID,
            "benchmarks": [
                {**SPECIALIST, "workload": "research-team", "score": 70, "passed": False},
                {**CODE, "workload": "coding-team", "score": 90, "passed": True, "expires_at": 1000},
                {**CODE, "workload": "bogus", "score": 100, "passed": True},
            ],
        },
    )
    expand(page, "Specialist selection and benchmarks")
    assert "Failed" in page.inner_text(".ar-scores")
    assert "Expired" in page.inner_text(".ar-scores")
    assert page.locator(".ar-scores li").count() == 2
    approval = page.get_by_label("I authorize one synthetic test")
    run = page.get_by_role("button", name="Run benchmark")
    assert run.is_disabled() and approval.is_disabled()
    choose(page, "Model to test", SPECIALIST)
    page.get_by_label("Test workload").select_option("coding-team")
    approval.check()
    page.get_by_label("Test workload").select_option("writing-team")
    assert run.is_disabled() and not approval.is_checked()
    approval.check()
    choose(page, "Model to test", CODE)
    assert run.is_disabled() and not approval.is_checked()
    assert page.evaluate("tests") == []
    approval.check()
    run.click()
    assert page.evaluate("tests") == [{"target": CODE, "workload": "writing-team"}]
    assert "86/100" in page.inner_text(".ar-scores")
    assert run.is_disabled() and not approval.is_checked()
    assert page.evaluate("editor.getValue()") == HYBRID
    page.evaluate("window.mismatch=true")
    approval.check()
    run.click()
    assert "did not match" in page.inner_text(".ar-probe")
    assert page.locator(".ar-scores li").count() == 2


def test_unsupported_settings_cannot_be_silently_removed(page: Any) -> None:
    cases: list[dict[str, Any]] = [
        {"future": True},
        {"automation": {"limits": {"unavailable": 8}}},
        {"automation": {"new": True}},
    ]
    for extra in cases:
        result = page.evaluate(
            """value => {
            try { ARFRouting.mount(document.querySelector('#app'), {scope:'study',value,onSave(){}}); }
            catch (err) { return err.message; }
        }""",
            {**HYBRID, **extra},
        )
        assert "Unsupported" in result
    mount(page, primary={"host": "claude"}, value=HYBRID)
    assert page.get_by_role("button", name="Review changes").is_disabled()


def test_study_and_defaults_with_live_server(
    browser: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Use the actual web endpoint and durable study, with an offline catalog and no agent runs."""
    home.set_settings({"assistant": "codex", "codex_model": "lead"})
    kernel = _study(tmp_path)
    base = kernel.store.head()
    server, app = web.make_server(
        0, which=lambda _: None, claude=str(FAKES / "claude"), codex=str(FAKES / "codex")
    )
    grants = [
        Grant(Target(item["host"], item["model"]), "fixture", item["model"], True)
        for item in (CODEX, SPECIALIST, VERIFIER, SECOND)
    ]
    monkeypatch.setattr(app.providers, "catalog", lambda: Catalog(grants))
    candidate = Grant(Target("claude", "alternate"), "fixture", "alternate", True)

    def discover(host: str) -> list[dict[str, str]]:
        assert host == "claude"
        return [{**candidate.target.as_dict(), "mode": "tools", "expected": "discovered"}]

    def approve(host: str, model: str, *, expected: str, consent: bool) -> Grant:
        assert Target(host, model) == candidate.target and expected == "discovered" and consent
        grants.append(candidate)
        return candidate

    def revoke(host: str, model: str) -> None:
        assert Target(host, model) == candidate.target
        grants.remove(candidate)

    monkeypatch.setattr(app.providers, "discover", discover)
    monkeypatch.setattr(app.providers, "approve", approve)
    monkeypatch.setattr(app.providers, "revoke", revoke)
    limits = Limits(routing_service.store(kernel).path.with_name("limits.db"))
    limits.begin("writing-team", grants[1], {})
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    tab = browser.new_page(viewport={"width": 1280, "height": 940})
    tab.set_default_timeout(7000)
    errors: list[str] = []
    routing: list[dict[str, Any]] = []
    sent: list[dict[str, Any]] = []
    tab.on("pageerror", lambda err: errors.append(str(err)))
    tab.on(
        "request",
        lambda request: (
            routing.append(request.post_data_json) if request.url.endswith("/api/routing") else None
        ),
    )

    def capture(route: Any) -> None:
        sent.append(route.request.post_data_json)
        route.fulfill(status=409, json={"error": "Stopped before sending a message to a model."})

    tab.route("**/api/chat/send", capture)
    try:
        tab.goto(f"http://127.0.0.1:{app.port}/login?key={app.login_key()}")
        tab.click("[data-page=settings]")
        tab.click("#global-routing")
        tab.locator("#routing-editor").wait_for()
        assert routing == [{"path": "", "action": "view"}]
        assert tab.get_by_role("radio", name="Single model").is_checked()
        tab.click("#routing-access summary")
        tab.select_option("#routing-host", "claude")
        tab.click("#routing-discover")
        tab.select_option("#routing-model", "alternate")
        assert tab.locator("#routing-approve").is_disabled()
        tab.get_by_label("I authorize a synthetic research-tool test").check()
        tab.click("#routing-approve")
        tab.get_by_text("Model approved for Hybrid.", exact=True).wait_for()
        assert candidate in grants
        tab.click("#routing-access summary")
        tab.select_option("#routing-approved", label="Claude Code · alternate")
        assert tab.locator("#routing-revoke").is_disabled()
        tab.get_by_label("Revoke Claude Code · alternate").check()
        tab.click("#routing-revoke")
        tab.get_by_text("Model approval revoked.", exact=True).wait_for()
        assert candidate not in grants
        tab.keyboard.press("Escape")
        tab.click("[data-page=studies]")
        tab.locator("button.open", has_text="demo").first.click()
        tab.fill("#say", "Keep my unsent draft")
        tab.click("#study-routing")
        tab.locator("#routing-editor").wait_for()
        assert routing[-1] == {"action": "view", "path": str(kernel.root)}
        assert tab.locator("#routing-reconcile").is_disabled()
        tab.get_by_label("I checked the results").check()
        tab.click("#routing-reconcile")
        tab.get_by_text("Holds reconciled.", exact=True).wait_for()
        assert limits.summary()["interrupted"] == 1
        assert tab.locator("#routing-reconcile").count() == 0
        tab.get_by_text("Hybrid", exact=True).click()
        choose(tab, "Specialist model", SPECIALIST)
        choose(tab, "Independent verification", VERIFIER)
        expand(tab, "Review disagreements")
        tab.get_by_label("Require two independent reviews").check()
        choose(tab, "Second verifier (required)", SECOND)
        expand(tab, "Resource limits")
        tab.get_by_label("Study attempts").fill("12")
        tab.set_viewport_size({"width": 320, "height": 760})
        tab.emulate_media(color_scheme="dark")
        assert tab.evaluate("document.querySelector('#dialog').scrollWidth <= innerWidth")
        click(tab, "Review changes")
        assert tab.get_by_role("button", name="Confirm and save").is_disabled()
        assert [request["action"] for request in routing] == [
            "view",
            "discover",
            "approve",
            "revoke",
            "view",
            "reconcile",
        ]
        tab.get_by_label("I authorize the listed providers").check()
        click(tab, "Confirm and save")
        tab.locator("#study-routing", has_text="Hybrid").wait_for()
        assert routing[-1]["value"] == {
            **HYBRID,
            "second_verifier": SECOND,
            "automation": {"panel": True, "limits": {"study_attempts": 12}},
        }
        assert routing[-1]["consent"] is True
        assert routing_service.store(kernel).metadata()[1] == "hybrid"
        assert routing_service.store().metadata()[1] == "single"
        tab.keyboard.press("Escape")
        assert tab.input_value("#say") == "Keep my unsent draft"
        with tab.expect_request("**/api/chat/send"):
            tab.click("#send")
        tab.get_by_text("Stopped before sending a message to a model.").first.wait_for()
        assert sent[0]["expected"]["revision"] == continuity.selection_revision(continuity.route(kernel))
        assert kernel.store.head() == base
        assert not errors
    finally:
        tab.close()
        server.shutdown()
        server.server_close()
        thread.join()
        kernel.store.close()
