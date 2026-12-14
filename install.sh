#!/bin/sh
# Adaptive Research Framework: install it, update it, or remove it.
#   sh install.sh            install or update
#   sh install.sh --remove   take it away again (your studies are not touched)
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
BASE="$HOME/.adaptive-research-framework"
APP="$BASE/app"
BIN="$HOME/.local/bin"
MARKET="arf-tools"
MARK="# Adaptive Research Framework"
LAUNCHER="$HOME/.local/share/applications/research-framework.desktop"
RECONNECT_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
RECONNECT_NAME="research-framework-reconnect.desktop"
MAC_APP="$HOME/Applications/Research Framework.command"
MAC_DESKTOP="$HOME/Desktop/Research Framework.command"

say() { printf '%s\n' "$*"; }
stop() { say ""; say "STOPPED. Nothing was changed. $*"; exit 1; }
is_arf_launcher() {
    [ ! -L "$BIN/arf" ] && [ -f "$BIN/arf" ] &&
        grep -qF ".adaptive-research-framework/app/plugin/bin/arf" "$BIN/arf"
}

if [ "${1:-}" = "--remove" ]; then
    if command -v claude >/dev/null 2>&1; then
        claude plugin marketplace remove "$MARKET" >/dev/null 2>&1 || true
    fi
    if is_arf_launcher; then
        rm -f "$BIN/arf"
    fi
    rm -f "$LAUNCHER" "$RECONNECT_DIR/$RECONNECT_NAME"
    if [ -f "$MAC_DESKTOP" ] && grep -qF ".local/bin/arf" "$MAC_DESKTOP"; then
        rm -f "$MAC_DESKTOP"
    fi
    if [ -f "$MAC_APP" ] && grep -qF "$MARK" "$MAC_APP"; then
        rm -f "$MAC_APP"
    fi
    rm -rf "$APP"
    say "Removed. Your studies and their records were not touched."
    exit 0
fi

# 1. Check everything first, so that a problem stops the install before any change.
SYSTEM=$(uname -s)
NO_PAGE=no
NO_REGISTER=no
for flag in "$@"; do
    case "$flag" in
        --no-page) NO_PAGE=yes ;;
        --no-register) NO_REGISTER=yes ;;
        --check) exec python3 -IB "$HERE/install.py" --check ;;
        *) stop "Unknown installer option: $flag" ;;
    esac
done
HAS_CLAUDE=no
if [ "$NO_REGISTER" = no ] && command -v claude >/dev/null 2>&1; then
    HAS_CLAUDE=yes
fi
command -v python3 >/dev/null 2>&1 || stop "Python is not installed. Install Python 3.11 or later, then run this again."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' || stop "Your Python is too old. Install Python 3.11 or later, then run this again."
[ -f "$HERE/plugin/bin/arf" ] && [ -f "$HERE/.claude-plugin/marketplace.json" ] || stop "Run this file from inside the unzipped framework folder."
if { [ -L "$BIN/arf" ] || [ -e "$BIN/arf" ]; } && ! is_arf_launcher; then
    stop "A different launcher already exists at $BIN/arf. Review it before installing."
fi

# 2. Stage the framework before replacing the app. Keep previous installs available for recovery.
PREVIOUS=""
if [ "$HERE" != "$APP" ]; then
    if [ "$SYSTEM" = Linux ] || [ "$SYSTEM" = Darwin ]; then
        # Only the private default installation lives here. Never change a
        # custom ARF_HOME, a symlink target, or the contents of a study.
        python3 -I - "$BASE" <<'PYTHON'
import os
import stat
import sys

base = sys.argv[1]
try:
    os.makedirs(base, mode=0o700, exist_ok=True)
    fd = os.open(base, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid():
            sys.exit("STOPPED. The default ARF directory belongs to another account. Check its owner before installing.")
        mode = stat.S_IMODE(info.st_mode)
        if mode & 0o002:
            sys.exit("STOPPED. Anyone can write to the default ARF directory. Review its contents and permissions before installing.")
        if mode & 0o020:
            # A 0.23.0 install under umask 0002 could create 0775. Never
            # implicitly reauthorize grants from a previously writable folder.
            try:
                os.stat("routing-providers.json", dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                os.fchmod(fd, mode & ~0o077)
                print("Made the default ARF directory owner-only for Hybrid setup.")
            else:
                sys.exit("STOPPED. The default ARF directory is group-writable and has saved provider data. Review ownership and approvals before removing group write access. See docs/MODEL_ASSIGNMENT.md.")
    finally:
        os.close(fd)
except OSError as exc:
    sys.exit(f"STOPPED. Cannot prepare the default ARF directory ({exc.strerror}). Check that it is an owned, accessible directory without a symbolic link.")
PYTHON
    else
        mkdir -p "$BASE"
    fi
    STAGED=$(mktemp -d "$BASE/install-arf.XXXXXX")
    trap 'rm -rf "$STAGED"' 0
    cp -R "$HERE/plugin" "$HERE/.claude-plugin" "$HERE/install.sh" "$HERE/install.py" "$STAGED/"
    find "$STAGED" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
    if [ "$SYSTEM" = Darwin ]; then
        # Finder and stand-alone Claude sessions can lack the install terminal's PATH.
        python3 -I - "$STAGED/plugin/hooks/hooks.json" <<'PYTHON'
import json, sys
from pathlib import Path

path = Path(sys.argv[1])
hooks = json.loads(path.read_text(encoding="utf-8"))
hooks["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = sys.executable
path.write_text(json.dumps(hooks, indent=2) + "\n", encoding="utf-8")
PYTHON
    fi
    if [ -e "$APP" ] || [ -L "$APP" ]; then
        PREVIOUS=$(mktemp -d "$BASE/previous-app.XXXXXX")
        mv "$APP" "$PREVIOUS/app"
    fi
    if ! mv "$STAGED" "$APP"; then
        if [ -n "$PREVIOUS" ]; then
            mv "$PREVIOUS/app" "$APP" || say "The previous app is available at $PREVIOUS/app"
        fi
        say "Could not publish the staged framework."
        exit 1
    fi
    trap - 0
fi

# 3. Register before changing the command or desktop launcher.
register_plugin() {
    claude plugin marketplace remove "$MARKET" >/dev/null 2>&1 || true
    claude plugin marketplace add "$APP" && claude plugin install "arf@$MARKET"
}
if [ "$HAS_CLAUDE" = yes ] && ! register_plugin; then
    say "Claude Code did not install the framework."
    if [ -n "$PREVIOUS" ]; then
        FAILED=$(mktemp -d "$BASE/failed-app.XXXXXX")
        if mv "$APP" "$FAILED/app" && mv "$PREVIOUS/app" "$APP"; then
            say "Restored the previous framework files from $PREVIOUS."
            register_plugin || say "Claude Code could not restore the previous plugin registration."
        else
            say "The previous framework files are available at $PREVIOUS/app."
        fi
        exit 1
    fi
    say "Continuing the first install. Claude Code needs its plugin before use. You can still select another assistant."
fi
if [ "$SYSTEM" = Linux ] || [ "$SYSTEM" = Darwin ]; then
    python3 -IB - "$APP/plugin/lib" <<'PYTHON' || say "Could not save the terminal's Codex path. Check the CLI path before reopening ARF."
import sys
sys.path.insert(0, sys.argv[1])
from arf_kernel.codex_host import remember
remember()
PYTHON
fi

# 4. Make the one word "arf" work in every terminal.
mkdir -p "$BIN"
quote_path() { python3 -I -c 'from shlex import quote; import sys; print(quote(sys.argv[1]))' "$1"; }
NEW_LAUNCHER=$(mktemp "$BIN/.arf.XXXXXX")
trap 'rm -f "$NEW_LAUNCHER"' 0
if [ "$SYSTEM" = Darwin ]; then
    # Pin the installation interpreter and include the usual CLI locations.
    PYTHON=$(python3 -I -c 'import sys; print(sys.executable)')
    printf '#!/bin/sh\nexport PATH=%s:%s:"$PATH":/opt/homebrew/bin:/usr/local/bin\nexec %s %s "$@"\n' \
        "$(quote_path "$BIN")" "$(quote_path "$(dirname "$PYTHON")")" "$(quote_path "$PYTHON")" \
        "$(quote_path "$APP/plugin/bin/arf")" > "$NEW_LAUNCHER"
else
    printf '#!/bin/sh\nexport PATH=%s:"$PATH"\nexec python3 %s "$@"\n' \
        "$(quote_path "$BIN")" "$(quote_path "$APP/plugin/bin/arf")" > "$NEW_LAUNCHER"
fi
chmod 700 "$NEW_LAUNCHER"
mv -f "$NEW_LAUNCHER" "$BIN/arf"
trap - 0

REOPEN=""
case ":$PATH:" in
    *":$BIN:"*) ;;
    *)
        case "${SHELL:-}" in
            */zsh) PROFILE="$HOME/.zshrc" ;;
            */bash) PROFILE="$HOME/.bashrc" ;;
            *) PROFILE="$HOME/.profile" ;;
        esac
        if ! grep -qF "$MARK" "$PROFILE" 2>/dev/null; then
            printf '\nexport PATH="$HOME/.local/bin:$PATH"  %s\n' "$MARK" >> "$PROFILE"
        fi
        REOPEN="yes"
        ;;
esac

# 5. An icon, so that the page can be opened without typing.
case "$SYSTEM" in
    Darwin)
        if mkdir -p "$HOME/Applications" && [ ! -L "$MAC_APP" ] &&
            { [ ! -e "$MAC_APP" ] || grep -qF "$MARK" "$MAC_APP"; } &&
            printf '#!/bin/sh\n%s\nexec %s app\n' "$MARK" "$(quote_path "$BIN/arf")" > "$MAC_APP" &&
            chmod +x "$MAC_APP"; then
            say "Reopen the app from $MAC_APP"
        else
            say "Could not add the macOS shortcut. Open the app with $BIN/arf app."
        fi
        # Older desktop shortcuts point at the same stable executable.
        ;;
    *)
        mkdir -p "$(dirname "$LAUNCHER")"
        case "$BIN/arf" in
            *[!A-Za-z0-9/._-]*) DESKTOP_EXEC='/bin/sh -c "exec \\"\\$HOME/.local/bin/arf\\" app"' ;;
            *) DESKTOP_EXEC="$BIN/arf app" ;;
        esac
        printf '[Desktop Entry]\nType=Application\nName=Research Framework\nComment=Open the Research Framework page\nExec=%s\nTerminal=true\nCategories=Education;Science;\n' "$DESKTOP_EXEC" > "$LAUNCHER"
        if command -v xdg-mime >/dev/null 2>&1; then
            mkdir -p "$RECONNECT_DIR"
            # The URL is only a trigger. The launched command never reads it.
            cat > "$RECONNECT_DIR/$RECONNECT_NAME" <<'ENTRY'
[Desktop Entry]
Type=Application
Name=Research Framework
NoDisplay=true
Terminal=true
Exec=/bin/sh -c "exec \\"\\$HOME/.local/bin/arf\\" app" arf-reconnect %u
MimeType=x-scheme-handler/arf-open;
ENTRY
            xdg-mime default "$RECONNECT_NAME" x-scheme-handler/arf-open >/dev/null 2>&1 ||
                say "Open Research Framework from your applications menu if the browser asks to reconnect."
        fi
        ;;
esac

# 6. Individual external skills are available from the study app after setup.

say ""
say "Done. The research framework is installed."
if [ -n "$PREVIOUS" ]; then
    say "Previous framework files are available at $PREVIOUS/app."
fi
say ""
say "From now on, you open the framework with these two words:"
say ""
say "    arf app"
say ""
say "A page opens in your browser. Everything happens on that page: you check the setup, start a study,"
say "talk to the research lead, read what the team wrote, allow runs and take your decisions."
say "On first use, Settings opens without a selection. Choose an assistant and model, then save."
say "For a local model, start the service on this computer and select Refresh models."
if [ "$NO_REGISTER" = yes ]; then
    say "Skipped Claude Code registration. Run this installer without --no-register before using Claude Code."
fi
if [ "$SYSTEM" = Linux ]; then
    say "If Codex is missing, choose Set up Codex there."
fi
say "  - You can also look for \"Research Framework\" among your programs."
say "  - Keep this window open while you use the page. The page stops when this window closes."
if [ -n "$REOPEN" ]; then
    say "  - In a new terminal window the two words work. In this window they may not work yet."
fi

# 7. Open the page now, if a person is sitting at this terminal.
if [ "$NO_PAGE" = no ] && [ -t 0 ] && [ -t 1 ]; then
    say ""
    exec "$BIN/arf" app
fi
