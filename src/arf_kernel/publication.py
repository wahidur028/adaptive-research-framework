"""Render a local Markdown proof and run transparent, optional publication checks."""

from __future__ import annotations

import base64
import hashlib
import html
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from sys import platform
from urllib.parse import urlsplit
from xml.etree import ElementTree

from . import host
from .kernel import KernelError

PRINT_KINDS = frozenset({"blueprint", "manuscript", "report"})
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
MARKDOWN_TYPES = frozenset({".md", ".markdown"})
TEXT_LIMIT = 1024 * 1024
IMAGE_LIMIT = 4 * 1024 * 1024
PROOF_IMAGE_LIMIT = 16 * 1024 * 1024
PDF_LIMIT = 40 * 1024 * 1024
CSS = Path(__file__).with_name("static") / "publication.css"
IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
INLINE = re.compile(r"`([^`]+)`|\*\*([^*]+)\*\*|\[([^\]]+)\]\(([^)]+)\)")
HEADING = re.compile(r"(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
LIST = re.compile(r"( *|\t*)([-*+] |\d+[.)] )(.+)")
DIVIDER = re.compile(r":?-{3,}:?")


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _within(root: Path, path: Path) -> Path:
    try:
        resolved = path.resolve(strict=True)
        relative = resolved.relative_to(root)
        if ".arf" not in {part.casefold() for part in relative.parts} and resolved.is_file():
            return resolved
    except (OSError, RuntimeError, ValueError):
        pass
    raise KernelError("The publication file must exist inside this study, outside its research record.")


def _read(file: Path, limit: int) -> bytes:
    with file.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise KernelError(f"{file.name} exceeds this publication tool's size limit. Use the original file.")
    return data


def _inline(text: str) -> str:
    output: list[str] = []
    start = 0
    for match in INLINE.finditer(text):
        output.append(html.escape(text[start : match.start()]))
        if match[1] is not None:
            output.append(f"<code>{html.escape(match[1])}</code>")
        elif match[2] is not None:
            output.append(f"<strong>{html.escape(match[2])}</strong>")
        else:
            label, url = html.escape(match[3]), match[4]
            try:
                parsed = urlsplit(url)
                allowed = parsed.scheme in ("http", "https") and parsed.hostname and not parsed.username
            except ValueError:
                allowed = False
            if allowed:
                output.append(f'<a href="{html.escape(url)}" rel="noreferrer">{label}</a>')
            else:
                output.append(html.escape(match[0]))
        start = match.end()
    output.append(html.escape(text[start:]))
    return "".join(output)


def _cells(line: str) -> list[str]:
    content = line.strip()
    cells = re.split(r"(?<!\\)\|", content)
    if content.startswith("|"):
        cells = cells[1:]
    if cells and content.endswith("|") and not content.endswith(r"\|"):
        cells = cells[:-1]
    return [cell.strip().replace(r"\|", "|") for cell in cells]


@dataclass
class Proof:
    root: Path
    directory: Path
    title: str
    issues: list[str] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    figures: int = 0
    tables: int = 0
    image_bytes: int = 0

    def _figure(self, match: re.Match[str], line: int) -> str:
        self.figures += 1
        caption, reference = match[1], match[2].strip()
        try:
            if Path(reference).is_absolute() or urlsplit(reference).scheme:
                raise KernelError("Use a study-local PNG or JPEG.")
            image = _within(self.root, self.directory / reference)
            mime = IMAGE_TYPES.get(image.suffix.lower())
            if mime is None:
                raise KernelError(
                    "Use a PNG or JPEG in the ARF proof. Keep the original for venue typesetting."
                )
            data = _read(image, min(IMAGE_LIMIT, PROOF_IMAGE_LIMIT - self.image_bytes))
            if not data.startswith(b"\x89PNG\r\n\x1a\n" if mime == "image/png" else b"\xff\xd8\xff"):
                raise KernelError("The image bytes do not match the file type.")
            self.image_bytes += len(data)
        except (OSError, ValueError, KernelError) as exc:
            self.issues.append(f"Line {line}: figure {reference!r} cannot be printed. {exc}")
            return f'<p class="missing">Figure unavailable: {html.escape(reference)}</p>'
        if not caption.strip():
            self.issues.append(f"Line {line}: give the figure a descriptive caption.")
        return (
            f'<figure><img alt="{html.escape(caption)}" src="data:{mime};base64,{base64.b64encode(data).decode()}">'
            f"<figcaption>{_inline(caption)}</figcaption></figure>"
        )

    def _table(self, header: list[str], rows: list[list[str]], line: int) -> str:
        self.tables += 1
        if any(len(row) != len(header) for row in rows):
            self.issues.append(f"Line {line}: a table row has a different number of cells from its header.")
            # Preserve every cell in a flagged preview so the problem can be repaired at the source.
            header += ["(missing heading)"] * (max(map(len, [header, *rows])) - len(header))
        if not rows or not all(cell.strip() for cell in header):
            self.issues.append(f"Line {line}: add table headings and at least one data row.")
        head = "".join(f'<th scope="col">{_inline(cell)}</th>' for cell in header)
        body = "".join(
            "<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>" for row in rows
        )
        return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    def body(self, text: str) -> str:
        lines = text.splitlines()
        output: list[str] = []
        at = 0
        while at < len(lines):
            line = lines[at].strip()
            origin = at + 1
            at += 1
            if not line:
                continue
            heading = HEADING.fullmatch(line)
            figure = IMAGE.fullmatch(line)
            item = LIST.fullmatch(lines[at - 1])
            if line.startswith(("```", "~~~")):
                marker = line[0]
                body = []
                while at < len(lines) and not re.fullmatch(rf"\s*{marker}{{3,}}\s*", lines[at]):
                    body.append(lines[at])
                    at += 1
                if at == len(lines):
                    self.issues.append(f"Line {origin}: close the fenced code block.")
                at += 1
                output.append(f"<pre>{html.escape(chr(10).join(body))}</pre>")
            elif heading:
                level = len(heading[1])
                self.headings.append(heading[2])
                output.append(f"<h{level}>{_inline(heading[2])}</h{level}>")
            elif figure:
                output.append(self._figure(figure, origin))
            elif (
                "|" in line
                and at < len(lines)
                and "|" in lines[at]
                and all(DIVIDER.fullmatch(cell) for cell in _cells(lines[at]))
            ):
                header = _cells(line)
                if len(header) != len(_cells(lines[at])):
                    self.issues.append(f"Line {origin}: the table header and divider have different widths.")
                at += 1
                rows = []
                while at < len(lines) and "|" in lines[at] and lines[at].strip():
                    rows.append(_cells(lines[at]))
                    at += 1
                output.append(self._table(header, rows, origin))
            elif re.fullmatch(r"(?:-{3,}|\*{3,}|_{3,})", line):
                output.append("<hr>")
            elif item and not item[1]:
                ordered = item[2][0].isdigit()
                tag = "ol" if ordered else "ul"
                start = f' start="{int(item[2][:-2])}"' if ordered and len(item[2]) < 9 else ""
                output.append(f"<{tag}{start}><li>{_inline(item[3])}</li>")
                while (
                    at < len(lines)
                    and (more := LIST.fullmatch(lines[at]))
                    and not more[1]
                    and (more[2][0].isdigit() == ordered)
                ):
                    number = f' value="{int(more[2][:-2])}"' if ordered and len(more[2]) < 9 else ""
                    output.append(f"<li{number}>{_inline(more[3])}</li>")
                    at += 1
                output.append(f"</{tag}>")
            else:
                if IMAGE.search(line):
                    self.issues.append(f"Line {origin}: place each figure on its own line so it renders.")
                if line.startswith(("$$", "\\[", "\\begin{")) or re.match(r"</?[A-Za-z][\w-]*[ >]", line):
                    self.issues.append(
                        f"Line {origin}: use official typesetting for display math or embedded HTML."
                    )
                # Markdown soft line breaks join prose; retain the next structural line for its own block.
                paragraph = [line]
                while at < len(lines) and (next_line := lines[at].strip()):
                    if (
                        HEADING.fullmatch(next_line)
                        or LIST.fullmatch(lines[at])
                        or next_line.startswith(("```", "~~~", "![", "|", "$$", "\\[", "\\begin{", "---"))
                        or (at + 1 < len(lines) and "|" in next_line and "|" in lines[at + 1])
                    ):
                        break
                    paragraph.append(next_line)
                    at += 1
                output.append(f"<p>{_inline(' '.join(paragraph))}</p>")
        if not output:
            self.issues.append("The source contains no printable text.")
        return "\n".join(output)

    def page(self, body: str, *, browser: bool) -> str:
        assets = (
            '<link rel="stylesheet" href="/publication.css"><script src="/publication.js" defer></script>'
            if browser
            else f"<style>{CSS.read_text(encoding='utf-8')}</style>"
        )
        warn = "".join(f"<li>{html.escape(issue)}</li>" for issue in self.issues)
        notice = (
            f'<aside class="missing"><strong>Check before saving</strong><ul>{warn}</ul></aside>'
            if warn
            else ""
        )
        controls = (
            '<header class="actions"><button type="button" id="print">Save as PDF</button>'
            "<p>Choose <strong>Save as PDF</strong> as the destination in the print window. "
            "This preview uses the Research Framework layout.</p></header>"
            if browser
            else ""
        )
        return (
            '<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{html.escape(self.title)}</title>{assets}</head>"
            f"<body>{controls}<main>{notice}<article>{body}</article></main></body></html>"
        )


def from_file(root: Path, path: Path, expected: str | None = None) -> tuple[Proof, str, str]:
    file = _within(root, path)
    if file.suffix.lower() not in MARKDOWN_TYPES:
        raise KernelError("A printable Research Framework proof takes a Markdown (.md) file.")
    data = _read(file, TEXT_LIMIT)
    digest = _digest(data)
    if expected is not None and digest != expected:
        raise KernelError(
            "This file changed after it was handed in. Ask the team to register the current revision."
        )
    text = data.decode("utf-8-sig")
    proof = Proof(
        root,
        file.parent,
        re.sub(r"^#+\s*", "", next((line for line in text.splitlines() if line.strip()), file.stem))[:120],
    )
    return proof, proof.body(text), digest


def _pdf_browser() -> str | None:
    if platform == "win32":
        # Desktop browsers usually install outside PATH. Ignore relative install roots and shell wrappers.
        roots = [
            Path(value)
            for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
            if (value := os.environ.get(key)) and Path(value).is_absolute()
        ]
        for tool, folder in (
            ("chrome", "Google/Chrome"),
            ("msedge", "Microsoft/Edge"),
            ("chromium", "Chromium"),
        ):
            locations = [root / folder / "Application" / f"{tool}.exe" for root in roots]
            if program := host.windows_provider(tool, extra=locations):
                return program
        return None
    found = next(
        (
            path
            for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
            if (path := shutil.which(name))
        ),
        None,
    )
    if found or platform != "darwin":
        return found
    for applications in (Path("/Applications"), Path.home() / "Applications"):
        for name in ("Google Chrome", "Chromium", "Microsoft Edge"):
            binary = applications / f"{name}.app" / "Contents" / "MacOS" / name
            if binary.is_file() and os.access(binary, os.X_OK):
                return str(binary)
    return None


def capabilities() -> dict[str, str | None]:
    """Report available browser and PDF tools without running them."""
    return {"pdf_export_browser": _pdf_browser(), "pdf_text_check": shutil.which("pdftotext")}


def save_pdf(proof: Proof, body: str, stem: str) -> tuple[str, str]:
    if proof.issues:
        raise KernelError("Resolve the proof issues first. " + " ".join(proof.issues))
    browser = _pdf_browser()
    if not browser:
        raise KernelError(
            "No supported browser command was found. Open the study's PDF preview and choose Save as PDF."
        )
    with tempfile.TemporaryDirectory(prefix="arf-publication-") as folder:
        work = Path(folder)
        preview, pdf = work / "proof.html", work / "proof.pdf"
        preview.write_text(proof.page(body, browser=False), encoding="utf-8")
        try:
            subprocess.run(
                [
                    browser,
                    "--headless",
                    "--disable-background-networking",
                    "--disable-extensions",
                    f"--user-data-dir={work / 'profile'}",
                    "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}",
                    preview.as_uri(),
                ],
                timeout=45,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            data = _read(pdf, PDF_LIMIT)
        except (OSError, subprocess.SubprocessError) as exc:
            raise KernelError(
                "The browser could not produce the PDF. Open the study's PDF preview and choose Save as PDF."
            ) from exc
    if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
        raise KernelError("The browser produced an incomplete PDF. No copy was saved.")
    digest = _digest(data)
    folder_path = proof.root / "outputs"
    folder_path.mkdir(exist_ok=True)
    if folder_path.is_symlink() or not folder_path.is_dir():
        raise KernelError("The outputs folder must be a real folder inside the study.")
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-")[:60] or "publication"
    output = folder_path / f"{name}-{digest[:12]}.pdf"
    with tempfile.NamedTemporaryFile(dir=proof.root, prefix=".arf-publication-", delete=False) as temporary:
        staging = Path(temporary.name)
        try:
            temporary.write(data)
            temporary.close()
            try:
                output.hardlink_to(staging)
            except FileExistsError:
                if output.is_symlink() or _digest(_read(_within(proof.root, output), PDF_LIMIT)) != digest:
                    raise KernelError(
                        "A different file has the same export name. No file was replaced."
                    ) from None
        finally:
            staging.unlink(missing_ok=True)
    return output.relative_to(proof.root).as_posix(), digest


def check_pdf(root: Path, path: Path) -> dict[str, object]:
    file = _within(root, path)
    pdf = _read(file, PDF_LIMIT)
    if not pdf.startswith(b"%PDF-") or not pdf.rstrip().endswith(b"%%EOF"):
        raise KernelError("The PDF is not complete or does not have a PDF header.")
    checks: dict[str, object] = {"sha256": _digest(pdf), "bytes": len(pdf), "layout_check": "unavailable"}
    binary = shutil.which("pdftotext")
    if not binary:
        checks["reason"] = "Poppler pdftotext was not found. Open the PDF and inspect every page."
        return checks
    try:
        with tempfile.TemporaryFile() as output:
            subprocess.run(
                [binary, "-enc", "UTF-8", "-bbox-layout", "-", "-"],
                input=pdf,
                stdout=output,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=True,
            )
            output.seek(0)
            pages = ElementTree.fromstring(output.read(16 * 1024 * 1024)).findall(".//{*}page")
    except (OSError, subprocess.SubprocessError, ElementTree.ParseError) as exc:
        raise KernelError(
            "Could not inspect the PDF text. Open the PDF directly to diagnose the failure."
        ) from exc
    if not pages:
        raise KernelError("The PDF extractor returned no pages.")
    edge, no_text = [], []
    for number, page in enumerate(pages, 1):
        width, height = float(page.attrib["width"]), float(page.attrib["height"])
        words = page.findall(".//{*}word")
        if not words:
            no_text.append(number)
        if any(
            float(word.attrib["xMin"]) < 3
            or float(word.attrib["yMin"]) < 3
            or float(word.attrib["xMax"]) > width - 3
            or float(word.attrib["yMax"]) > height - 3
            for word in words
        ):
            edge.append(number)
    checks.update(
        layout_check="review needed" if edge or no_text else "text bounds passed",
        pages=len(pages),
        text_near_page_edge=edge,
        pages_without_extractable_text=no_text,
    )
    return checks
