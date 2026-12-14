"""User-supplied study material. No model tools or memory writes are granted by attaching a file."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any, BinaryIO
from xml.etree import ElementTree

from .files import windows_name
from .kernel import KernelError

DIRECTORY = "researcher-files"
MIB = 1024**2
CONTEXT = 6000
MAX_FILES = 500
SKIP = {
    "__pycache__",
    "node_modules",
    "__macosx",
    "thumbs.db",
    "desktop.ini",
    "id_rsa",
    "id_dsa",
    "id_ed25519",
    "id_ecdsa",
    "credentials",
    "credentials.json",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "env",
    "netrc",
}
SECRET = re.compile(r"\.(?:pem|p12|pfx|key|kdbx|jks|part)$", re.I)
TEXT = set(
    [
        "txt",
        "text",
        "md",
        "markdown",
        "rst",
        "csv",
        "tsv",
        "tex",
        "bib",
        "json",
        "jsonl",
        "ndjson",
        "log",
        "yaml",
        "yml",
        "toml",
        "xml",
        "html",
        "htm",
        "py",
        "js",
        "jsx",
        "ts",
        "tsx",
        "sql",
        "r",
        "jl",
        "sh",
        "java",
        "c",
        "h",
        "hpp",
        "cpp",
        "rs",
        "go",
        "css",
        "ini",
        "ipynb",
        "srt",
        "vtt",
        "org",
    ]
)
OFFICE = {"docx", "xlsx", "pptx"}
Row = dict[str, Any]


def components(name: str) -> list[str]:
    parts = name.split("/")
    if len(parts) > 48 or len(name.encode("utf-8")) > 1024 - len(DIRECTORY) - 1:
        raise KernelError("The folder path is too long. Select a smaller subfolder.")
    for part in parts:
        if (
            not part
            or part.startswith(".")
            or part.endswith((" ", "."))
            or re.search(r"[\x00-\x1f\x7f\\:]", part)
            or part.casefold() in SKIP
            or SECRET.search(part)
            or (os.name == "nt" and windows_name(part) != part)
            or len(part.encode()) > 255
        ):
            raise KernelError("This path is hidden, reserved, sensitive or invalid. Choose a different file.")
    return parts


def directory(root: Path, name: str = "", *, create: bool = False) -> Path:
    current = root
    for part in [DIRECTORY, *(components(name) if name else [])]:
        current = current / part
        if create:
            current.mkdir(exist_ok=True)
        if (
            current.is_symlink()
            or not current.is_dir()
            or current.resolve() != root.resolve() / current.relative_to(root)
        ):
            raise KernelError("The upload folder is missing or linked. Check the study folder.")
    return current


def safe_file(file: Path) -> bool:
    try:
        info = file.lstat()
        return stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    except OSError:
        return False


def resolve(root: Path, name: str) -> Path:
    if name.endswith("/"):
        if name == "/":
            raise KernelError("Select a named folder.")
        return directory(root, name[:-1])
    parts = components(name)
    file = directory(root, "/".join(parts[:-1])) / parts[-1]
    if not safe_file(file):
        raise KernelError(f"This file is missing or linked. Add it again. {name}")
    return file


def reserve(root: Path, name: str) -> str:
    """Allocate a distinct top-level folder, including for simultaneous imports."""
    if not isinstance(name, str) or len(components(name)) != 1:
        raise KernelError("Choose one folder name.")
    folder = directory(root, create=True)
    for index in range(1, 10001):
        unique = name if index == 1 else f"{name} ({index})"
        try:
            (folder / unique).mkdir(mode=0o700)
            return unique
        except FileExistsError:
            continue
    raise KernelError("Choose another folder name.")


def save(root: Path, folder: Path, name: str, stream: BinaryIO, length: int) -> str:
    """Stream a private temporary file. Publish without replacing originals or following links."""
    components(name)
    if "/" in name:
        raise KernelError("Choose a single file name.")
    before = folder.stat()
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".upload-", suffix=".part")
    try:
        with os.fdopen(fd, "wb") as out:
            remaining = length
            while remaining > 0:
                chunk = stream.read(min(MIB, remaining))
                if not chunk:
                    raise KernelError("The file did not arrive completely. Add it again.")
                out.write(chunk)
                remaining -= len(chunk)
        rel = folder.relative_to(root / DIRECTORY).as_posix()
        if not os.path.samestat(before, directory(root, "" if rel == "." else rel).stat()):
            raise KernelError("The destination changed. Add this file again.")
        base = Path(name)
        for index in range(1, 10001):
            leaf = name if index == 1 else f"{base.stem} ({index}){base.suffix}"
            dest = folder / leaf
            relative = dest.relative_to(root / DIRECTORY).as_posix()
            components(relative)
            try:
                os.link(tmp, dest)
                return relative
            except FileExistsError:
                continue
        raise KernelError("Choose another file name.")
    finally:
        Path(tmp).unlink(missing_ok=True)


def scan(root: Path, folder: Path, *, recursive: bool) -> Iterator[tuple[str, Path]]:
    base = root / DIRECTORY
    try:
        entries = sorted(folder.iterdir(), key=lambda p: p.name.casefold())
    except OSError:
        return
    for item in entries:
        rel = item.relative_to(base).as_posix()
        try:
            components(rel)
            if item.is_symlink():
                continue
            if item.is_dir():
                checked = directory(root, rel)
                yield rel + "/", checked
                if recursive:
                    yield from scan(root, checked, recursive=True)
            elif safe_file(item):
                yield rel, item
        except (KernelError, OSError, UnicodeError):
            continue


def listing(root: Path, parent: str = "", search: str = "", offset: int = 0, limit: int = 100) -> Row:
    if not parent and not (root / DIRECTORY).exists():
        return {"items": [], "total": 0}
    folder = directory(root, parent)
    items = []
    for name, file in scan(root, folder, recursive=bool(search)):
        if search and search.casefold() not in name.casefold():
            continue
        try:
            info = file.stat()
        except OSError:
            continue
        items.append((info.st_mtime_ns, name, info.st_size))
    items.sort(reverse=True)
    return {
        "total": len(items),
        "items": [
            {"name": name, "size": size}
            if not name.endswith("/")
            else {"name": name, "folder": True, "size": 0}
            for _, name, size in items[offset : offset + limit]
        ],
    }


def office_text(file: Path) -> str:
    """Use the same bounded extractor for previews and role-checked study reads."""
    if file.stat().st_size > 24 * MIB:
        raise ValueError("Choose an Office file of at most 24 MiB.")
    try:
        return _office(file, file.suffix.lower().lstrip("."))
    except (
        KeyError,
        RuntimeError,
        ValueError,
        LookupError,
        zipfile.BadZipFile,
        ElementTree.ParseError,
        zlib.error,
        EOFError,
        OverflowError,
    ) as exc:
        raise ValueError("Cannot extract Office text. Try a smaller file or a text copy.") from exc


def _office(file: Path, ext: str) -> str:
    """Read bounded text nodes only, without expanding archives onto disk or resolving external resources."""
    patterns = {
        "docx": r"word/document\.xml",
        "pptx": r"ppt/slides/slide\d+\.xml",
        "xlsx": r"xl/(?:sharedStrings|worksheets/sheet\d+)\.xml",
    }
    with zipfile.ZipFile(file) as z:
        members = [m for m in z.infolist() if re.fullmatch(patterns[ext], m.filename)]
        if not members or len(members) > 150 or sum(m.file_size for m in members) > 6 * MIB:
            raise ValueError("unsupported Office document size")
        values = []
        shared = []
        for m in sorted(members, key=lambda m: m.filename):
            if m.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError("unsupported XML compression")
            raw = z.read(m)
            if b"<!" in raw or b"\x00" in raw:
                raise ValueError("unsupported XML")
            xml = ElementTree.fromstring(raw)
            if m.filename == "xl/sharedStrings.xml":
                shared = ["".join(t.text or "" for t in cell.iterfind(".//{*}t")) for cell in xml]
            elif ext == "xlsx":
                for row in xml.iterfind(".//{*}row"):
                    cells = []
                    for cell in row.findall("{*}c"):
                        value = cell.findtext("{*}v", "") or cell.findtext("{*}is/{*}t", "")
                        if cell.get("t") == "s" and value.isdigit() and int(value) < len(shared):
                            value = shared[int(value)]
                        cells.append(value)
                    values.append(" | ".join(cells))
            else:
                for paragraph in xml.iterfind(".//{*}p"):
                    values.append("".join(t.text or "" for t in paragraph.iterfind(".//{*}t")))
        return "\n".join(values)


def _read(file: Path, ext: str) -> tuple[str, str]:
    if ext in TEXT or not ext:
        with file.open("rb") as stream:
            raw = stream.read(MIB + 1)
        if b"\x00" in raw:
            return "", "Binary content"
        return raw[:MIB].decode("utf-8-sig", errors="replace"), "First MiB only" if len(raw) > MIB else ""
    if ext == "pdf":
        reader = shutil.which("pdftotext")
        if not reader:
            return "", "PDF text extraction needs pdftotext"
        with tempfile.TemporaryFile() as out:
            done = subprocess.run(
                [reader, "-f", "1", "-l", "12", "-enc", "UTF-8", str(file), "-"],
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.DEVNULL,
                timeout=8,
                check=False,
            )
            out.seek(0)
            text = out.read(MIB).decode("utf-8", errors="replace")
        if done.returncode or not text.strip():
            return "", "No PDF text found. Try OCR or a text copy."
        return text, "PDF excerpt from the first 12 pages at most"
    if ext in OFFICE:
        return office_text(file)[:MIB], "Extracted Office text only"
    return "", "Stored only. Use a text copy for Chat only."


def _words(text: str) -> set[str]:
    return set(re.findall(r"[\w-]{2,60}", text.casefold())) - {
        "the",
        "and",
        "for",
        "this",
        "that",
        "from",
        "what",
        "with",
        "are",
        "you",
        "your",
        "files",
        "added",
        "use",
    }


def packet(root: Path, names: list[str], question: str, expected: Row, secret: str) -> Row:
    """Choose relevant passages locally. A signature binds precisely the data and destination reviewed."""
    query = _words(question)
    stamps = hashlib.sha256()
    seen: set[str] = set()
    notes: list[str] = []
    ranked: list[tuple[int, int, int, str, str]] = []
    read = pdfs = limited = 0
    budget = 24 * MIB

    def selected() -> Iterator[tuple[str, Path]]:
        for name in names:
            path = resolve(root, name)
            if name.endswith("/"):
                yield from scan(root, path, recursive=True)
            else:
                yield name, path

    for name, file in selected():
        if name.endswith("/") or name in seen:
            continue
        seen.add(name)
        info = file.lstat()
        stamps.update(
            json.dumps([name, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]).encode()
        )
        ext = file.suffix.lower().lstrip(".")
        if len(seen) > MAX_FILES or budget <= 0 or (ext == "pdf" and pdfs >= 10):
            limited += 1
            continue
        if ext in OFFICE | {"pdf"} and info.st_size > 24 * MIB:
            notes.append(name + " · Too large for an excerpt")
            continue
        if ext == "pdf":
            pdfs += 1
        try:
            text, note = _read(file, ext)
        except (
            OSError,
            ValueError,
            KeyError,
            RuntimeError,
            zipfile.BadZipFile,
            ElementTree.ParseError,
            subprocess.TimeoutExpired,
        ):
            text, note = "", "Could not extract text"
        if note:
            notes.append(name + " · " + note)
        if not text.strip():
            continue
        if len(text) > budget:
            notes.append(name + " · Scan limit reached")
        text = text[:budget]
        budget -= len(text)
        read += 1
        hint = len(query & _words(name))
        choices = []
        for i in range(0, len(text), 1000):
            chunk = text[i : i + 1000].strip()
            if chunk:
                score = len(query & _words(chunk)) * 3 + hint
                choices.append((score, -read, -i, name, chunk))
        ranked += sorted(choices, reverse=True)[:7]
    if limited:
        notes.insert(
            0, f"{limited} files outside the scan limits. Choose a smaller selection to include them."
        )
    chosen: list[Row] = []
    remaining = CONTEXT
    # Give up to five sources a first passage before filling unused space with further matches.
    first: set[str] = set()
    leading, rest = [], []
    for passage in sorted(ranked, reverse=True):
        source = passage[3]
        if len(first) < 5 and source not in first:
            first.add(source)
            leading.append(passage)
        else:
            rest.append(passage)
    for _score, _order, start, name, text in leading + rest:
        if remaining <= 0 or len(chosen) >= 12:
            break
        part = text[:remaining]
        chosen.append({"source": name, "offset": -start, "text": part})
        remaining -= len(part)
    if not chosen:
        raise KernelError(
            "No readable text in this selection. Try a text file or smaller folder. " + " ".join(notes[:3])
        )
    context = json.dumps(chosen, ensure_ascii=False)
    binding = json.dumps(
        [str(root), names, question, expected, stamps.hexdigest(), context], sort_keys=True
    ).encode()
    return {
        "proof": hmac.new(secret.encode(), binding, "sha256").hexdigest(),
        "excerpts": chosen,
        "total": len(seen),
        "read": read,
        "included": len({c["source"] for c in chosen}),
        "notes": notes[:25],
        "note_count": len(notes),
    }
