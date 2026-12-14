#!/bin/sh
set -eu
if [ "$(uname -s)" != "Linux" ]; then
    printf '%s\n' 'This launcher is for Linux. Use install.py to detect your host.' >&2
    exit 2
fi
if ! command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'Install Python 3.11 or later, then run this launcher again.' >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
exec python3 -IB "$here/install.py" "$@"
