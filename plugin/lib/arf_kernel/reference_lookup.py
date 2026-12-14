"""Resolve a bibliographic record without assigning support to the manuscript's claims."""

from __future__ import annotations

import html
import re
import unicodedata
from datetime import UTC, datetime
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit

from . import literature
from .reference_input import Entry, doi_in
from .reference_mcp import FastTrack

TIMEOUT = 6


def _text(value: Any, limit: int = 600) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]{1,250}>", " ", literature._value(value))).split())[:limit]


def _normal(value: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKD", value.casefold()) if char.isalnum())


def _objects(value: Any) -> list[dict[str, Any]]:
    return [one for one in value if isinstance(one, dict)] if isinstance(value, list) else []


def source_url(url: str) -> str:
    try:
        parts = urlsplit(url)
        if parts.scheme == "https" and parts.hostname and not parts.username and not parts.password:
            return url
    except ValueError:
        pass
    return ""


def _year(value: Any) -> str:
    text = str(value)
    return text if re.fullmatch(r"[12][0-9]{3}", text) else ""


def _crossref_years(row: dict[str, Any]) -> list[str]:
    years = []
    for field in ("published-online", "published-print", "issued", "published"):
        date = row.get(field)
        if isinstance(date, dict):
            parts = date.get("date-parts")
            if isinstance(parts, list) and parts and isinstance(parts[0], list) and parts[0]:
                years.append(_year(parts[0][0]))
    return sorted(set(years) - {""})


def _last_name(value: str) -> str:
    if "," in value:
        return _normal(value.partition(",")[0])
    words = value.split()
    return _normal(words[-1]) if words else ""


def _record(row: dict[str, Any], source: str) -> dict[str, Any]:
    doi = doi_in(_text(row.get("DOI") or row.get("doi")))
    published = source_url(_text(row.get("URL") or row.get("url") or row.get("ee")))
    update_types = [_text(update.get("type")).casefold() for update in _objects(row.get("updated-by"))]
    people: Any
    if source == "Crossref":
        people = _objects(row.get("author"))
        authors = [
            f"{_text(one.get('given'))} {_text(one.get('family') or one.get('name'))}".strip()
            for one in people
        ]
        surnames = [_normal(_text(one.get("family") or one.get("name"))) for one in people]
        years = _crossref_years(row)
    else:
        if source == "DBLP":
            people = row.get("authors")
            people = people.get("author") if isinstance(people, dict) else []
            people = [people] if isinstance(people, dict) else people
            authors = [_text(one.get("text")) for one in _objects(people)]
        else:
            people = row.get("authors")
            authors = (
                [_text(one) for one in people if isinstance(one, str)] if isinstance(people, list) else []
            )
        surnames = [_last_name(one) for one in authors]
        years = sorted(
            {
                _year(row.get(field))
                for field in (
                    "year",
                    "issued_year",
                    "issue_year",
                    "first_appeared_year",
                    "published_online_year",
                    "published_print_year",
                )
            }
            - {""}
        )
    return {
        "source": source,
        "doi": doi,
        "url": f"https://doi.org/{quote(doi, safe='/')}" if doi else published,
        "publisher_url": published,
        "title": _text(row.get("title")),
        "authors": [name for name in authors if name][:100],
        "surnames": [name for name in surnames if name][:100],
        "years": years,
        "venue": _text(row.get("container-title") or row.get("container_title") or row.get("venue")),
        "publisher": _text(row.get("publisher")),
        "type": _text(row.get("type")),
        "volume": _text(row.get("volume")),
        "number": _text(row.get("issue") or row.get("number")),
        "pages": _text(row.get("page") or row.get("pages") or row.get("article-number")),
        "retraction_alert": "retraction" in update_types or row.get("retraction_flagged") is True,
        "updates": sorted(set(update_types) - {""}),
        "abstract": _text(row.get("abstract") or row.get("abstract_snippet"), 1800),
    }


def _draft_authors(entry: Entry) -> list[str]:
    value = entry.fields.get("author", "")
    if not value or re.search(r"\b(?:et al|others)\b", value, flags=re.I):
        return []
    return [_last_name(person) for person in value.split(" and ")]


def _compare(entry: Entry, record: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    differs: list[dict[str, Any]] = []
    checked: list[str] = []
    for field in ("title", "year", "venue", "volume", "number", "pages", "authors"):
        draft: str | list[str] | None
        published: Any
        if field == "year":
            draft, published = entry.fields.get("year"), record["years"]
            matches = draft in published
        elif field == "authors":
            draft, published = _draft_authors(entry), record["surnames"]
            matches = draft == published
        else:
            named = (
                (entry.fields.get("journal") or entry.fields.get("booktitle")) if field == "venue" else None
            )
            draft, published = named or entry.fields.get(field), record[field]
            matches = bool(isinstance(draft, str) and published and _normal(draft) == _normal(published))
        if draft and published:
            checked.append(field)
            if not matches:
                differs.append(
                    {
                        "field": field,
                        "draft": (entry.fields.get("author") or draft) if field == "authors" else draft,
                        "record": record["authors"] if field == "authors" else published,
                    }
                )
    return differs, checked


def _identifies(entry: Entry, record: dict[str, Any]) -> bool:
    differences, fields = _compare(entry, record)
    if differences or "title" not in fields:
        return False
    if {"authors", "year", "venue"}.intersection(fields):
        return True
    # An IEEE-style byline can corroborate a title without guessing where an initial belongs.
    byline = {_normal(word) for word in re.findall(r"[^\W_]+", entry.fields.get("byline", ""))}
    return any(name in byline for name in record["surnames"] if len(name) >= 3)


def _pick(entry: Entry, records: list[dict[str, Any]]) -> dict[str, Any] | None:
    matches = {
        row["doi"] or row["url"]: row
        for row in records
        if (row["doi"] or row["url"]) and _identifies(entry, row)
    }
    return next(iter(matches.values())) if len(matches) == 1 else None


def _maybe_excluded(doi: str, url: str, publisher: str = "") -> bool:
    return literature.excluded_publisher(publisher, doi, url)


class Lookup:
    def __init__(self, use_fasttrack: bool) -> None:
        self.use_fasttrack = use_fasttrack
        self.fasttrack: FastTrack | None = None
        self.unavailable: set[str] = set()
        self.direct: dict[str, Any] = {}
        self.fast: dict[tuple[str, str], dict[str, Any]] = {}

    def _fast_call(self, tool: str, value: str, attempts: list[str]) -> dict[str, Any]:
        if not self.use_fasttrack or "FastTrack" in self.unavailable:
            return {}
        tag = f"FastTrack {tool}"
        try:
            if self.fasttrack is None:
                self.fasttrack = FastTrack()
            key = (tool, value)
            if key not in self.fast:
                self.fast[key] = self.fasttrack.call(tool, value)
            attempts.append(tag)
            return self.fast[key]
        except (OSError, ValueError, TypeError):
            self.unavailable.add("FastTrack")
            attempts.append(tag + " unavailable")
            return {}

    def _index(self, label: str, url: str, attempts: list[str]) -> dict[str, Any]:
        if label in self.unavailable:
            attempts.append(label + " unavailable")
            return {}
        attempts.append(label)
        if url not in self.direct:
            try:
                self.direct[url] = literature._get_json(url, timeout=TIMEOUT)
            except HTTPError as exc:
                exc.close()
                if exc.code == 404:
                    self.direct[url] = {}
                else:
                    self.unavailable.add(label)
                    attempts[-1] += " unavailable"
                return {}
            except (OSError, ValueError):
                self.unavailable.add(label)
                attempts[-1] += " unavailable"
                return {}
        data = self.direct[url]
        return data if isinstance(data, dict) else {}

    def _resolve(
        self, entry: Entry, query: str, attempts: list[str]
    ) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
        doi = entry.fields.get("doi", "")
        fast = self._fast_call("verify_reference", query, attempts)
        fast_rows = _objects(fast.get("candidates"))
        if doi:
            if isinstance(row := fast.get("record"), dict) and fast.get("registered") is True:
                record = _record(row, "FastTrack / Crossref")
                if record["doi"] == doi:
                    return record, []
            url = literature.CROSSREF_URL + "/" + quote(doi, safe="/")
            row = self._index("Crossref", url, attempts).get("message")
            if isinstance(row, dict):
                record = _record(row, "Crossref")
                if record["doi"] == doi:
                    return record, []
            return None, []
        candidates = [_record(one, "FastTrack / Crossref") for one in fast_rows[:5]]
        if match := _pick(entry, candidates):
            return match, candidates
        url = literature.CROSSREF_URL + "?" + urlencode({"query.bibliographic": query, "rows": "5"})
        indexed = self._index("Crossref", url, attempts).get("message")
        if isinstance(indexed, dict):
            candidates.extend(_record(one, "Crossref") for one in _objects(indexed.get("items"))[:5])
        if match := _pick(entry, candidates):
            return match, candidates
        title = entry.fields["title"][:280]
        url = literature.DBLP_URL + "?" + urlencode({"q": title, "format": "json", "h": 4})
        data = self._index("DBLP", url, attempts)
        try:
            candidates.extend(_record(one, "DBLP") for one in literature._rows("dblp", data)[:4])
        except (KeyError, TypeError, AttributeError):
            pass
        fast = self._fast_call("search_papers", query, attempts)
        candidates.extend(_record(one, "FastTrack search") for one in _objects(fast.get("results"))[:4])
        return _pick(entry, candidates), candidates

    def check(self, entry: Entry, cited: bool) -> dict[str, Any]:
        attempts: list[str] = []
        base: dict[str, Any] = {
            "checked_at": datetime.now(UTC).isoformat(),
            "routes": attempts,
            "bibliography": "needs-identification",
            "eligibility": "needs-official-check",
            "claim_support": "needs-source-review" if cited else "no-linked-citation",
        }
        doi, url = entry.fields.get("doi", ""), entry.fields.get("url", "")
        if _maybe_excluded(doi, url):
            return {**base, "bibliography": "excluded-before-lookup", "eligibility": "excluded-publisher"}
        if not (query := entry.query()):
            return base
        record, candidates = self._resolve(entry, query, attempts)
        if record is None:
            unique = {row["url"]: row for row in reversed(candidates) if row["url"] and row["title"]}
            unavailable = bool(attempts) and all(route.endswith(" unavailable") for route in attempts)
            return {
                **base,
                "bibliography": "ambiguous"
                if unique
                else "lookup-unavailable"
                if unavailable
                else "record-unresolved",
                "candidates": list(unique.values())[:4],
                "link": f"https://doi.org/{quote(doi, safe='/')}" if doi else source_url(url),
            }
        differences, checked = _compare(entry, record)
        if entry.fields.get("byline") and record["surnames"] and not _draft_authors(entry):
            byline = {_normal(word) for word in re.findall(r"[^\W_]+", entry.fields["byline"])}
            if not any(name in byline for name in record["surnames"] if len(name) >= 3):
                differences.append(
                    {"field": "byline", "draft": entry.fields["byline"], "record": record["authors"]}
                )
        status = (
            "details-differ"
            if differences
            else "parsed-fields-match"
            if "title" in checked
            else "identifier-resolved"
        )
        eligibility = base["eligibility"]
        if any(
            _maybe_excluded(record["doi"], link, record["publisher"])
            for link in (record["url"], record["publisher_url"])
        ):
            eligibility = "excluded-publisher"
        elif record["retraction_alert"]:
            eligibility = "retraction-alert"
        elif record["updates"]:
            eligibility = "publication-update"
        elif record["type"].casefold() in {"posted-content", "preprint"} or record["doi"].startswith(
            "10.48550/arxiv."
        ):
            eligibility = "check-preprint-or-version"
        if (
            cited
            and status != "details-differ"
            and eligibility != "excluded-publisher"
            and record["doi"]
            and not record["abstract"]
        ):
            paper = self._fast_call("get_paper", record["doi"], attempts)
            if doi_in(_text(paper.get("doi"))) == record["doi"]:
                record["abstract"] = _text(paper.get("abstract_snippet"), 1800)
        if eligibility == "excluded-publisher":
            record["abstract"] = ""
        return {
            **base,
            "bibliography": status,
            "differences": differences,
            "checked_fields": checked,
            "record": record,
            "eligibility": eligibility,
            "link": record["url"],
            "claim_support": "abstract-available-for-review"
            if cited and record["abstract"]
            else base["claim_support"],
        }
