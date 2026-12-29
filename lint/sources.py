"""Where the browser view gets posts: drafts, posts opened from the terminal,
posts live on the website, and blog posts in website PRs."""
import importlib
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lint  # noqa: E402

from engine import config  # noqa: E402

DRAFTS = config.site_path("drafts_dir") or HERE.parent / "drafts"
RULES = HERE / "rules.json"
LOCAL = {}  # posts passed with server.py --post: name shown in the view -> path


def drafts():
    return sorted(p.name for p in DRAFTS.glob("*.md*") if not p.name.endswith(".brief.md"))


def rules(profile="blog"):
    return config.load_rules(RULES, profile)


def site():
    """(website repo path, published ref, blog folder) from the asset rule's settings."""
    site = config.site()
    repo = lint.find_site_repo()
    if not repo:
        raise FileNotFoundError(lint.SITE_MISSING)
    return repo, site.get("published_ref", "origin/HEAD"), site.get("content_dir", "").strip("/")


def git(repo, *args):
    return lint.tool("git", "-C", repo, *args, check=True).stdout


def published():
    repo, ref, blog = site()
    git(repo, "fetch", "-q", "origin")
    return sorted(Path(p).name for p in git(repo, "ls-tree", "--name-only", f"{ref}:{blog}").split()
                  if p.endswith(".md"))


def fetch_pr(repo, n):
    """Fetch a website PR's head; returns its local ref."""
    pr_ref = f"refs/remotes/origin/pr/{n}"
    git(repo, "fetch", "-q", "origin", f"+pull/{n}/head:{pr_ref}")
    return pr_ref


def pr_posts(n):
    """Fetch a website PR's head and list the blog posts it adds or changes."""
    repo, ref, blog = site()
    pr_ref = fetch_pr(repo, n)
    base = git(repo, "merge-base", ref, pr_ref).strip()
    files = git(repo, "diff", "--name-only", "--diff-filter=AM", base, pr_ref, "--", blog).split()
    meta = lint.tool("gh", "pr", "view", n, "--repo", lint.WEBSITE_REMOTE, "--json", "title,state,url")
    info = json.loads(meta.stdout) if meta.returncode == 0 else {}
    return {"pr": n, "ref": pr_ref, **info,
            "posts": [Path(f).name for f in files if re.fullmatch(rf"{re.escape(blog)}/[^/]+\.md", f)]}


def lint_file(path, label, skip=(), site_ref=None, profile="blog"):
    lint.reload_engine()  # pick up lint edits without restarting the server
    importlib.reload(lint)
    report = lint.run(path, rules(profile), site_ref, skip)
    report["lines"] = lint.text.read_text(path).split("\n")
    report["file"] = label
    return report


def _website_post(source, name, skip, pr, profile):
    """Lint a post from the website repo (live, or in a PR) via a temporary copy."""
    repo, ref, blog = site()
    if source == "pr":
        if not re.fullmatch(r"\d+", pr or ""):
            raise ValueError("PR must be a number")
        ref = fetch_pr(repo, pr)  # a PR link can be opened before the PR was listed
    if not re.fullmatch(r"[\w.-]+\.md", name):
        raise FileNotFoundError(name)
    text = git(repo, "show", f"{ref}:{blog}/{name}")
    with tempfile.TemporaryDirectory() as d:  # lint.run takes a path; keep the slug as the name
        path = Path(d) / name
        path.write_text(text)
        where = f"PR #{pr}" if source == "pr" else ref
        return lint_file(path, f"{lint.WEBSITE_REMOTE} {where}: {blog}/{name}", skip,
                         ref if source == "pr" else None, profile)


def post_file(source, name, pr=None):
    """(post path, website ref for its pictures or None) for the post open in the view.

    Website posts are copied into tmp/blog-quarry/<post>/ under their own name,
    so the next step works on a real file.
    """
    if source == "local":
        return LOCAL[name], None
    if source == "draft":
        if name not in drafts():
            raise FileNotFoundError(name)
        return DRAFTS / name, None
    repo, ref, blog = site()
    if source == "pr":
        if not re.fullmatch(r"\d+", pr or ""):
            raise ValueError("PR must be a number")
        ref = fetch_pr(repo, pr)
    if not re.fullmatch(r"[\w.-]+\.md", name):
        raise FileNotFoundError(name)
    path = HERE.parent / "tmp" / "blog-quarry" / Path(name).stem / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(git(repo, "show", f"{ref}:{blog}/{name}"))
    return path, ref if source == "pr" else None


def lint_source(source, name, skip=(), pr=None, profile="blog"):
    if source == "local":
        if name not in LOCAL:
            raise FileNotFoundError(name)
        return lint_file(LOCAL[name], str(LOCAL[name]), skip, profile=profile)
    if source == "draft":
        if name not in drafts():
            raise FileNotFoundError(name)
        return lint_file(DRAFTS / name, f"drafts/{name}", skip, profile=profile)
    return _website_post(source, name, skip, pr, profile)
