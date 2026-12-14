"""Researcher-only model assignments. No provider calls on ordinary study reads."""

from __future__ import annotations

import sys
from typing import Any

from . import assistants, checklist, continuity, home, local_models, memory
from .files import file_updates
from .kernel import Kernel
from .routing.arf018 import primary_for_tools
from .routing.benchmark import WORKLOADS, Benchmarks
from .routing.continuity import Checkpoints
from .routing.limits import Limits
from .routing.models import Hold as Hold
from .routing.models import Target
from .routing.policy import digest
from .routing.settings import Settings
from .routing.state import RoutingStore, Selection
from .routing_providers import Providers

Json = dict[str, Any]
PRIMARY = "Save Single model before changing the primary assistant, access mode or model."
STALE = "The study or model configuration changed. Refresh and review the assignment."


def store(k: Kernel | None = None) -> RoutingStore:
    return (
        RoutingStore(memory.local(k, "routing/settings.db"))
        if k
        else RoutingStore(home.home() / "routing" / "settings.db", "global")
    )


def benchmarks() -> Benchmarks:
    return Benchmarks(home.home() / "routing" / "benchmarks.db")


def mode(k: Kernel, state: Json) -> str:
    rev, name, _ = store(k).metadata()
    if state.get("routing_revision", rev) != rev:
        raise Hold("The saved model assignment is missing or changed. Review and save your study models.")
    return name


def _require_host() -> None:
    if sys.platform not in ("linux", "darwin", "win32"):
        raise Hold("Hybrid needs a Linux, macOS or native Windows host.")


def choose(k: Kernel | None, choice: assistants.Choice, providers: Providers | None) -> Selection | None:
    source = store(k)
    if source.metadata()[1] == "single":
        return None
    _require_host()
    if providers is None:
        raise Hold("The Hybrid worker registry is unavailable.")
    if choice.host in local_models.PORTS:
        choice.target()
    return source.snapshot(primary_for_tools(choice), providers.catalog())


def save_preferences(updates: dict[str, object]) -> None:
    with file_updates(home.ensure_home() / "routing"):
        if "assistant" in updates and store().metadata()[1] == "hybrid":
            old = assistants.selected()
            if (
                updates["assistant"] != old.host
                or updates.get(assistants.MODEL_KEYS[old.host]) != old.model
                or updates.get(old.host + "_mode", old.mode) != old.mode
                or updates.get(old.host + "_port", old.port) != old.port
            ):
                raise Hold(PRIMARY)
        home.set_settings(updates)


def _settings(k: Kernel | None, providers: Providers) -> Settings:
    source = store(k)
    if k:
        state = continuity.route(k)
        choice = continuity.pick(state)
        where = str(k.root)
        pending = Checkpoints(source.path.with_name("checkpoints.db")).pending()
        active = Limits(source.path.with_name("limits.db")).summary()["pending"]
        context = digest(
            [
                k.store.genesis,
                k.store.head().hash,
                checklist.board(k, fresh=True)["stamp"],
                state.get("revision", 0),
                continuity.chosen(choice),
                pending,
                active,
                source.metadata()[2],
            ]
        )
    else:
        choice = assistants.selected()
        where = "global"
        context = digest(continuity.chosen(choice))
    return Settings.from_host(source, providers.catalog(), scope_id=where, context=context, choice=choice)


def view(k: Kernel | None, providers: Providers) -> Json:
    config = _settings(k, providers)
    form = config.form()
    source = config.store
    errors: list[str] = []
    try:
        source.snapshot(config.primary, config.catalog)
    except Hold as exc:
        errors.append(str(exc))
    results = []
    bench = benchmarks()
    for row in form["choices"]:
        grant = config.catalog.require(Target(row["host"], row["model"]))
        for workload in WORKLOADS:
            result = bench.result(grant, workload)
            if result:
                results.append(result)
    form.update(
        errors=errors, benchmarks=results, history=source.history()[-100:][::-1], pending=[], usage={}
    )
    if k:
        form.update(
            selection_revision=continuity.selection_revision(continuity.route(k)),
            pending=Checkpoints(source.path.with_name("checkpoints.db")).pending(),
            usage=Limits(source.path.with_name("limits.db")).summary(),
        )
    return form


def _reconcile(k: Kernel, config: Settings, data: Json) -> None:
    if data.get("confirmed") is not True:
        raise Hold("Review the affected operations and confirm the workers have stopped.")
    if any(job["state"] in ("reserved", "dispatched") for job in k.state().jobs.values()):
        raise Hold("Resolve reserved or dispatched runs before reconciling workers.")
    source = config.store
    tickets = Limits(source.path.with_name("limits.db"))
    checkpoints = Checkpoints(source.path.with_name("checkpoints.db"))
    active = source.interrupted()
    board = checklist.board(k, fresh=True)
    for row in tickets.summary()["pending"]:
        tickets.reconcile(row["id"], confirmed_stopped=True)
    for row in checkpoints.pending():
        snap = digest([row["role"], row["ids"], k.store.head().hash, board["stamp"]])
        checkpoints.reconcile(row["key"], row["revision"], snap, confirmed=True)
    if active:
        source.release_interrupted(active, confirmed_stopped=True)
    state = continuity.route(k)
    state.update(restart=True, status="ready", epoch=state.get("epoch", 0) + 1)
    continuity.save(k, state)


def handle(k: Kernel | None, providers: Providers, data: Json) -> Json:
    _require_host()
    try:
        home.ensure_home()
    except OSError as exc:
        raise Hold("Cannot prepare the ARF home directory. Check its location and owner.") from exc
    action = data.get("action")
    host, model = data.get("host", ""), data.get("model", "")
    expected = data.get("expected", "")
    if action == "discover":
        return {"models": providers.discover(host)}
    if action == "approve":
        providers.approve(host, model, expected=expected, consent=data.get("consent") is True)
    elif action in ("revoke", "benchmark"):
        config = _settings(k, providers)
        if config.form()["expected"] != expected:
            raise Hold(STALE)
        if action == "benchmark":
            grant = config.catalog.require(Target.parse(data.get("target")))
            workload = data.get("workload")
            if workload not in WORKLOADS:
                raise Hold("Choose a benchmark from the list.")
            worker = providers.workers().get(grant.stamp)
            if not worker:
                raise Hold("This model has no approved worker.")

            def check() -> None:
                if providers.catalog().require(grant.target).stamp != grant.stamp:
                    raise Hold(STALE)

            return benchmarks().run(
                grant, worker, workload, approved=data.get("approved") is True, check=check
            )
        if data.get("confirmed") is not True:
            raise Hold("Confirm withdrawal of this approval for every study.")
        config.catalog.require(Target(host, model))
        providers.revoke(host, model)
    elif action in ("save", "reconcile"):
        lease = continuity.claim(str(k.root)) if k else None
        try:
            with k.store.transaction() if k else file_updates(home.ensure_home() / "routing"):
                if k and str(k.root) not in {str(root) for root in home.known()}:
                    raise Hold("Reopen this study before editing.")
                config = _settings(k, providers)
                if config.form()["expected"] != expected:
                    raise Hold(STALE)
                if action == "reconcile":
                    if not k:
                        raise Hold("Choose a study to reconcile.")
                    _reconcile(k, config, data)
                else:
                    if k:
                        pending = Checkpoints(config.store.path.with_name("checkpoints.db")).pending()
                        usage = Limits(config.store.path.with_name("limits.db")).summary()
                        if usage["active"] or any(r["status"] != "reconciled" for r in pending):
                            raise Hold("Reconcile interrupted workers before changing model assignment.")
                    selected = config.save(
                        expected=expected, value=data.get("value", {}), consent=data.get("consent") is True
                    )
                    if k:
                        state = continuity.route(k)
                        if selected.plan:
                            state["pin"] = continuity.chosen(continuity.pick(state))
                        state.update(
                            epoch=state.get("epoch", 0) + 1, restart=True, routing_revision=selected.revision
                        )
                        continuity.save(k, state)
            if k:
                continuity.after_write(k.root)
        finally:
            if lease:
                lease.release()
    elif action != "view":
        raise Hold("Choose a model assignment action.")
    return view(k, providers)
