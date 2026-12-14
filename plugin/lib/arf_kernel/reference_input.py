"""Take a versioned snapshot of the citation material in a study's Markdown draft."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

from .kernel import KernelError
from .publication import HEADING, MARKDOWN_TYPES, TEXT_LIMIT, _read, _within

DOI = re.compile(r"\b10\.[0-9]{4,9}/[^\s<>\"'\]}|\x60*]+", re.IGNORECASE)
PUBLIC_URL = re.compile(r"https?://[^\s<>\"'\]}|\x60*]+", re.IGNORECASE)
YEAR = re.compile(r"\b(?:18|19|20)[0-9]{2}\b")
QUOTED_TITLE = re.compile(r'["“]([^"”]+)["”]')
AUTHOR_DATE_TITLE = re.compile(r"\((?:18|19|20)[0-9]{2}[a-z]?\)\.\s+(.+?)(?:\.\s+|$)")
VENUE_END = re.compile(
    r",\s*(?:vol(?:ume)?\.?|no\.?|issue|pp?\.?|doi\b|[12][0-9]{3}\b)|"
    r"\s+(?=\(?[12][0-9]{3}\b)",
    re.IGNORECASE,
)
MARKER = re.compile(r"(?<![!\\])\[([^\[\]\n]+)\](?!:)")
NUMBERS = re.compile(r"[1-9][0-9]{0,3}(?:\s*[,;\-–—]\s*[1-9][0-9]{0,3})*")
CITE_KEY = r"[A-Za-z0-9_][A-Za-z0-9_:.+/-]*"
PANDOC_KEY = re.compile(r"(?<![\w/@])@(" + CITE_KEY + r")")
AUTHOR_DATE = re.compile(
    r"\([A-Z][^\W\d_]+(?:\s+et al\.|\s+(?:and|&)\s+[A-Z][^\W\d_]+)?"
    r",?\s+(?:18|19|20)[0-9]{2}[a-z]?\b"
)
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})(.*)$")
INLINE_CODE_MATH_LINK = re.compile(r"(\x60+)[^\x60]*\1|(?<!\\)\$[^$\n]+\$|!\[[^\]]*\]\([^)]*\)|\]\([^)]*\)")
ENTRY = re.compile(rf"^\s*(?:[-+*]\s+)?(?:\[(?P<key>{CITE_KEY})\]:?\s*|(?P<number>[1-9][0-9]{{0,3}})[.)]\s+)")
LIST_ITEM = re.compile(r"^\s*[-+*•]\s+")
BIB_START = re.compile(r"(?m)^[ \t]*@([A-Za-z]+)\s*[({]")
BIB_KEY = re.compile(r"\s*(" + CITE_KEY + r")\s*,")
BIB_FIELD = re.compile(r"(?i)\s*,?\s*([a-z][a-z0-9_-]*)\s*=\s*")
BIB_FIELDS = ("title", "author", "year", "journal", "booktitle", "volume", "number", "pages", "doi", "url")
REF_HEADINGS = {"reference", "references", "bibliography", "works cited", "references and notes"}


@dataclass(frozen=True)
class Entry:
    key: str
    line: int
    text: str
    fields: dict[str, str]

    def query(self) -> str:
        """Build an outbound query from selected bibliographic fields only."""
        if doi := self.fields.get("doi"):
            return doi
        title = self.fields.get("title", "")
        if len(title) < 3:
            return ""
        author = self.fields.get("author", "").split(" and ", 1)[0]
        return " ".join(" ".join((title, author, self.fields.get("year", ""))).split())[:350]


@dataclass(frozen=True)
class Snapshot:
    inputs: dict[str, dict[str, str]]
    entries: list[Entry]
    citations: dict[str, list[int]]
    excerpts: dict[int, str]
    notes: list[str]
    checks_links: bool


def doi_in(value: str) -> str:
    if not (match := DOI.search(unquote(value))):
        return ""
    doi = match[0].rstrip(".,;:")
    while doi.endswith(")") and doi.count(")") > doi.count("("):
        doi = doi[:-1]
    return doi.casefold() if len(doi) <= 240 else ""


def _source(root: Path, path: Path, kind: str, expected: str | None = None) -> tuple[dict[str, str], str]:
    resolved = _within(root, path)
    try:
        data = _read(resolved, TEXT_LIMIT)
        text = data.decode("utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise KernelError(f"Open the {kind} as a UTF-8 file inside this study.") from exc
    digest = hashlib.sha256(data).hexdigest()
    if expected is not None and expected != digest:
        raise KernelError("The saved manuscript changed. Ask the Writing Team to register this version.")
    return {"path": resolved.relative_to(root).as_posix(), "sha256": digest}, text


def _markdown(text: str) -> tuple[list[str], str]:
    def mask(match: re.Match[str]) -> str:
        return "\n" * match[0].count("\n")

    lines = re.sub(r"<!--.*?(?:-->|$)", mask, text, flags=re.S).splitlines()
    bibliography = ""
    if lines and lines[0].strip() == "---":
        stop = next((i for i in range(1, len(lines)) if lines[i].strip() in {"---", "..."}), 0)
        if stop:
            for line in lines[1:stop]:
                if line.startswith("bibliography:"):
                    bibliography = line.partition(":")[2].strip().strip("'\"")
                    if not bibliography or bibliography.startswith("["):
                        raise KernelError(
                            "Link one BibTeX file with a scalar bibliography field in the draft."
                        )
            lines[: stop + 1] = [""] * (stop + 1)
    fence: tuple[str, int] | None = None
    for i, line in enumerate(lines):
        match = FENCE.match(line)
        if fence is not None:
            if match and match[1][0] == fence[0] and len(match[1]) >= fence[1] and not match[2].strip():
                fence = None
            lines[i] = ""
        elif match:
            fence = (match[1][0], len(match[1]))
            lines[i] = ""
    return lines, bibliography


def _sections(lines: list[str]) -> list[tuple[int, int]]:
    headings = [(i, match) for i, line in enumerate(lines) if (match := HEADING.match(line))]
    sections = []
    for j, (i, heading) in enumerate(headings):
        label = heading[2].strip("*_ ").casefold()
        label = re.sub(r"^(?:[0-9]+|[ivxlcdm]+)[.)]?\s+", "", label)
        if label.rstrip(":") in REF_HEADINGS:
            end = next((k for k, later in headings[j + 1 :] if len(later[1]) <= len(heading[1])), len(lines))
            sections.append((i, end))
    return sections


def _inline_fields(value: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    if doi := doi_in(value):
        fields["doi"] = doi
    if url := PUBLIC_URL.search(value):
        fields["url"] = url[0].rstrip(").,;")
    without_links = PUBLIC_URL.sub("", value)
    title = QUOTED_TITLE.search(without_links) or AUTHOR_DATE_TITLE.search(without_links)
    if title:
        fields["title"] = title[1].strip()
        fields["byline"] = without_links[: title.start()].strip(" ,.;_*\t")
        after = without_links[title.end() :].strip(" ,.;_*")
        venue = VENUE_END.split(after, maxsplit=1)[0].strip(" ,.;_*")
        venue = re.sub(r"^in\s+", "", venue, flags=re.IGNORECASE)
        if re.match(r"(?!doi\b|vol\.|no\.|pp\.)[^\W\d_]", venue, re.IGNORECASE):
            fields["journal"] = venue
    years = set(YEAR.findall(QUOTED_TITLE.sub("", DOI.sub("", without_links))))
    if len(years) == 1:
        fields["year"] = next(iter(years))
    for field, pattern in (
        ("volume", r"\bvol(?:ume)?\.?\s+(\d+[a-z]?)"),
        ("number", r"\b(?:no|issue)\.?\s+(\d+[a-z]?)"),
        ("pages", r"\bpp?\.?\s+([a-z]?\d+\s*[-–—]+\s*[a-z]?\d+|[a-z]?\d+)"),
    ):
        if match := re.search(pattern, without_links, re.IGNORECASE):
            fields[field] = match[1]
    return fields


def _inline_entries(lines: list[str], sections: list[tuple[int, int]]) -> list[Entry]:
    entries = []
    for start, stop in sections:
        current: list[str] = []
        key, location = "", 0
        for i in range(start + 1, stop + 1):
            line = lines[i].strip() if i < stop else ""
            match = ENTRY.match(line)
            bullet = LIST_ITEM.match(line)
            if current and (not line or match or bullet or HEADING.match(line)):
                value = " ".join(current)
                entries.append(Entry(key, location, value, _inline_fields(value)))
                current = []
            if not line or HEADING.match(line):
                continue
            if not current:
                key = (match["key"] or match["number"]) if match else ""
                location = i + 1
            prefix = match or bullet
            content = line[prefix.end() :] if prefix else line
            if content:
                current.append(content)
    return entries


def _bib_value(text: str, start: int) -> tuple[str, int]:
    delimiter = text[start]
    if delimiter not in ("{", '"'):
        end = re.match(r"[^\s,)}]+", text[start:])
        return (end[0], start + len(end[0])) if end else ("", start)
    depth, escaped = 0, False
    for i in range(start + 1, len(text)):
        char = text[i]
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == "}" and depth:
            depth -= 1
        elif char == ("}" if delimiter == "{" else '"') and not depth:
            return text[start + 1 : i], i + 1
        elif char == "{":
            depth += 1
    return "", len(text)


def _bib_entries(text: str) -> tuple[list[Entry], list[str]]:
    entries, notes = [], []
    blocks = list(BIB_START.finditer(text))
    for i, block in enumerate(blocks):
        if block[1].casefold() in {"comment", "preamble", "string"}:
            continue
        line = text.count("\n", 0, block.start()) + 1
        body = text[block.end() : blocks[i + 1].start() if i + 1 < len(blocks) else len(text)]
        key = BIB_KEY.match(body)
        if key is None:
            notes.append(f"Bibliography line {line} has an unreadable entry key.")
            continue
        position = key.end()
        fields = {}
        while (match := BIB_FIELD.match(body, position)) and match.end() < len(body):
            value, position = _bib_value(body, match.end())
            name = match[1].casefold()
            if not value or body[position:].lstrip().startswith("#"):
                notes.append(f"Bibliography line {line} has a field that needs manual checking.")
                break
            if name in BIB_FIELDS:
                if body[match.end()] in ("{", '"') or value.isdecimal() or name == "doi":
                    fields[name] = " ".join(value.replace("{", "").replace("}", "").split())
                else:
                    notes.append(
                        f"Bibliography line {line} uses a macro in {name}. Check that field manually."
                    )
        if doi := doi_in(fields.get("doi", "") or fields.get("url", "")):
            fields["doi"] = doi
        else:
            fields.pop("doi", None)
        label = ". ".join(fields[field] for field in BIB_FIELDS if field in fields) or key[1]
        entries.append(Entry(key[1], line, label, fields))
    return entries, notes


def _citation_lines(
    lines: list[str], ignored: set[int], keys: set[str]
) -> tuple[dict[str, list[int]], bool, bool]:
    citations: defaultdict[str, list[int]] = defaultdict(list)
    author_date, opaque_range = False, False
    for i, raw in enumerate(lines):
        if i in ignored:
            continue
        line = INLINE_CODE_MATH_LINK.sub(lambda match: "]" if match[0][0] == "]" else " ", raw)
        author_date = author_date or AUTHOR_DATE.search(line) is not None
        found = set()
        for marker in MARKER.finditer(line):
            label = marker[1].strip()
            if label in keys:
                found.add(label)
            if NUMBERS.fullmatch(label):
                for part in re.split(r"\s*[,;]\s*", label):
                    bounds = re.split(r"\s*[-–—]\s*", part)
                    low, high = int(bounds[0]), int(bounds[-1])
                    if low <= high <= low + 100:
                        found.update(str(number) for number in range(low, high + 1))
                    else:
                        opaque_range = True
        found.update(match[1].rstrip(".:") for match in PANDOC_KEY.finditer(line))
        for key in sorted(found):
            citations[key].append(i + 1)
    return dict(citations), author_date, opaque_range


def take(root: Path, path: Path, expected: str | None = None, bibliography: Path | None = None) -> Snapshot:
    if path.suffix.casefold() not in MARKDOWN_TYPES:
        raise KernelError("Choose the Markdown manuscript so the check can locate its citations.")
    manuscript, text = _source(root, path, "manuscript", expected)
    lines, linked = _markdown(text)
    sections = _sections(lines)
    notes: list[str] = []
    inputs = {"manuscript": manuscript}
    if bibliography is not None or linked:
        bib_path = bibliography if bibliography is not None else (root / manuscript["path"]).parent / linked
        if bib_path.suffix.casefold() != ".bib":
            raise KernelError("Use a BibTeX file inside this study for the bibliography.")
        inputs["bibliography"], bib = _source(root, bib_path, "bibliography")
        entries, notes = _bib_entries(bib)
        if sections and any(line.strip() for start, end in sections for line in lines[start + 1 : end]):
            notes.append(
                "The manuscript also contains inline bibliography text. Compare it with the linked BibTeX."
            )
    else:
        entries = _inline_entries(lines, sections)
    if len(entries) > 500:
        raise KernelError(
            "This checker handles up to 500 entries per draft. Ask the Writing Team to check a larger bibliography in sections."
        )
    if not entries:
        notes.append("No bibliography entries could be read. Add a References section or link a BibTeX file.")
    keys = {entry.key for entry in entries if entry.key}
    ignored = {i for start, end in sections for i in range(start, end)}
    citations, author_date, opaque_range = _citation_lines(lines, ignored, keys)
    if author_date:
        notes.append("Possible author–year citations need manual mapping to bibliography entries.")
    if opaque_range:
        notes.append("At least one citation range needs manual checking.")
    if any(not entry.key for entry in entries):
        notes.append("Entries without explicit numbers or keys need manual citation mapping.")
    if entries and not citations:
        notes.append(
            "No supported in-text citation markers were detected. Check citation placement manually."
        )
    original = text.splitlines()
    excerpts = {}
    for number in sorted({number for group in citations.values() for number in group}):
        line = original[number - 1]
        excerpts[number] = line if len(line) <= 500 else line[:500] + "…"
    return Snapshot(
        inputs, entries, citations, excerpts, notes, bool(citations) and not (author_date or opaque_range)
    )
