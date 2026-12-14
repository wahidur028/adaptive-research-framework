"""Settings callbacks to run inside the host's authenticated, locked settings transaction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .arf018 import primary_for_tools
from .models import Hold, Target
from .policy import Catalog, digest
from .state import RoutingStore, Selection


@dataclass(frozen=True, slots=True)
class Settings:
    store: RoutingStore
    catalog: Catalog
    scope_id: str
    context: str
    primary: Target | None
    display: dict[str, str] | None

    @classmethod
    def from_host(
        cls,
        store: RoutingStore,
        catalog: Catalog,
        *,
        scope_id: str,
        context: str,
        choice: Any,
    ) -> Settings:
        """Use fresh server data on every read and save. Never take choice or catalog from the client."""
        if not context or not scope_id:
            raise Hold("Bind this form to the study and its current assistant selection.")
        primary = primary_for_tools(choice)
        display = None
        if getattr(choice, "host", None):
            display = {
                "host": choice.host,
                "model": getattr(choice, "model", ""),
                "mode": getattr(choice, "mode", "") or "",
            }
        return cls(store, catalog, scope_id, context, primary, display)

    def form(self) -> dict[str, Any]:
        form = self.store.editor(self.primary, self.catalog)
        if self.primary is None and self.display:
            form["primary"] = {**self.display, "disabled": True}
        bindings = sorted(
            self.catalog.require(Target(item["host"], item["model"])).stamp for item in form["choices"]
        )
        form["expected"] = digest([self.scope_id, self.context, form, bindings, self.catalog.local_only])
        return form

    def save(self, *, expected: str, value: dict[str, Any], consent: bool) -> Selection:
        """Receive only the confirmed editor payload. Use with the existing researcher-session/CSRF guard."""
        current = self.form()
        if expected != current["expected"] or current["busy"]:
            raise Hold("The study, model inventory or assignment changed. Refresh and review again.")
        if type(value) is not dict:
            raise Hold("Invalid execution settings.")
        if value.get("mode") == "hybrid" and consent is not True:
            raise Hold("Review and authorize provider access first.")
        preview = self.store.preview(
            value, expected=current["revision"], primary=self.primary, catalog=self.catalog, context=expected
        )
        return self.store.confirm(
            preview["nonce"], consent=consent, primary=self.primary, catalog=self.catalog, context=expected
        )
