"""The request the lint view's "Fix with my agent" button leaves for the agent.

The view writes it to a file; the agent picks it up with `push.py fix` when the
writer says "fix". Nothing has to watch the view's output.
"""
import datetime
import json
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "tmp" / "blog-quarry" / "handoff.json"


def write(post, site_ref=None, skip=""):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    request = {"post": str(post), "site_ref": site_ref, "skip": skip,
               "clicked": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    FILE.write_text(json.dumps(request, indent=2) + "\n")
    return request


def take():
    """The latest request, removed so a second "fix" doesn't start the same round again; None if none."""
    if not FILE.exists():
        return None
    request = json.loads(FILE.read_text())
    FILE.unlink()
    return request
