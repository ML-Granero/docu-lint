"""git/gh access and locating the website checkout."""
import os
import shutil
import subprocess  # nosec B404: only runs git and gh with fixed arguments, never a shell
from pathlib import Path

from . import config

REPO_ROOT = config.REPO_ROOT
WEBSITE_REMOTE = config.site().get("repo", "")  # owner/name of the website repo, from site.json
SITE_MISSING = (f"website checkout not found: clone {WEBSITE_REMOTE or 'the website repo (site.json: repo)'} "
                "next to this checkout, list it in site.json clone_candidates, or set BLOG_SITE_REPO to its path")


TimeoutExpired = subprocess.TimeoutExpired  # what tool() raises when a timeout runs out


class ToolError(Exception):
    """git or gh failed, or isn't installed."""


def tool(name, *args, check=False, timeout=None):
    """Run git or gh (resolved to its full path) with fixed arguments and no shell.

    Returns the CompletedProcess. With check=True, a failure raises ToolError. With a
    timeout, a command that takes longer raises subprocess.TimeoutExpired.
    """
    exe = shutil.which(name)
    if not exe:
        if check:
            raise ToolError(f"{name} not found on PATH")
        return subprocess.CompletedProcess([name, *args], 127, "", f"{name} not found")
    proc = subprocess.run([exe, *map(str, args)], capture_output=True, text=True, timeout=timeout)  # nosec B603
    if check and proc.returncode:
        raise ToolError(proc.stderr.strip() or f"{name} {args[0] if args else ''} failed")
    return proc


def is_website(path):
    """True when `path` is a git checkout whose origin is the site's website repo."""
    origin = tool("git", "-C", path, "remote", "get-url", "origin").stdout
    return bool(WEBSITE_REMOTE) and (Path(path) / ".git").exists() and WEBSITE_REMOTE in origin


def find_site_repo():
    """The local checkout of the site's website repo.

    $BLOG_SITE_REPO wins. Otherwise each site.json clone_candidate is tried, with
    relative paths resolved from this checkout, so a clone next to it is found on
    any machine. A candidate only counts if its origin is the site's repo.
    """
    env = os.environ.get("BLOG_SITE_REPO")
    for c in ([env] if env else []) + config.site().get("clone_candidates", []):
        path = Path(c).expanduser()
        path = path if path.is_absolute() else (REPO_ROOT / path).resolve()
        if is_website(path):
            return path
    return None


def repo_of(post):
    """The website checkout that contains this post file, if any."""
    top = tool("git", "-C", Path(post).resolve().parent, "rev-parse", "--show-toplevel").stdout.strip()
    origin = tool("git", "-C", top, "remote", "get-url", "origin").stdout if top else ""
    return Path(top) if WEBSITE_REMOTE and WEBSITE_REMOTE in origin else None


def asset_exists(repo, ref, path):
    """True when the file exists at `ref` in the website repo (not the working tree)."""
    return tool("git", "-C", repo, "cat-file", "-e", f"{ref}:{path}").returncode == 0
