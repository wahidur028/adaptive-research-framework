"""Researcher approval and persistence at the authenticated routing endpoint."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest
from test_routing_automatic import SPECIALIST, TEAM, _Probe
from test_web import _app, _post

from arf_kernel.routing.models import Outcome, Worker, WorkRequest
from arf_kernel.routing.policy import Catalog

ROUTING = "/api/routing"
VIEW = {"action": "view", "path": ""}


class _Providers:
    """Expose just one approved provider with an observable synthetic worker."""

    def __init__(self) -> None:
        self.grant = SPECIALIST
        self.calls: list[WorkRequest] = []

    @property
    def binding(self) -> str:
        return self.grant.binding

    def catalog(self) -> Catalog:
        return Catalog([self.grant])

    def workers(self, stop: object = None) -> dict[str, Worker]:
        return {self.grant.stamp: self}

    def __call__(self, request: WorkRequest) -> Outcome:
        self.calls.append(request)
        assert request.target == self.grant.target
        assert [t["name"] for t in request.tools] == ["arf_read_probe"]
        return _Probe(self.binding, 0)(request)


def _payload(expected: str) -> dict[str, Any]:
    return {
        "action": "benchmark",
        "path": "",
        "expected": expected,
        "target": SPECIALIST.target.as_dict(),
        "workload": TEAM,
        "approved": True,
    }


def test_web_benchmark_runs_only_on_approval_and_does_not_change_routing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    providers = _Providers()
    app, headers = _app()
    monkeypatch.setattr(app, "providers", providers)
    before = _post(app, headers, ROUTING, VIEW)
    assert before["benchmarks"] == [] and not providers.calls
    result = _post(app, headers, ROUTING, _payload(before["expected"]))
    assert result["passed"] and result["score"] == 100
    assert result["model"] == SPECIALIST.target.model and result["workload"] == TEAM
    assert result["expires_at"] > result["measured_at"]
    assert len(providers.calls) == 1

    # Restart the application. Merely viewing settings must not spend a second worker call.
    next_app, next_headers = _app()
    monkeypatch.setattr(next_app, "providers", providers)
    after = _post(next_app, next_headers, ROUTING, VIEW)
    assert after["benchmarks"] == [result]
    assert after["expected"] == before["expected"]
    assert after["revision"] == before["revision"]
    assert after["value"] == before["value"]
    assert SPECIALIST.binding not in json.dumps(after)
    assert SPECIALIST.identity not in json.dumps(after)
    providers.grant = replace(SPECIALIST, binding="another-account")
    changed = _post(next_app, next_headers, ROUTING, VIEW)
    assert changed["benchmarks"] == [] and changed["expected"] != before["expected"]
    assert len(providers.calls) == 1


def test_web_rejects_unapproved_stale_or_unavailable_benchmark_without_dispatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    providers = _Providers()
    app, headers = _app()
    monkeypatch.setattr(app, "providers", providers)
    view = _post(app, headers, ROUTING, VIEW)
    payload = _payload(view["expected"])
    for changes in (
        {"approved": False},
        {"approved": 1},
        {"expected": "stale"},
        {"workload": "unsupported"},
        {"target": {"host": "ollama", "model": "not-approved"}},
    ):
        status, _, body = app.handle("POST", ROUTING, headers, json.dumps({**payload, **changes}).encode())
        assert status in {400, 403, 409} and json.loads(body)["error"], body
    status, _, _ = app.handle("POST", ROUTING, {**headers, "Cookie": ""}, json.dumps(payload).encode())
    assert status in {401, 403}
    assert _post(app, headers, ROUTING, VIEW)["benchmarks"] == []
    assert not providers.calls
