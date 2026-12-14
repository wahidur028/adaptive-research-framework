"""Look up published-work candidates and apply the study's publisher exclusion."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any
from urllib.parse import unquote, urlencode, urlsplit
from urllib.request import Request, urlopen

from .kernel import KernelError

SOURCES = ("crossref", "crossref-journals", "crossref-proceedings", "dblp")
DEFAULT_SOURCES = ("crossref", "dblp")
CROSSREF_URL = "https://api.crossref.org/works"
DBLP_URL = "https://dblp.org/search/publ/api"
DOI = re.compile(r"\b(10\.\d{4,9}/[^\s<>]+)", re.IGNORECASE)
EXCLUDED_DOMAINS = ("mdpi.com", "mdpi-res.com", "preprints.org", "sciforum.net")


def _doi(text: str) -> str:
    found = DOI.search(unquote(text))
    return found[1].casefold() if found else ""


def excluded_publisher(publisher: str = "", doi: str = "", url: str = "") -> bool:
    """Identify the configured exclusion even if an index links to a mirror."""
    name = " ".join(re.findall(r"[a-z0-9]+", publisher.casefold()))
    if re.search(r"\bmdpi\b|\bmultidisciplinary digital publishing institute\b", name):
        return True
    if _doi(doi).startswith("10.3390/") or _doi(url).startswith("10.3390/"):
        return True
    try:
        domain = (urlsplit(url).hostname or "").rstrip(".").casefold()
    except ValueError:
        return False
    return any(domain == suffix or domain.endswith("." + suffix) for suffix in EXCLUDED_DOMAINS)


def _url(source: str, query: str, limit: int, year: int | None, venue: str) -> str:
    if source == "dblp":
        return DBLP_URL + "?" + urlencode({"q": f"{query} {venue}".strip(), "format": "json", "h": limit})
    kind = "journal-article" if source == "crossref-journals" else "proceedings-article"
    filters = "type:journal-article,type:proceedings-article" if source == "crossref" else f"type:{kind}"
    if year is not None:
        filters += f",from-pub-date:{year}-01-01"
    fields = {
        "query.bibliographic": query,
        "filter": filters,
        "rows": str(limit),
        "select": "DOI,title,publisher,container-title,type,published,URL",
    }
    if venue:
        fields["query.container-title"] = venue
    return CROSSREF_URL + "?" + urlencode(fields)


def _get_json(url: str, *, timeout: float = 14) -> dict[str, Any]:
    request = Request(
        url, headers={"Accept": "application/json", "User-Agent": "Adaptive Research Framework"}
    )
    with urlopen(request, timeout=timeout) as response:
        payload = response.read(3 * 1024 * 1024 + 1)
    if len(payload) > 3 * 1024 * 1024:
        raise ValueError("index response exceeded its size limit")
    if payload.lstrip().startswith(b"<"):
        raise ValueError("the index returned a web page instead of publication data")
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError("unexpected index response")
    return data


def _value(value: Any) -> str:
    if isinstance(value, list):
        value = value[0] if value else ""
    return value.strip() if isinstance(value, str) else ""


def _rows(source: str, found: dict[str, Any]) -> list[dict[str, Any]]:
    if source != "dblp":
        rows = found["message"]["items"]
        if not isinstance(rows, list):
            raise ValueError("unexpected publication records")
        return rows
    hits = found["result"]["hits"].get("hit", [])
    if isinstance(hits, dict):
        hits = [hits]
    return [hit["info"] for hit in hits if isinstance(hit, dict) and isinstance(hit.get("info"), dict)]


def _lookup(
    source: str, query: str, limit: int, since: int | None, venue: str
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    url = _url(source, query, limit, since, venue)
    report: dict[str, Any] = {"source": source, "url": url, "screened": 0, "excluded_publisher": 0}
    try:
        rows = _rows(source, _get_json(url))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {**report, "state": "unavailable", "detail": str(exc)[:180]}, []
    results = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        report["screened"] += 1
        publisher = _value(row.get("publisher"))
        link = _value(row.get("URL") or row.get("ee") or row.get("url"))
        doi = _doi(_value(row.get("DOI") or row.get("doi")) or link)
        editions = row.get("ee")
        if excluded_publisher(publisher, doi, link) or (
            isinstance(editions, list)
            and any(excluded_publisher(url=_value(edition)) for edition in editions)
        ):
            report["excluded_publisher"] += 1
            continue
        title = re.sub(r"<[^>]+>", "", _value(row.get("title")))
        kind = _value(row.get("type"))
        if not title or kind not in (
            "journal-article",
            "proceedings-article",
            "Journal Articles",
            "Conference and Workshop Papers",
        ):
            continue
        date = row.get("published")
        parts = date.get("date-parts", []) if isinstance(date, dict) else []
        year_value = parts[0][0] if parts and isinstance(parts[0], list) and parts[0] else row.get("year")
        year = int(str(year_value)) if re.fullmatch(r"\d{4}", str(year_value)) else None
        if since is not None and (year is None or year < since):
            continue
        results.append(
            {
                "title": title,
                "doi": doi,
                "year": year,
                "venue": _value(row.get("container-title") or row.get("venue")),
                "publisher": publisher,
                "kind": kind,
                "link": f"https://doi.org/{doi}" if doi else link,
                "sources": [source],
                "review_status": "verify on publisher or proceedings site",
                "venue_rank": "unverified",
            }
        )
    return {**report, "state": "searched", "candidates": len(results)}, results


def search(
    query: str,
    sources: tuple[str, ...] = DEFAULT_SOURCES,
    limit: int = 20,
    since: int | None = None,
    venue: str = "",
) -> dict[str, Any]:
    query = " ".join(query.split())
    if not 2 <= len(query) <= 350:
        raise KernelError("Use a literature search query between 2 and 350 characters.")
    if not 1 <= limit <= 50 or (since is not None and not 1800 <= since <= datetime.now(UTC).year):
        raise KernelError("Choose 1 to 50 records per source and a valid publication year.")
    venue = " ".join(venue.split())
    if len(venue) > 200:
        raise KernelError("Use a venue name of up to 200 characters.")
    reports = []
    candidates: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        search_tasks = [
            pool.submit(_lookup, one, query, limit, since, venue) for one in dict.fromkeys(sources)
        ]
        for task in search_tasks:
            report, rows = task.result()
            reports.append(report)
            for row in rows:
                key = row["doi"] or f"{row['title'].casefold()}|{row['year']}|{row['venue'].casefold()}"
                if key in candidates:
                    candidates[key]["sources"].extend(row["sources"])
                else:
                    candidates[key] = row
    return {
        "query": query,
        "searched_at": datetime.now(UTC).isoformat(),
        "since": since,
        "requested_venue": venue,
        "sources": reports,
        "candidates": list(candidates.values()),
        "verification": "Verify article type, peer review, publisher and venue rank on their authoritative records before using a candidate as evidence.",
    }


def _host(url: str) -> str:
    try:
        parts = urlsplit(url)
        return (parts.hostname or "").casefold() if parts.scheme == "https" and not parts.username else ""
    except ValueError:
        return ""


def screen(record: dict[str, Any]) -> str:
    """Check the declared evidence and ranking fields. The sources still require reading."""
    publication = _value(record.get("publication_url"))
    if excluded_publisher(_value(record.get("publisher")), _value(record.get("doi")), publication) or (
        excluded_publisher(url=_value(record.get("link")))
    ):
        return "excluded-publisher"
    if record.get("kind") == "preprint":
        return "preprint-lead"
    if (
        record.get("peer_reviewed") is not True
        or not _host(publication)
        or not _value(record.get("publisher"))
    ):
        return "needs-publication-verification"
    rank = record.get("rank")
    if (
        not isinstance(rank, dict)
        or not isinstance(rank.get("year"), int)
        or not 1990 <= rank["year"] <= datetime.now(UTC).year
    ):
        return "peer-reviewed-rank-unverified"
    if _value(rank.get("venue")).casefold() != _value(record.get("venue")).casefold() or not _value(
        record.get("venue")
    ):
        return "peer-reviewed-rank-unverified"
    host = _host(_value(rank.get("url")))
    if (
        record.get("kind") == "proceedings-article"
        and record.get("track") == "main"
        and rank.get("provider") in ("CORE", "ICORE")
        and rank.get("value") == "A*"
        and (host == "core.edu.au" or host.endswith(".core.edu.au"))
    ):
        return "ranked-primary-candidate"
    if (
        record.get("kind") == "journal-article"
        and rank.get("value") == "Q1"
        and _value(rank.get("category"))
        and (
            (rank.get("provider") == "JCR" and (host == "clarivate.com" or host.endswith(".clarivate.com")))
            or (rank.get("provider") == "SJR" and host in ("www.scimagojr.com", "scimagojr.com"))
        )
    ):
        return "ranked-primary-candidate"
    return "peer-reviewed-rank-unverified"
