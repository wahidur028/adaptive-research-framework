"""Per-scope durable state, short SQLite transactions, no model calls under a lock."""

from __future__ import annotations

import json
import secrets
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import Hold, Target
from .policy import Catalog, Grant, Hybrid, digest

Json = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Selection:
    revision: int
    plan: Hybrid | None
    stamp: str


class RoutingStore:
    """Use one trusted path per study, plus a separate path for new-study defaults."""

    def __init__(self, path: Path, scope: str = "study") -> None:
        if scope not in {"study", "global"}:
            raise ValueError("Expected a study or new-study scope.")
        self.scope = scope
        self.path = path.absolute()
        self.marker = self.path.with_name(self.path.name + ".identity")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        try:
            if self.path.is_symlink() or self.path.parent.resolve() != self.path.parent:
                raise Hold("The routing record must stay in its own directory.")
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if self.marker.is_symlink() or (self.marker.exists() and not self.path.exists()):
                raise Hold("The saved routing record is missing. Restore both configuration files.")
            created = False
            try:
                self.path.touch(mode=0o600, exist_ok=False)
                created = True
            except FileExistsError:
                if not self.path.is_file() or self.path.stat().st_nlink != 1:
                    raise Hold("Use a regular, unlinked routing record.") from None
            db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
            try:
                db.execute("BEGIN IMMEDIATE")
                if created:
                    identity = secrets.token_hex(32)
                    self.marker.touch(mode=0o600, exist_ok=False)
                    self.marker.write_text(identity, encoding="ascii")
                    db.execute("CREATE TABLE identity (value TEXT)")
                    db.execute("INSERT INTO identity VALUES (?)", (identity,))
                    db.execute(
                        "CREATE TABLE config (scope TEXT PRIMARY KEY, rev INTEGER, choice TEXT, stamp TEXT, active TEXT)"
                    )
                    db.execute(
                        "INSERT INTO config VALUES (?,0,?,?, '')", (self.scope, '{"mode":"single"}', "single")
                    )
                    db.execute(
                        "CREATE TABLE previews (nonce TEXT PRIMARY KEY, rev INTEGER, choice TEXT, stamp TEXT, context TEXT, expires REAL)"
                    )
                    db.execute(
                        "CREATE TABLE history (seq INTEGER PRIMARY KEY, at REAL, event TEXT, revision INTEGER, details TEXT)"
                    )
                    db.execute("CREATE TABLE receipts (submission TEXT PRIMARY KEY, author TEXT)")
                    db.execute("PRAGMA user_version=1")
                    # A rejected first edit must not roll back the durable schema.
                    db.commit()
                    db.execute("BEGIN IMMEDIATE")
                if db.execute("PRAGMA user_version").fetchone()[0] != 1 or db.execute(
                    "SELECT scope FROM config"
                ).fetchall() != [(self.scope,)]:
                    raise Hold("Unexpected routing scope or format. Check the study.")
                if (
                    not self.marker.is_file()
                    or self.marker.stat().st_nlink != 1
                    or self.marker.stat().st_size != 64
                    or db.execute("SELECT value FROM identity").fetchall()
                    != [(self.marker.read_text(encoding="ascii"),)]
                ):
                    raise Hold("The routing record and identity do not match. Restore the matching pair.")
                yield db
                db.commit()
            finally:
                db.close()
        except (sqlite3.Error, OSError, ValueError) as exc:
            raise Hold("The routing record is unavailable. Check the saved study before proceeding.") from exc

    @staticmethod
    def _log(db: sqlite3.Connection, event: str, **details: Any) -> None:
        db.execute(
            "INSERT INTO history(at,event,revision,details) SELECT ?,?,rev,? FROM config",
            (time.time(), event, json.dumps(details, sort_keys=True)),
        )

    @staticmethod
    def _current(db: sqlite3.Connection) -> tuple[int, Json, str, str]:
        rev, raw, stamp, active = db.execute("SELECT rev,choice,stamp,active FROM config").fetchone()
        return rev, json.loads(raw), stamp, active

    @staticmethod
    def _resolve(value: Json, primary: Target | None, catalog: Catalog, rev: int) -> Selection:
        plan = Hybrid.resolve(value, primary, catalog)
        return Selection(rev, plan, plan.stamp if plan else "single")

    def metadata(self) -> tuple[int, str, str]:
        if not any(p.exists() or p.is_symlink() for p in (self.path, self.marker)):
            return 0, "single", ""
        with self._db() as db:
            revision, value, stamp, active = self._current(db)
            if (
                not isinstance(value, dict)
                or value.get("mode") not in {"single", "hybrid"}
                or (value.get("mode") == "single" and (stamp != "single" or len(value) != 1))
            ):
                raise Hold("Invalid routing configuration.")
            return revision, value["mode"], active

    def editor(self, primary: Target | None, catalog: Catalog) -> Json:
        with self._db() as db:
            rev, value, _, active = self._current(db)
        choices = catalog.inventory()
        current: Json | None = next(
            (
                item
                for item in choices
                if primary and (item["host"], item["model"]) == (primary.host, primary.model)
            ),
            None,
        )
        if primary and current is None:
            current = {**primary.as_dict(), "disabled": True}
        return {
            "primary": current,
            "choices": choices,
            "scope": self.scope,
            "value": value,
            "revision": rev,
            "busy": bool(active),
        }

    def preview(
        self, value: Json, *, expected: int, primary: Target | None, catalog: Catalog, context: str
    ) -> Json:
        """Trusted settings endpoint only. Context binds primary revision and handoff digest."""
        if type(expected) is not int or not context:
            raise Hold("Refresh the study before changing execution mode.")
        selected = self._resolve(value, primary, catalog, expected)
        value = selected.plan.value() if selected.plan else {"mode": "single"}
        nonce = secrets.token_urlsafe(32)
        with self._db() as db:
            rev, _, _, active = self._current(db)
            if active or rev != expected:
                raise Hold("A turn is active or settings changed. Refresh before editing.")
            db.execute("DELETE FROM previews WHERE expires<=?", (time.time(),))
            db.execute(
                "INSERT INTO previews VALUES(?,?,?,?,?,?)",
                (digest(nonce), rev, json.dumps(value), selected.stamp, digest(context), time.time() + 300),
            )
        return {
            "nonce": nonce,
            "value": value,
            "scope": self.scope,
            "primary": primary.as_dict() if primary else None,
        }

    def confirm(
        self, nonce: str, *, consent: bool, primary: Target | None, catalog: Catalog, context: str
    ) -> Selection:
        if type(nonce) is not str or not nonce:
            raise Hold("Request a fresh preview.")
        with self._db() as db:
            row = db.execute(
                "SELECT rev,choice,stamp,context,expires FROM previews WHERE nonce=?", (digest(nonce),)
            ).fetchone()
            rev, _, _, active = self._current(db)
            if not row or row[0] != rev or row[3] != digest(context) or row[4] <= time.time() or active:
                raise Hold("The preview expired, a turn started or the study changed. Review again.")
            value = json.loads(row[1])
            selected = self._resolve(value, primary, catalog, rev + 1)
            if selected.stamp != row[2] or (selected.plan and consent is not True):
                raise Hold(
                    "Confirm the exact models, provider access and study data sharing before starting Hybrid."
                )
            db.execute("UPDATE config SET rev=?,choice=?,stamp=?", (rev + 1, row[1], selected.stamp))
            db.execute("DELETE FROM previews")
            self._log(db, "settings", mode=value["mode"], stamp=selected.stamp)
            return selected

    def snapshot(self, primary: Target | None, catalog: Catalog) -> Selection:
        with self._db() as db:
            rev, value, stamp, _ = self._current(db)
        choice = self._resolve(value, primary, catalog, rev)
        if choice.stamp != stamp:
            raise Hold(
                "The primary, model identity or provider binding changed. Reconfirm Hybrid in this study."
            )
        return choice

    def initialize_new(self, defaults: RoutingStore, primary: Target | None, catalog: Catalog) -> None:
        """Call only while creating a brand-new study in the host. Never in the open/resume path."""
        if self.scope != "study" or defaults.scope != "global":
            raise Hold("Only new studies can copy global settings.")
        selected = defaults.snapshot(primary, catalog)
        self.initialize_selected(selected)

    def initialize_selected(self, selected: Selection) -> None:
        if self.scope != "study" or selected.stamp != (selected.plan.stamp if selected.plan else "single"):
            raise Hold("Invalid new study configuration.")
        with self._db() as db:
            rev, _, _, active = self._current(db)
            if rev or active or db.execute("SELECT 1 FROM history LIMIT 1").fetchone():
                raise Hold("This study already has a routing history.")
            value = selected.plan.value() if selected.plan else {"mode": "single"}
            db.execute("UPDATE config SET rev=1,choice=?,stamp=?", (json.dumps(value), selected.stamp))
            db.execute("DELETE FROM previews")
            self._log(db, "new-study", global_revision=selected.revision)

    @contextmanager
    def turn(self, selected: Selection) -> Iterator[str]:
        token = secrets.token_hex(24)
        expected_stamp = selected.plan.stamp if selected.plan else "single"
        if self.scope != "study" or expected_stamp != selected.stamp:
            raise Hold("Only a validated study can start a turn.")
        with self._db() as db:
            rev, saved, stamp, active = self._current(db)
            expected_choice = selected.plan.value() if selected.plan else {"mode": "single"}
            if (
                active
                or selected.revision != rev
                or selected.stamp != stamp
                or digest(saved) != digest(expected_choice)
            ):
                raise Hold("Another turn is active or the selected routes changed.")
            db.execute("UPDATE config SET active=?", (digest(token),))
            db.execute("DELETE FROM previews")
            self._log(db, "start")
        ok = False
        try:
            yield token
            ok = True
        finally:
            with self._db() as db:
                if self._current(db)[3] == digest(token):
                    db.execute("UPDATE config SET active=''")
                    self._log(db, "end" if ok else "hold")

    def interrupted(self) -> str:
        with self._db() as db:
            return self._current(db)[3]

    def release_interrupted(self, expected: str, *, confirmed_stopped: bool) -> None:
        """Host recovery only after the researcher reconciles runs and confirms the old worker stopped."""
        with self._db() as db:
            if not expected or confirmed_stopped is not True or self._current(db)[3] != expected:
                raise Hold("Check the interrupted worker before recovery.")
            db.execute("UPDATE config SET active=''")
            self._log(db, "reconciled")

    def check(self, token: str) -> None:
        with self._db() as db:
            if self._current(db)[3] != digest(token):
                raise Hold("The routing turn is no longer current.")

    def audit(self, token: str, stage: str, role: str, grant: Grant, category: str) -> None:
        if stage not in {"routed", "reported", "interrupted"}:
            raise Hold("Unknown routing event.")
        with self._db() as db:
            if self._current(db)[3] != digest(token):
                raise Hold("The routing turn is no longer current.")
            self._log(
                db, stage, role=role, category=category, host=grant.target.host, model=grant.expected_model
            )

    def ruling(self, token: str, key: str, verdict: str, receipt: str) -> None:
        if verdict not in ("accept", "return", "disputed") or not receipt:
            raise Hold("Invalid panel decision.")
        with self._db() as db:
            if self._current(db)[3] != digest(token):
                raise Hold("The routing turn is no longer current.")
            self._log(db, "panel", task=key, verdict=verdict, receipt=receipt)

    def history(self) -> list[Json]:
        with self._db() as db:
            return [
                {"seq": n, "at": at, "event": event, "revision": rev, **json.loads(raw)}
                for n, at, event, rev, raw in db.execute("SELECT * FROM history ORDER BY seq")
            ]

    def record_author(self, token: str, submission: str, author: Grant) -> None:
        if not submission:
            raise Hold("Missing submission revision.")
        with self._db() as db:
            if self._current(db)[3] != digest(token):
                raise Hold("The routing turn is no longer current.")
            name = digest(submission)
            known = db.execute("SELECT author FROM receipts WHERE submission=?", (name,)).fetchone()
            identities = sorted(author.fingerprints)
            if known and json.loads(known[0]) != identities:
                raise Hold("Conflicting producer identities. Reconcile the submission.")
            db.execute("INSERT OR IGNORE INTO receipts VALUES(?,?)", (name, json.dumps(identities)))

    def authors(self, keys: tuple[str, ...]) -> frozenset[str]:
        result: set[str] = set()
        with self._db() as db:
            for key in keys:
                known = db.execute(
                    "SELECT author FROM receipts WHERE submission=?", (digest(key),)
                ).fetchone()
                if not known or not key:
                    raise Hold(
                        "Unrecorded producer for this submission. Reconcile the work before independent verification."
                    )
                hashes = json.loads(known[0])
                if (
                    not isinstance(hashes, list)
                    or not hashes
                    or not all(isinstance(v, str) and len(v) == 64 for v in hashes)
                ):
                    raise Hold("Invalid author record.")
                result.update(hashes)
        return frozenset(result)
