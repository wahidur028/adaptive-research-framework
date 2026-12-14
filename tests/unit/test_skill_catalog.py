import hashlib
import json
from pathlib import Path

import pytest
from test_web import _app, _get, _post

from arf_kernel import cli, home, packs, skill_catalog
from arf_kernel.kernel import Kernel


@pytest.fixture
def reviewed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    text = "# A reviewed text guide\n"
    digest = hashlib.sha256(text.encode()).hexdigest()
    path = tmp_path / "source-catalog.json"
    path.write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "id": "origin",
                        "kind": "github",
                        "title": "Origin",
                        "repo": "example/repo",
                        "revision": "a" * 40,
                        "url": "https://github.com/example/repo",
                        "licence": "MIT",
                    }
                ],
                "skills": [
                    {
                        "id": "method",
                        "source": "origin",
                        "title": "Method",
                        "entry": "method/SKILL.md",
                        "phases": ["idea"],
                        "files": {"method/SKILL.md": digest},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    calls: list[str] = []

    def read(url: str, expected: str) -> str:
        assert expected == digest
        calls.append(url)
        return text

    monkeypatch.setattr(skill_catalog, "CATALOG", path)
    monkeypatch.setattr(skill_catalog, "_read_text", read)
    return calls


def test_optional_skill_caches_and_installs_separately(reviewed: list[str]) -> None:
    app, session = _app()
    catalog = _get(app, session, "/api/skills")["catalog"]
    assert not catalog["skills"][0]["cached"] and not catalog["skills"][0]["selected"] and not reviewed
    seen = _post(app, session, "/api/skills/choose", {"id": "method", "action": "download"})
    assert seen["skills"][0]["cached"] and not seen["skills"][0]["selected"] and len(reviewed) == 1
    seen = _post(app, session, "/api/skills/choose", {"id": "method", "action": "install"})
    assert seen["skills"][0]["selected"] and len(reviewed) == 1
    _post(app, session, "/api/skills/source", {"id": "origin", "on": False})
    with pytest.raises(packs.PackError, match="switched off"):
        skill_catalog.choose("method", "install")
    assert len(reviewed) == 1 and skill_catalog.status()["skills"][0]["cached"]


def test_required_skill_uses_one_text_in_a_confirmed_study(
    tmp_path: Path, reviewed: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    study = tmp_path / "study"
    study.mkdir()
    monkeypatch.chdir(study)
    k = Kernel.create(study, "Focused study")
    home.remember(study)
    args = ["--as", "research-team", "skills", "show", "method", "--required", "Check the missing method."]
    assert cli.main(args) == 1 and not reviewed
    k.brief_propose("research-lead", {"goal": "Check a method with a ready brief."})
    k.brief_confirm(1)
    assert cli.main(args) == 0 and len(reviewed) == 1
    assert "Read this reviewed text file" in capsys.readouterr().out
    assert k.state().skills_used["method"]["commit"] == "a" * 40
    assert not skill_catalog.selected("method")
    assert not any((home.home() / "skill-text").rglob("*.py"))


def test_repository_catalog_covers_the_reviewed_sources() -> None:
    assert len(skill_catalog.status()["sources"]) == 8
    assert all(row["files"] for row in skill_catalog.status()["skills"])


def test_download_rejects_changed_bytes(monkeypatch: pytest.MonkeyPatch) -> None:
    from io import BytesIO

    class Response(BytesIO):
        def geturl(self) -> str:
            return "https://raw.githubusercontent.com/example/repo/HEAD/SKILL.md"

    monkeypatch.setattr(skill_catalog, "urlopen", lambda *args, **kwargs: Response(b"Changed upstream"))
    with pytest.raises(packs.PackError, match="differs from the reviewed copy"):
        skill_catalog._read_text("https://raw.githubusercontent.com/example/repo/HEAD/SKILL.md", "0" * 64)
