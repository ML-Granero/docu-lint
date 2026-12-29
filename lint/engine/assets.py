"""Author picture and image checks: expected folder, and the file exists in the website repo."""
import re
from pathlib import Path

from . import config
from .tools import SITE_MISSING, asset_exists, find_site_repo, repo_of

IMAGE = re.compile(r"!\[[^\]]*\]\(\s*([^)\s]+)|<img[^>]*\bsrc=[\"']([^\"']+)")


def repo_path(path):
    """Where a post's asset path lives in the website repo (folders from site.json).

    `/x` is served from the public folder; `./x` or `x` is relative to the post.
    """
    site = config.site()
    if path.startswith("/"):
        return f"{site.get('public_dir', 'public').strip('/')}/{path.lstrip('/')}"
    parts = []
    for seg in f"{site.get('content_dir', '').strip('/')}/{path}".split("/"):
        if seg == "..":
            parts = parts[:-1]
        elif seg not in ("", "."):
            parts.append(seg)
    return "/".join(parts)


def fm_line(raw, key):
    """Line number of a frontmatter field (1 if absent)."""
    return next((n for n, line in enumerate(raw, 1) if line.startswith(key + ":")), 1)


class Checker:
    """Collects findings for one post's assets against one website ref."""

    def __init__(self, rule, repo, ref):
        self.rule, self.repo, self.ref, self.findings = rule, repo, ref, []

    def check(self, line, what, path, folders):
        if re.match(r"^(https?:)?//", path):
            return  # external URL: not a repo asset
        if not any(path.startswith(f) for f in folders):
            self.findings.append({"line": line, "match": path,
                                  "message": f"Wrong folder: {what} should live under {' or '.join(folders)}"})
        where = repo_path(path)
        if not asset_exists(self.repo, self.ref, where):
            self.findings.append({"line": line, "match": path,
                                  "message": f"Missing file: {what} not found at {where} on {self.ref}"})


def _author_picture(r, ctx, checker):
    """Optional on the site, but expected; must match the byline. Returns assets checked."""
    a, fm = r.get("author_image"), ctx["fm"]
    if not (a and fm.get("author")):
        return 0
    name = re.sub(r"[^a-z0-9]+", "-", fm["author"].lower()).strip("-")
    path, line = fm.get(a["field"]), fm_line(ctx["raw"], a["field"])
    if not path:
        checker.findings.append({"line": fm_line(ctx["raw"], "author"), "match": a["field"], "level": "yellow",
                                 "message": f"No `{a['field']}`: the author box will show a name without a picture "
                                            f"(expected {a['folder']}{name}.<ext>)"})
        return 0
    checker.check(line, f"author picture for {fm['author']}", path, [a["folder"]])
    if Path(path).stem != name:
        checker.findings.append({"line": line, "match": path,
                                 "message": f"Author picture name doesn't match the byline "
                                            f"\"{fm['author']}\" (expected {name}.<ext>)"})
    return 1


def _other_images(r, ctx, checker):
    """Picture fields in the frontmatter and images in the body. Returns assets checked."""
    folders, count = r["image_folders"], 0
    for key in r.get("image_fields", []):
        if ctx["fm"].get(key):
            count += 1
            checker.check(fm_line(ctx["raw"], key), f"frontmatter `{key}`", ctx["fm"][key], folders)
    for n, line in enumerate(ctx["body"], 1):
        for x in IMAGE.finditer(line):
            count += 1
            checker.check(n, "image in post", x.group(1) or x.group(2), folders)
    return count


def check_assets(r, ctx):
    """Two controls per asset: (1) path is in the expected folder, (2) the file exists.

    Returns (findings, note), or (None, reason) when no website checkout is found.
    """
    repo = repo_of(ctx["path"]) or find_site_repo()
    if not repo:
        return None, SITE_MISSING
    ref = ctx["site_ref"] or config.site().get("published_ref", "origin/HEAD")
    checker = Checker(r, repo, ref)
    count = _author_picture(r, ctx, checker)
    count += _other_images(r, ctx, checker)
    return checker.findings, f"checked {count} asset(s) against {ref}"
