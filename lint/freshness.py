"""Is this checkout behind its remote? An old checkout runs an old view and old playbooks."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine.tools import TimeoutExpired, tool  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


def _git(*args, timeout=15):
    return tool("git", "-C", REPO, *args, timeout=timeout)


def behind(fetch=True):
    """How many commits the current branch is behind its upstream, or None when unknown
    (no upstream, offline, not a git checkout)."""
    try:
        if fetch:
            _git("fetch", "-q")
        out = _git("rev-list", "--count", "HEAD..@{upstream}")
    except (OSError, TimeoutExpired):
        return None
    return int(out.stdout.strip()) if out.returncode == 0 and out.stdout.strip().isdigit() else None


def warning(fetch=True):
    """One plain line for the person, or None when up to date or unknown."""
    n = behind(fetch)
    if not n:
        return None
    return (f"This copy of the tool is {n} commit{'s' if n != 1 else ''} behind its remote, so it may"
            " be an old version. Update it with: git pull --ff-only")
