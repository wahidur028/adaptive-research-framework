from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from arf_kernel import guard, literature
from arf_kernel.kernel import Kernel


def test_publication_discovery_deduplicates_and_filters_publisher(monkeypatch: pytest.MonkeyPatch) -> None:
    eligible = {
        "title": ["A synthetic paper"],
        "DOI": "10.1234/synthetic",
        "publisher": "Fixture publisher",
        "type": "journal-article",
        "container-title": ["Synthetic journal"],
        "published": {"date-parts": [[2024]]},
    }
    crossref: list[dict[str, Any]] = [
        eligible,
        {**eligible, "DOI": "10.3390/hidden", "title": ["Excluded title"]},
    ]
    dblp = {
        "result": {
            "hits": {
                "hit": [
                    {
                        "info": {
                            "title": "A synthetic paper",
                            "doi": "10.1234/synthetic",
                            "type": "Journal Articles",
                            "year": "2024",
                        }
                    },
                    {
                        "info": {
                            "title": "Mirrored material",
                            "type": "Journal Articles",
                            "year": "2024",
                            "ee": ["https://example.org/a", "https://www.mdpi.com/a"],
                        }
                    },
                    {"info": {"title": "An older result", "type": "Journal Articles", "year": "2020"}},
                ]
            }
        }
    }
    monkeypatch.setattr(
        literature,
        "_get_json",
        lambda url: (
            {"message": {"items": crossref}} if urlsplit(url).hostname == "api.crossref.org" else dblp
        ),
    )
    got = literature.search("synthetic paper", since=2022)
    assert [report["source"] for report in got["sources"]] == ["crossref", "dblp"]
    assert [report["excluded_publisher"] for report in got["sources"]] == [1, 1]
    assert len(got["candidates"]) == 1
    candidate = got["candidates"][0]
    assert candidate["sources"] == ["crossref", "dblp"] and candidate["venue_rank"] == "unverified"
    assert "Excluded title" not in str(got) and "Mirrored material" not in str(got)


def test_unavailable_provider_is_a_reroutable_status(monkeypatch: pytest.MonkeyPatch) -> None:
    def fetch(url: str) -> dict[str, Any]:
        if urlsplit(url).hostname == "dblp.org":
            raise ValueError("response was not JSON")
        return {"message": {"items": []}}

    monkeypatch.setattr(literature, "_get_json", fetch)
    assert [row["state"] for row in literature.search("synthetic query")["sources"]] == [
        "searched",
        "unavailable",
    ]


def test_rank_evidence_is_distinct_from_publisher_and_track() -> None:
    journal = {
        "kind": "journal-article",
        "publisher": "Fixture",
        "peer_reviewed": True,
        "publication_url": "https://example.org/paper",
        "venue": "Fixture journal",
    }
    rank = {
        "provider": "JCR",
        "url": "https://jcr.clarivate.com/fixture",
        "venue": journal["venue"],
        "year": 2024,
        "category": "Synthetic category",
        "value": "Q1",
    }
    assert literature.screen({**journal, "rank": rank}) == "ranked-primary-candidate"
    assert literature.screen({**journal, "rank": {**rank, "category": ""}}) == "peer-reviewed-rank-unverified"
    assert literature.screen({**journal, "rank": rank, "publisher": "MDPI AG"}) == "excluded-publisher"
    assert literature.screen({"kind": "preprint"}) == "preprint-lead"
    conference = {
        **journal,
        "kind": "proceedings-article",
        "track": "main",
        "rank": {
            "provider": "ICORE",
            "url": "https://portal.core.edu.au/conf-ranks/",
            "venue": journal["venue"],
            "year": 2024,
            "value": "A*",
        },
    }
    assert literature.screen(conference) == "ranked-primary-candidate"
    assert literature.screen({**conference, "track": "workshop"}) == "peer-reviewed-rank-unverified"


def test_study_webfetch_refuses_direct_excluded_publications(tmp_path: Path) -> None:
    Kernel.create(tmp_path, "Literature study")
    for url in (
        "https://www.mdpi.com/article",
        "https://doi.org/10.3390/test",
        "https://www.preprints.org/paper",
    ):
        assert (
            guard.decide({"cwd": str(tmp_path), "tool_name": "WebFetch", "tool_input": {"url": url}})[0]
            == "deny"
        )
    assert (
        guard.decide(
            {
                "cwd": str(tmp_path),
                "tool_name": "WebFetch",
                "tool_input": {"url": "https://example.org/mdpi.com"},
            }
        )[0]
        == "allow"
    )
