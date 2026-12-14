"""Wrap a checked Linux archive in one script that installs and opens ARF."""

from __future__ import annotations

import argparse
import base64
import hashlib
from pathlib import Path
from textwrap import wrap

HEADER = r"""#!/bin/sh
set -eu
if [ "$(uname -s)" != Linux ] || ! command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'Run this file on Linux with Python 3.11 or later.' >&2
    exit 2
fi
case "${1:-}" in
    ""|--check|--no-page) ;;
    *) printf '%s\n' 'Run this file without arguments to install ARF.' >&2; exit 2 ;;
esac
folder=$(mktemp -d "${TMPDIR:-/tmp}/arf-package.XXXXXX")
trap 'rm -rf "$folder"' 0
python3 - "$0" "$folder" <<'PYTHON'
import base64
import hashlib
import io
import shutil
import sys
import tarfile
from pathlib import Path, PurePosixPath

if sys.version_info < (3, 11):
    raise SystemExit("Install Python 3.11 or later, then run this file again.")
script, target = map(Path, sys.argv[1:])
payload = script.read_bytes().split(b"\nARF_PACKAGE_PAYLOAD\n", 1)[1]
data = base64.b64decode(payload)
if hashlib.sha256(data).hexdigest() != "ARCHIVE_SHA256":
    raise SystemExit("This download is incomplete. Download the installer again.")
with tarfile.open(fileobj=io.BytesIO(data)) as package:
    for item in package:
        name = PurePosixPath(item.name)
        if name.is_absolute() or ".." in name.parts or not item.isfile():
            raise SystemExit("This download has an invalid file.")
        path = target.joinpath(*name.parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with package.extractfile(item) as source, path.open("xb") as output:
            shutil.copyfileobj(source, output)
        path.chmod(item.mode & 0o755)
PYTHON
if [ "${1:-}" = "--check" ]; then
    sh "$folder/ARCHIVE_ROOT/install-linux.sh" --check
    exit 0
fi
sh "$folder/ARCHIVE_ROOT/install-linux.sh" --no-page
if [ "${1:-}" != "--no-page" ] && [ -t 0 ] && [ -t 1 ]; then
    "$HOME/.local/bin/arf" app
fi
exit 0
ARF_PACKAGE_PAYLOAD
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    suffix = "-linux.tar.gz"
    if not args.archive.name.endswith(suffix):
        parser.error("give the Linux release archive")
    data = args.archive.read_bytes()
    root = args.archive.name.removesuffix(suffix)
    if not root.startswith("arf-") or not all(char.isdecimal() or char in "arf-." for char in root):
        parser.error("invalid release archive name")
    header = HEADER.replace("ARCHIVE_SHA256", hashlib.sha256(data).hexdigest()).replace("ARCHIVE_ROOT", root)
    body = "\n".join(wrap(base64.b64encode(data).decode("ascii"), 76))
    with args.output.open("x", encoding="ascii", newline="\n") as stream:
        stream.write(header + body + "\n")
    args.output.chmod(0o755)
    print(args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
