"""Saving the Quarry version of a post to its website PR as a new commit.

The commit goes on top of the PR's branch, so it shows in the PR's activity and
can be reverted like any other. Nothing is force-pushed, and the PR itself
(title, description, branch history) is not edited. It refuses when the PR has
new commits since the review started, so nobody's work is overwritten.
"""
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lint"))
import lint  # noqa: E402

PR_REF = re.compile(r"^refs/remotes/origin/pr/(\d+)$")


class SaveError(Exception):
    pass


def pr_number(review):
    m = PR_REF.match(review.get("site_ref") or "")
    return int(m.group(1)) if m else None


def site_repo():
    repo = lint.find_site_repo()
    if not repo:
        raise SaveError(lint.SITE_MISSING)
    return repo


def _git(repo, *args):
    res = lint.tool("git", "-C", repo, *args)
    if res.returncode:
        raise SaveError(f"git {' '.join(map(str, args[:2]))}: {res.stderr.strip()[:300]}")
    return res.stdout.strip()


def head_of(repo, review):
    """The PR's head commit as fetched for this review (recorded at prepare)."""
    return _git(repo, "rev-parse", review["site_ref"])


def pr_info(n):
    res = lint.tool("gh", "pr", "view", n, "--repo", lint.WEBSITE_REMOTE, "--json",
                    "headRefName,headRefOid,isCrossRepository,state,url")
    if res.returncode:
        raise SaveError(f"can't read PR #{n}: {res.stderr.strip()[:300]}")
    return json.loads(res.stdout)


def check_pr(n, review):
    info = pr_info(n)
    if info["state"] != "OPEN" or info["isCrossRepository"]:
        raise SaveError(f"PR #{n} is {info['state'].lower()}{' and from a fork' if info['isCrossRepository'] else ''}: "
                        "not saving to it.")
    if review.get("pr_head") and info["headRefOid"] != review["pr_head"]:
        raise SaveError(f"PR #{n} has new commits since this review started. Run a new round on it instead, "
                        "so those commits aren't overwritten.")
    return info


def commit_and_push(repo, info, post_name, text, message):
    """Commit text as the post on top of the PR head and push; return the new commit sha, or None if unchanged."""
    with tempfile.TemporaryDirectory() as d:
        work = Path(d) / "pr"
        _git(repo, "fetch", "-q", "origin", info["headRefName"])
        _git(repo, "worktree", "add", "-q", "--detach", str(work), info["headRefOid"])
        try:
            target = work / "src" / "content" / "blog" / post_name
            if target.exists() and target.read_text() == text:
                return None
            target.write_text(text)
            _git(work, "add", str(target.relative_to(work)))
            _git(work, "commit", "-q", "-m", message)
            _git(work, "push", "-q", "origin", f"HEAD:refs/heads/{info['headRefName']}")
            return _git(work, "rev-parse", "HEAD")
        finally:
            _git(repo, "worktree", "remove", "--force", str(work))


def message(post_name, comparison):
    lines = [f"Apply blog lint review of {post_name}", "",
             "Changes accepted in a Quarry review of the blog lint findings.", "", *comparison]
    return "\n".join(lines)
