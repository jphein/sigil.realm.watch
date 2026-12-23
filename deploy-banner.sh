#!/usr/bin/env bash
# realm-sigil deploy helpers — source this in any project's deploy script
#
# Usage:
#   source ~/Projects/realm-sigil/deploy-banner.sh
#
#   # At the TOP of deploy (before rsync):
#   realm_sigil_git_info .git_info
#   realm_sigil_pre "signal"                    # prints bold sigil name
#
#   # ... rsync, restart, etc ...
#
#   # At the END of deploy (after service is up):
#   realm_sigil_post "http://host:port/api/version"  # prints live version

REALM_SIGIL_PYTHON="$HOME/Projects/realm-sigil/python"

# Realm → ANSI color mapping (matches Treasure Hoard palette)
_realm_color() {
    case "$1" in
        fantasy)  echo "32" ;;  # green (emerald)
        tarot)    echo "35" ;;  # magenta (amethyst)
        oracle)   echo "35" ;;  # magenta (amethyst)
        void)     echo "37" ;;  # white (dim)
        forge)    echo "33" ;;  # yellow (gold)
        signal)   echo "36" ;;  # cyan (sapphire)
        stellar)  echo "35" ;;  # magenta (pink)
        *)        echo "33" ;;  # yellow default
    esac
}

# Generate .git_info JSON for projects that don't have git on the server
realm_sigil_git_info() {
    local outfile="${1:-.git_info}"
    local HASH BRANCH DIRTY BUILT DESCRIBE
    # python3 writes the JSON below; this file's realm_sigil_pre/post already needed it, so it is not new, but a
    # missing one must fail loudly here rather than leave a deploy with no .git_info at all.
    command -v python3 >/dev/null 2>&1 || { echo "realm_sigil_git_info: python3 is required to write $outfile" >&2; return 1; }
    HASH=$(git rev-parse --short HEAD 2>/dev/null || echo "dev")
    BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")
    # porcelain, like the python and js handlers: staged and untracked changes count (git diff --quiet saw neither)
    # a FAILED status inside a work tree is not proof of clean: count it dirty (xreview 11-16 backfill of #20)
    DIRTY=false
    # the sigil's own untracked outputs (.git_info, version.json, their atomic-write temps) are what the last build
    # left, not a source change (#21 item 4); same pattern as the handlers' OWN_OUTPUT; every untracked file listed
    if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
      if st=$(git status --porcelain --untracked-files=all 2>/dev/null); then
        st=$(printf '%s\n' "$st" | LC_ALL=C grep -v -E '^[?][?] (.*/)?([.]git_info|version[.]json|[.]git_info[.][^/]*|[.]version[.]json[.][^/]*)$' || true)
        [ -n "$st" ] && DIRTY=true
      else DIRTY=true; fi
    fi
    BUILT=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    # Nearest version tag, for the semver/build fields (issue #3); "" without one.
    DESCRIBE=$(git describe --tags --match 'v[0-9]*.[0-9]*.[0-9]*' --long 2>/dev/null || true)
    # Written by a JSON encoder, from the environment: a branch or tag may legally contain a double quote
    # (feature"x), which broke the old hand-written heredoc JSON for every reader (xreview 11-13).
    H="$HASH" B="$BRANCH" D="$DIRTY" T="$BUILT" X="$DESCRIBE" python3 -c '
import json, os, sys, tempfile
e = os.environ
out = sys.argv[1]
# a temp file in the same directory and a rename: a reader never sees half a file, a failed write leaves the old one,
# and a hard link to the old file is not rewritten through (#21 item 3)
fd, tmp = tempfile.mkstemp(prefix=".git_info.", dir=os.path.dirname(os.path.abspath(out)))
try:
    with os.fdopen(fd, "w") as f:
        json.dump({"hash": e["H"], "branch": e["B"], "dirty": e["D"] == "true", "built": e["T"], "describe": e["X"]}, f)
        f.write("\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, out)
except BaseException:
    os.unlink(tmp)
    raise
' "$outfile"
}

# Pre-deploy banner: bold gold sigil name from local git state
# Args: realm (e.g. "signal", "fantasy", "forge")
realm_sigil_pre() {
    local realm="${1:-fantasy}"
    local git_info="${2:-.git_info}"
    if [ ! -f "$git_info" ]; then
        realm_sigil_git_info "$git_info"
    fi
    local SIGIL
    SIGIL=$(python3 -c "
import sys; sys.path.insert(0, '$REALM_SIGIL_PYTHON')
import json; from realm_sigil import generate_name
gi = json.load(open('$git_info'))
dirty = ' (dirty)' if gi['dirty'] else ''
print(f'{generate_name(gi[\"hash\"], \"$realm\")}{dirty}')
" 2>/dev/null || echo "?")
    local color=$(_realm_color "$realm")
    echo -e "\033[1;${color}m✦ $SIGIL\033[0m"
}

# Post-deploy banner: fetch live version from running service
# Args: version_url (e.g. "http://10.0.6.138:8080/api/version")
realm_sigil_post() {
    local version_url="$1"
    if [ -z "$version_url" ]; then return; fi

    local VERSION
    VERSION=$(curl -s --connect-timeout 3 "$version_url" 2>/dev/null) || return 0

    local VER_NAME VER_HASH VER_DIRTY VER_REALM
    VER_NAME=$(echo "$VERSION" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('version','?'))" 2>/dev/null)
    VER_HASH=$(echo "$VERSION" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('hash','?'))" 2>/dev/null)
    VER_DIRTY=$(echo "$VERSION" | python3 -c "import sys,json; d=json.load(sys.stdin); print('(dirty)' if d.get('dirty') else '')" 2>/dev/null)
    VER_REALM=$(echo "$VERSION" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('realm','?'))" 2>/dev/null)

    local color=$(_realm_color "$VER_REALM")
    echo ""
    echo -e "  \033[1;${color}m✦ $VER_NAME $VER_DIRTY\033[0m"
    echo -e "    \033[2mhash: $VER_HASH · realm: $VER_REALM\033[0m"
}

# Backwards compat alias
realm_sigil_banner() { realm_sigil_post "$@"; }
