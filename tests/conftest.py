import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "unit"))


@pytest.fixture(autouse=True)
def _own_home(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """No test may write the list of known projects into the real home folder."""
    monkeypatch.setenv("ARF_HOME", str(tmp_path_factory.mktemp("arf-home")))
    # Existing workflow scenarios simulate an explicitly configured host. First-run tests remove this setting.
    monkeypatch.setenv("ARF_DEFAULT_ASSISTANT", "claude")


@pytest.fixture(autouse=True)
def _no_real_libraries(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """No test may download a real skill library. A test that needs further libraries names its own list."""
    empty = tmp_path_factory.mktemp("libraries") / "libraries.json"
    empty.write_text('{"libraries": []}', encoding="utf-8")
    monkeypatch.setenv("ARF_LIBRARIES", str(empty))
