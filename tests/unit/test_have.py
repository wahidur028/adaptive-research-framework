"""Before anything is downloaded, the system looks whether it is on the computer already (owner, 2 Dec 2026)."""

import subprocess
import sys
from pathlib import Path

import pytest
from test_kernel import _through

from arf_kernel import have
from arf_kernel.kernel import Kernel

ARF = [sys.executable, str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf")]
MISSING = "no-such-package-arf"


@pytest.fixture
def cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Hugging Face cache with one complete model, one dataset and one model whose download broke off."""
    hub = tmp_path / "hub"
    for folder, file in (("models--org--small-model", "config.json"), ("datasets--org--questions", "data.csv"),
                         ("models--org--half", "config.json")):  # fmt: skip
        (hub / folder / "snapshots" / "abc123").mkdir(parents=True)
        (hub / folder / "blobs").mkdir()
        (hub / folder / "blobs" / "blob1").write_bytes(b"x" * 2048)
        (hub / folder / "snapshots" / "abc123" / file).write_text("{}", encoding="utf-8")
    (hub / "models--org--half" / "blobs" / "blob2.incomplete").write_bytes(b"x")
    (hub / "models--org--empty" / "snapshots").mkdir(parents=True)
    monkeypatch.setenv("HF_HUB_CACHE", str(hub))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return hub


def test_names_are_compared_as_pip_compares_them() -> None:
    assert (
        have.name_of("Scikit_Learn")
        == have.name_of("scikit-learn")
        == have.name_of("scikit.learn")
        == "scikit-learn"
    )


@pytest.mark.parametrize(
    ("version", "wanted", "answer"),
    [
        ("2.3.1", "", True),
        ("2.3.1", ">=2.1", True),
        ("2.3.1", ">=2.1,<3", True),
        ("2.3.1", ">=2.4", False),
        ("2.3.1", "==2.3.1", True),
        ("2.3", "==2.3.0", True),
        ("2.3.1", "!=2.3.1", False),
        ("2.3.1", "<2", False),
        ("2.3.1", "~=2.3", None),
        ("2.3.1+cu121", ">=2", None),
        ("2.3.1", ">=2.dev0", None),
    ],
)
def test_a_version_is_compared_or_said_to_be_unclear(version: str, wanted: str, answer: bool | None) -> None:
    assert have.fits(version, wanted) is answer


def test_the_packages_of_this_python_are_found() -> None:
    found = have.installed(sys.executable)
    assert found is not None and "pytest" in found
    assert have.installed("/no/such/python") is None


@pytest.mark.parametrize(
    "command",
    [
        "pip install pytest",
        "pip3 install pytest",
        "python3 -m pip install pytest",
        "python3 -m pip install 'pytest>=7'",
        "pip install -q pytest",
        "pip install pytest && pip install pytest",
    ],
)
def test_an_install_of_what_is_here_already_is_refused_with_the_reason(command: str, tmp_path: Path) -> None:
    seen = have.check(command, tmp_path)
    assert (
        "on this computer already: pytest" in seen["refuse"] and "No download is necessary" in seen["refuse"]
    )
    assert "--upgrade" in seen["refuse"] and "--force-reinstall" in seen["refuse"], (
        "the refusal names the way on"
    )


@pytest.mark.parametrize(
    ("command", "note"),
    [
        (
            f"pip install pytest {MISSING}",
            f"Already on this computer: pytest {{v}}. Not on this computer yet: {MISSING}.",
        ),
        (
            "pip install 'pytest>=999'",
            "Installed in a version that does not fit: pytest {v}. An upgrade is necessary.",
        ),
        ("pip install --upgrade pytest", "Already on this computer: pytest {v}."),
        ("pip install --force-reinstall pytest", "Already on this computer: pytest {v}."),
        ("pip install -t ./lib pytest", "Already on this computer: pytest {v}."),
        ("pip install 'pytest~=9.0'", "Already on this computer: pytest {v}."),
        ("cd code && pip install pytest && python train.py", "Already on this computer: pytest {v}."),
        ("pip install pytest ./local-package", "Already on this computer: pytest {v}."),
        ("pip install pytest git+https://example.org/x.git", "Already on this computer: pytest {v}."),
    ],
)
def test_a_command_that_is_more_than_a_repeat_is_not_refused(command: str, note: str, tmp_path: Path) -> None:
    version = (have.installed(sys.executable) or {})["pytest"]
    seen = have.check(command, tmp_path)
    assert seen["refuse"] == "" and seen["note"] == note.format(v=version)


@pytest.mark.parametrize(
    "command",
    [
        "python train.py",
        f"pip install {MISSING}",
        ".venv/bin/pip install pytest",
        "pip install -r no-such-file.txt",
        "pip install",
        "echo pip install pytest",
        "pip install 'unclosed",
        "",
    ],
)
def test_a_command_that_the_check_cannot_judge_passes_in_silence(command: str, tmp_path: Path) -> None:
    assert have.check(command, tmp_path) == {"refuse": "", "note": ""}


def test_a_requirements_file_is_read(tmp_path: Path) -> None:
    (tmp_path / "requirements.txt").write_text(
        "# for the study\npytest>=7  # tests\n\nmypy\n", encoding="utf-8"
    )
    assert "pytest" in have.check("pip install -r requirements.txt", tmp_path)["refuse"]
    (tmp_path / "requirements.txt").write_text(f"pytest\n{MISSING}==1.0\n", encoding="utf-8")
    seen = have.check("pip install -r requirements.txt", tmp_path)
    assert seen["refuse"] == "" and f"Not on this computer yet: {MISSING}." in seen["note"]
    (tmp_path / "requirements.txt").write_text("pytest\n-e .\n", encoding="utf-8")
    assert have.check("pip install -r requirements.txt", tmp_path)["refuse"] == "", (
        "a line that cannot be read"
    )


def test_an_environment_that_exists_is_asked_itself(tmp_path: Path) -> None:
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").symlink_to(sys.executable)
    assert "pytest" in have.check(".venv/bin/pip install pytest", tmp_path)["refuse"]


def test_downloaded_models_and_datasets_are_found(cache: Path) -> None:
    found = {m["name"]: m for m in have.models()}
    assert set(found) == {"org/small-model", "org/questions", "org/half"}, (
        "a folder without a snapshot does not count"
    )
    assert found["org/questions"]["kind"] == "dataset" and found["org/small-model"]["kind"] == "model"
    assert found["org/small-model"]["bytes"] == 2048 and found["org/small-model"]["complete"] is True
    assert found["org/half"]["complete"] is False
    assert found["org/small-model"]["files"] == ["config.json"]


def test_a_download_of_a_model_that_is_here_is_refused(cache: Path, tmp_path: Path) -> None:
    for command in ("huggingface-cli download org/small-model", "hf download org/small-model",
                    "hf download ORG/Small-Model config.json"):  # fmt: skip
        seen = have.check(command, tmp_path)
        assert "org/small-model" in seen["refuse"].lower() and "Hugging Face cache" in seen["refuse"], command
    for command in (
        "hf download org/other-model",
        "hf download org/half",  # the earlier download broke off: let it finish
        "hf download org/small-model weights.bin",  # a file that is not here yet
        "hf download org/small-model --revision v2",
        "hf download org/small-model --force-download",
        "HF_HOME=/tmp/other hf download org/small-model",
        "hf download org/small-model && python run.py",
    ):
        assert have.check(command, tmp_path)["refuse"] == "", command


def test_the_command_answers_for_packages_and_models(cache: Path, tmp_path: Path) -> None:
    out = subprocess.run([*ARF, "have", "pytest", MISSING, "org/small-model", "org/half"], cwd=tmp_path,
                         capture_output=True, text=True, check=False)  # fmt: skip
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    assert lines[0].startswith("pytest: installed, version ") and lines[0].endswith(
        "Do not download it again."
    )
    assert lines[1] == f"{MISSING}: not on this computer."
    assert lines[2].startswith("org/small-model: on this computer (") and "Hugging Face cache" in lines[2]
    assert "the download is not complete" in lines[3]
    everything = subprocess.run([*ARF, "have"], cwd=tmp_path, capture_output=True, text=True, check=False)
    assert "org/small-model (model," in everything.stdout and "org/questions (dataset," in everything.stdout
    assert sorted(p.name for p in tmp_path.iterdir()) == ["hub"], "the command writes nothing"


def test_a_reservation_is_refused_noted_or_passed(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    k.runs_set("ask")

    def reserve(command: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([*ARF, "--as", "coding-team", "job", "reserve", "0", command, "--expect", "it installs"],
                              cwd=tmp_path, capture_output=True, text=True, check=False)  # fmt: skip

    before = len(Kernel.open(tmp_path).state().jobs)
    refused = reserve("pip install pytest")
    assert refused.returncode != 0 and "on this computer already: pytest" in refused.stderr
    assert len(Kernel.open(tmp_path).state().jobs) == before, "a refused reservation is not in the record"
    noted = reserve(f"pip install pytest {MISSING}")
    assert noted.returncode == 0 and "reserved" in noted.stdout
    assert f"Not on this computer yet: {MISSING}." in noted.stdout
    assert "When the researcher has allowed it" in noted.stdout
    plain = reserve("python train.py")
    assert plain.returncode == 0 and "Already on this computer" not in plain.stdout
    k.runs_set("auto")
    free = reserve("python eval.py")
    assert "The researcher lets runs start without asking" in free.stdout and "arf job start J" in free.stdout
    assert "When the researcher has allowed it" not in free.stdout, (
        "the hint follows what the researcher chose"
    )


def test_the_machine_report_tells_the_lead_to_look_first(cache: Path, tmp_path: Path) -> None:
    out = subprocess.run([*ARF, "machine"], cwd=tmp_path, capture_output=True, text=True, check=False).stdout
    assert "Models and datasets downloaded already: " in out and "org/small-model" in out
    assert "arf have NAME" in out and "do not make a new environment or a new cache folder" in out
