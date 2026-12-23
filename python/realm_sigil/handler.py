"""HTTP handler helpers for Python web servers."""

import json
import os
import platform
import re
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

from . import DESCRIBE_ARGS, generate_name, version_dict

_start_time = time.time()
_start_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Seconds any one git call may take. A stale index.lock, a network filesystem or a
# credential/gpg prompt must not hang the /api/version request handler (issue #12).
GIT_TIMEOUT = 5

# After a failed probe, serve the unknowns for this long before trying git again, so a
# hanging git costs one request a timeout instead of serializing every request behind it.
GIT_RETRY_AFTER = 30

# The sigil's own build outputs (#21 item 4): an UNTRACKED .git_info (deploy-banner.sh) or version.json
# (static/build.sh), or the temp file of either's atomic write, is what the last build left, not a change to the source,
# so it never makes the next build dirty. A tracked file of either name that changed still counts. The same pattern is
# in js/handler.js, deploy-banner.sh, static/build.sh and go/ldflags.mk.
OWN_OUTPUT = re.compile(r"^\?\? (?:.*/)?(?:\.git_info|version\.json|\.git_info\.[^/]*|\.version\.json\.[^/]*)$")


def porcelain_dirty(porcelain: str) -> bool:
    """True when `git status --porcelain` lists anything but the sigil's own untracked outputs."""
    return any(line and not OWN_OUTPUT.match(line) for line in porcelain.splitlines())


_UNKNOWN = {"hash": "dev", "branch": "unknown", "dirty": False, "describe": ""}

# git describe's "there is no tag to describe with" messages (LC_ALL=C): an answer, not a failure.
_NO_TAG = ("No names found", "No tags can describe")

# abs project_dir -> (info, retry_at). retry_at is None for a good probe: it is kept for the
# life of the process. This is a PROCESS-START SNAPSHOT, not live repository status: the code
# a server is running cannot change without a restart, so the commit it was started from is
# the honest answer. A server that hot-reloads code calls _reset_git_cache() when it does.
_git_cache: dict[str, tuple[dict, float | None]] = {}
_dir_locks: dict[str, threading.Lock] = {}
_git_generation = 0  # bumped by _reset_git_cache(); a probe started before a reset is discarded
_git_lock = threading.Lock()  # guards the state above; never held across a git call


def _reset_git_cache() -> None:
    """Forget memoized git info (tests, or a server that hot-reloads its code)."""
    global _git_generation
    with _git_lock:
        _git_cache.clear()
        _git_generation += 1


def _probe_git(cwd: str) -> tuple[dict, bool]:
    """Run the three git probes. Returns (info, complete); incomplete results are retried."""

    def run(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, errors="replace", cwd=cwd,
            timeout=GIT_TIMEOUT, stdin=subprocess.DEVNULL, env=env,
        )

    try:
        head = run("rev-parse", "--short", "HEAD")
        if head.returncode != 0:
            # Not a repository (an rsync deploy), no commit yet, or a transient read error.
            # Telling those apart means parsing localized stderr; retrying after the cooldown
            # costs a non-repo deploy one fork per GIT_RETRY_AFTER instead.
            return dict(_UNKNOWN), False
        branch = run("rev-parse", "--abbrev-ref", "HEAD")
        # `status --porcelain` sees untracked files; `git diff --quiet` did not. Every untracked file is listed (all),
        # so the sigil's own outputs can be told apart from a new directory of source (#21 item 4).
        status = run("status", "--porcelain", "--untracked-files=all")
        # No version tag is the normal case for most projects: git exits 128 with one of _NO_TAG's messages, and
        # that is a complete answer (describe ""). Any OTHER failure is transient as far as we can tell, so the probe
        # is incomplete and retried after GIT_RETRY_AFTER rather than pinning an empty semver for the process
        # lifetime (xreview 11-13). LC_ALL=C so the message is matchable. GIT_TIMEOUT bounds each call, not the
        # probe: four calls can take up to 4 x GIT_TIMEOUT once.
        describe = run(*DESCRIBE_ARGS, env=dict(os.environ, LC_ALL="C", LANGUAGE="C"))
    except (OSError, subprocess.SubprocessError):
        # git missing, cwd gone, or a call timed out.
        return dict(_UNKNOWN), False

    info = {
        "hash": head.stdout.strip() or "dev",
        "branch": branch.stdout.strip() or "unknown",
        "dirty": porcelain_dirty(status.stdout),
        "describe": describe.stdout.strip() if describe.returncode == 0 else "",
    }
    described = describe.returncode == 0 or any(m in describe.stderr for m in _NO_TAG)
    # A repo whose branch or status probe failed is a transient state (e.g. index.lock):
    # report what we have, but never pin dirty=False for the process lifetime.
    return info, branch.returncode == 0 and status.returncode == 0 and described


def _read_git_info_file(cwd: str) -> dict | None:
    """The .git_info JSON that realm_sigil_git_info (deploy-banner.sh) bakes before an rsync deploy that leaves .git
    behind. Same file and same rules as js/handler.js readGitInfoFile, so both bindings name one tree alike (#21 item
    5). describe is None when the file predates it (issue #3)."""
    try:
        with open(os.path.join(cwd, ".git_info"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("hash"), str):
        return None
    return {"hash": d["hash"], "branch": d["branch"] if isinstance(d.get("branch"), str) else "unknown",
            "dirty": d.get("dirty") is True, "describe": d["describe"] if isinstance(d.get("describe"), str) else None}


def _live_describe(cwd: str) -> str:
    try:
        r = subprocess.run(["git", *DESCRIBE_ARGS], capture_output=True, text=True, errors="replace", cwd=cwd,
                           timeout=GIT_TIMEOUT, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def _git_info(project_dir: str | None = None) -> dict:
    """Gather git info for project_dir (default: cwd): the baked .git_info when there is one (as the JS handler),
    else live git, memoized per directory."""
    cwd = os.path.abspath(project_dir or os.getcwd())
    baked = _read_git_info_file(cwd)
    if baked is not None:
        if baked["describe"] is None:
            # an older file: live git's describe only for the SAME commit (as js/handler.js gitInfo, xreview 11-13)
            live = _live_describe(cwd)
            hexpart = live[live.rfind("-g") + 2:] if "-g" in live else ""
            same = bool(live and hexpart and (hexpart.startswith(baked["hash"]) or baked["hash"].startswith(hexpart)))
            baked["describe"] = live if same and baked["hash"] != "dev" else ""
        return baked

    def lookup() -> dict | None:
        with _git_lock:
            hit = _git_cache.get(cwd)
        if hit is not None and (hit[1] is None or time.monotonic() < hit[1]):
            return dict(hit[0])
        return None

    found = lookup()
    if found is not None:
        return found

    with _git_lock:
        dir_lock = _dir_locks.setdefault(cwd, threading.Lock())
    with dir_lock:  # one probe per directory at a time; other directories are not blocked
        found = lookup()  # another thread may have probed while we waited
        if found is not None:
            return found
        with _git_lock:
            generation = _git_generation
        info, complete = _probe_git(cwd)
        retry_at = None if complete else time.monotonic() + GIT_RETRY_AFTER
        with _git_lock:
            if generation == _git_generation:  # no reset happened while git ran
                _git_cache[cwd] = (info, retry_at)
        return dict(info)


def make_version_response(
    name: str,
    description: str,
    realm: str,
    repo: str,
    project_dir: str | None = None,
) -> dict:
    """Build a complete version response with live system info."""
    git = _git_info(project_dir)

    return version_dict(
        name=name,
        description=description,
        realm=realm,
        repo=repo,
        hash=git["hash"],
        branch=git["branch"],
        dirty=git["dirty"],
        describe=git.get("describe", ""),
        built=_start_iso,  # For Python, built ≈ started (no compilation)
        started=_start_iso,
        uptime=int(time.time() - _start_time),
        runtime=f"python{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        os_info=f"{sys.platform}/{platform.machine()}",
        host=socket.gethostname(),
        pid=os.getpid(),
    )


def version_handler(
    name: str,
    description: str,
    realm: str,
    repo: str,
    project_dir: str | None = None,
):
    """Return a handler function suitable for Python HTTP servers.

    Works with http.server.BaseHTTPRequestHandler-style servers.
    Returns a callable that produces (status_code, headers, body_bytes).
    """
    def handle():
        body = json.dumps(
            make_version_response(name, description, realm, repo, project_dir),
            indent=2,
        ).encode()
        headers = {
            "Content-Type": "application/json",
            "Cache-Control": "no-cache",
            "Access-Control-Allow-Origin": "*",
        }
        return 200, headers, body

    return handle
