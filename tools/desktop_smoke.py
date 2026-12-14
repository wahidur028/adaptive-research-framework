"""Exercise a native desktop archive without registrations, subscriptions or real study data.

Run python tools/desktop_smoke.py from a clean checkout to build and test the host package.
An optional archive must match that same checkout. Only the installed kernel handles requests.
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import platform
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import tomllib
import zipfile
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
HOST = {"Linux": "linux", "Darwin": "macos", "Windows": "windows"}[platform.system()]
LOOPBACK = "127.0.0.1"
MODELS = ("lead:7b", "writer:2b", "verify:8b")
PLAN = {
    "mode": "hybrid",
    "specialist": {"host": "ollama", "model": MODELS[1]},
    "verification": {"host": "ollama", "model": MODELS[2]},
}


def unpack(folder: Path, archive: Path | None) -> tuple[Path, str]:
    """Verify the complete archive and SHA-256 inventory before running any packaged code."""
    sys.path.insert(0, str(ROOT / "tools"))
    import package_release as package

    _, suffix, launcher, *_ = package.PLATFORMS[HOST]
    root = folder / f"arf-{VERSION}"
    if archive is None:
        subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/package_release.py"), str(folder), "--target", HOST],
            cwd=ROOT,
            check=True,
            timeout=90,
        )
        archive = folder / f"{root.name}-{HOST}.{suffix}"
    expected = package.source_files()
    expected[launcher] = package.launcher_for(HOST)
    expected["PLATFORM.md"] = package.platform_readme(HOST), 0o644
    manifest = {
        "version": VERSION,
        "target": HOST,
        "launcher": launcher,
        "files": {key: hashlib.sha256(content).hexdigest() for key, (content, _) in expected.items()},
    }
    pending = {f"{root.name}/{key}" for key in (*expected, "PACKAGE-MANIFEST.json")}

    def extract(name, mode, size, stream):
        if name not in pending:
            raise ValueError(f"Unexpected or duplicate archive entry {name}")
        pending.remove(name)
        relative = name.split("/", 1)[1]
        if relative == "PACKAGE-MANIFEST.json":
            if mode != 0o644 or size > 4_000_000:
                raise ValueError("Invalid manifest size or mode")
            content = stream.read()
            if json.loads(content) != manifest:
                raise ValueError("Incorrect package inventory, target, version or checksum")
        else:
            original, permissions = expected[relative]
            if size != len(original) or mode != permissions:
                raise ValueError(f"Unexpected size or mode at {name}")
            content = stream.read()
            if content != original:
                raise ValueError(f"Package differs from this checkout at {name}")
        output = root / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(content)
        if os.name != "nt":
            output.chmod(mode)

    if HOST == "linux":
        with tarfile.open(archive, "r:gz") as bundle:
            for member in bundle:
                if not member.isfile():
                    raise ValueError("Expected regular files only")
                with bundle.extractfile(member) as stream:
                    extract(member.name, member.mode, member.size, stream)
    else:
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.infolist():
                mode = member.external_attr >> 16
                if not stat.S_ISREG(mode):
                    raise ValueError("Expected regular files only")
                with bundle.open(member) as stream:
                    extract(member.filename, stat.S_IMODE(mode), member.file_size, stream)
    if pending:
        raise ValueError(f"Missing archive entries {sorted(pending)}")
    return root, launcher


class LocalModel(BaseHTTPRequestHandler):
    """Only implement local inventory and the two-turn diagnostic exchange."""

    def log_message(self, *_args):
        pass

    def answer(self, data):
        if self.path == "/api/tags":
            return {"models": [{"model": name} for name in MODELS]}
        if self.path == "/api/show":
            return {"capabilities": ["completion", "tools"]}
        assert self.path == "/v1/chat/completions" and data["model"] in MODELS
        messages = data["messages"]
        match = re.search("with value ([0-9a-f]+)", messages[0]["content"])
        assert match and messages[0]["role"] == "user"
        message = {"role": "assistant"}
        if len(messages) == 1:
            function = {"name": "echo_check", "arguments": json.dumps({"value": match[1]})}
            message["tool_calls"] = [{"type": "function", "id": "item1", "function": function}]
            reason = "tool_calls"
        else:
            assert len(messages) == 3 and messages[-1]["role"] == "tool"
            assert json.loads(messages[-1]["content"]) == {"value": match[1]}
            message["content"] = match[1]
            reason = "stop"
        return {"model": data["model"], "choices": [{"message": message, "finish_reason": reason}]}

    def do_GET(self):
        size = int(self.headers.get("Content-Length", "0"))
        assert 0 <= size <= 65536 and "Authorization" not in self.headers
        body = json.dumps(self.answer(json.loads(self.rfile.read(size) or b"{}"))).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_POST = do_GET


@contextmanager
def running(server):
    with server:
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join(5)


def exercise(first: bool) -> None:
    """Run in a fresh interpreter on each installation. Never import from src or a user site."""
    profile = Path.home()
    assert profile == Path.cwd() and profile.name == "Test User" and "ARF_HOME" not in os.environ
    base = profile / ".adaptive-research-framework"
    library = (base / "versions" / VERSION if HOST == "windows" else base / "app") / "plugin/lib"
    sys.path.insert(0, str(library))
    from arf_kernel import __version__, checklist, continuity, home, web

    assert home.home() == base and __version__ == VERSION
    assert Path(web.__file__).resolve().is_relative_to(library.resolve())
    # The CLI correctly refuses to issue browser credentials on a pipe.
    # Start the same HTTP server here and perform a real, single-use local login.
    server, app = web.make_server(0, which=lambda _: None, claude="", codex="")
    headers = {"Content-Type": "application/json", "Origin": f"http://{LOOPBACK}:{app.port}"}

    def request(method, url, data=None):
        with closing(http.client.HTTPConnection(LOOPBACK, app.port, timeout=20)) as client:
            client.request(method, url, body=json.dumps(data) if data is not None else None, headers=headers)
            response = client.getresponse()
            return response.status, response.headers, response.read()

    def post(route="/api/routing", expected_status=200, **data):
        status, _, body = request("POST", route, data)
        assert status == expected_status, (route, status, body[:350])
        return json.loads(body)

    with running(server):
        post(expected_status=401, action="view", path="")
        status, response, _ = request("GET", "/login?key=" + app.login_key())
        assert status == 303
        headers["Cookie"] = response["Set-Cookie"].split(";")[0]
        status, _, body = request("GET", "/api/overview")
        assert status == 200
        overview = json.loads(body)
        assert overview["version"] == VERSION
        if first:
            assert not overview["assistant"] and not overview["model"] and not overview["studies"]
            initial = post(action="view", path="")
            assert initial["value"] == {"mode": "single"} and not initial["primary"]
            assert not initial["choices"] and not initial["errors"]
            post("/api/new-study", expected_status=400, name="No assistant selected")
            post(
                "/api/settings",
                assistant="ollama",
                model=MODELS[0],
                mode="tools",
                port=int(os.environ["ARF_OLLAMA_PORT"]),
                skills_updates="manual",
            )
            rows = post(action="discover", path="", host="ollama")["models"]
            assert {row["model"] for row in rows} == set(MODELS)
            for row in rows:
                approval = dict(action="approve", host="ollama", model=row["model"], expected=row["expected"])
                post(expected_status=409, consent=False, **approval)
                post(consent=True, **approval)
            revision = post(action="view", path="")["expected"]
            post(action="save", path="", value=PLAN, expected=revision, consent=True)
            path = post("/api/new-study", name="Desktop smoke study")["path"]
            with continuity.closing_kernel(path) as kernel:
                assert (
                    checklist.add(kernel, checklist.USER, "Review the draft", owner="writing-team")[0] == "T1"
                )
                (kernel.root / "draft.md").write_text("Draft α", encoding="utf-8")
            app.chats._add(path, [{"who": "you", "text": "Keep this history"}])
        else:
            assert overview["assistant"] == "ollama" and overview["model"] == MODELS[0]
            assert overview["settings"]["skills_updates"] == "manual"
            assert len(overview["studies"]) == 1 and overview["studies"][0]["has_history"]
        assert len(home.known()) == 1
        path = str(next(iter(home.known())))
        assert Path(path).resolve().is_relative_to(profile.resolve())
        for scope in ("", path):
            view = post(action="view", path=scope)
            assert view["value"] == PLAN and len(view["choices"]) == 3 and not view["errors"]
        with continuity.closing_kernel(path) as kernel:
            assert kernel.store.verify().ok
            assert continuity.route(kernel)["pin"]["model"] == MODELS[0]
            assert checklist._row(checklist.board(kernel), "T1")["status"] == "pending"
            assert (kernel.root / "draft.md").read_text(encoding="utf-8") == "Draft α"
        assert app.chats.read(path, 0)["entries"][0]["text"] == "Keep this history"


def install_twice(folder: Path, package: Path, launcher: str, port: int) -> None:
    profile = folder / "Test User"
    profile.mkdir(mode=0o700)
    base = profile / ".adaptive-research-framework"
    appdata = profile / "AppData/Roaming"
    programs = appdata / "Microsoft/Windows/Start Menu/Programs"
    programs.mkdir(parents=True)
    libraries = profile / "libraries.json"
    libraries.write_text('{"libraries":[]}', encoding="utf-8")
    env = {
        key: os.environ[key] for key in ("SystemRoot", "WINDIR", "COMSPEC", "PATHEXT") if key in os.environ
    }
    paths = [Path(sys.executable).parent]
    if HOST == "windows":
        paths.append(Path(env["SystemRoot"]) / "System32")
        cmd = [env["COMSPEC"], "/d", "/c"]
        installer = [*cmd, ".\\" + launcher]
        arf = [*cmd, r".\.adaptive-research-framework\arf.cmd"]
    else:
        paths.extend(["/usr/bin", "/bin"])
        installer = ["./" + launcher]
        arf = [str(profile / ".local/bin/arf")]
    env.update(
        PATH=os.pathsep.join(map(str, paths)),
        HOME=str(profile),
        USERPROFILE=str(profile),
        APPDATA=str(appdata),
        LOCALAPPDATA=str(profile / "AppData/Local"),
        XDG_CONFIG_HOME=str(profile / ".config"),
        XDG_DATA_HOME=str(profile / ".local/share"),
        TMPDIR=str(folder),
        TEMP=str(folder),
        TMP=str(folder),
        LANG="C.UTF-8",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        ARF_LIBRARIES=str(libraries),
        ARF_OLLAMA_PORT=str(port),
    )

    def run(command, cwd=profile, expected=0):
        result = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
            check=False,
        )
        if result.returncode != expected:
            raise RuntimeError((command[0], result.returncode, result.stdout[-650:], result.stderr[-2200:]))
        return result.stdout + result.stderr

    check = json.loads(run([*installer, "--check"], cwd=package))
    assert check["system"] == platform.system() and check["ready_to_install"] and not base.exists()
    for phase in ("install", "reinstall"):
        run([*installer, "--no-page", "--no-register"], cwd=package)
        if HOST == "windows":
            assert (programs / "Research Framework.cmd").is_file()
        elif HOST == "macos":
            assert os.access(profile / "Applications/Research Framework.command", os.X_OK)
        else:
            assert (profile / ".local/share/applications/research-framework.desktop").is_file()
        assert "usage:" in run([*arf, "--help"]).lower()
        assert "own terminal" in run([*arf, "app", "--no-browser"], expected=1)
        script = "import runpy,sys; runpy.run_path(sys.argv[1])['exercise'](sys.argv[2] == 'install')"
        run([sys.executable, "-IB", "-c", script, str(Path(__file__).resolve()), phase])
        print(f"Passed {HOST} {VERSION} {phase}, launcher, local HTTP login, Hybrid, study and history")


def main() -> None:
    if not __debug__:
        raise SystemExit("Run the smoke test with Python assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?", help="native archive from this exact checkout")
    args = parser.parse_args()
    # Windows 3.12 inherits ACLs. Keep the fixture under the user's private profile
    # instead of an arbitrary CI runner's shared system temp directory.
    parent = Path.home() if HOST == "windows" else None
    with tempfile.TemporaryDirectory(prefix="ARF smoke ", dir=parent) as tmp:
        folder = Path(tmp).resolve()
        package, launcher = unpack(folder, args.archive)
        with running(ThreadingHTTPServer((LOOPBACK, 0), LocalModel)) as port:
            install_twice(folder, package, launcher, port)


if __name__ == "__main__":
    main()
