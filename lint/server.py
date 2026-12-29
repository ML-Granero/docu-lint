#!/usr/bin/env python3
"""Local browser view for the blog lint.

Usage:
  python3 lint/server.py                   # opens http://127.0.0.1:8765
  python3 lint/server.py --post FILE.md    # opens straight on that post
  python3 lint/server.py --pr N            # opens on the post in website PR N

If the port is taken, the next free one is used; the URL is printed.
Serves only this machine. Lints local drafts (drafts/), posts
live on the website (the published branch in site.json, in the local checkout), and
the blog posts in any website PR. Rules are re-read on every request.

"Fix with my agent" saves the request; the writer then says "fix" to their agent,
which runs `push.py fix` (see AGENTS.md). At startup the view warns when this
checkout is behind its remote.
"""
import argparse
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import freshness  # noqa: E402
import handoff  # noqa: E402
import sources  # noqa: E402

PORT = 8765
JSON, HTML, MARKDOWN = "application/json", "text/html", "text/markdown"


def _arg(q, key, default=""):
    return q.get(key, [default])[0]


def _pr(q):
    n = _arg(q, "n")
    if not n.isdigit():
        raise ValueError("PR must be a number")
    return json.dumps(sources.pr_posts(int(n)))


def _lint(q):
    skip = {x for x in _arg(q, "skip").split(",") if x}
    if skip - set(sources.rules().get("plugins", {})):
        raise ValueError(f"unknown plugin(s): {', '.join(sorted(skip))}")
    report = sources.lint_source(_arg(q, "source", "draft"), q["file"][0], skip, _arg(q, "pr", None))
    return json.dumps(report, ensure_ascii=False)


HANDOFF = "FIX WITH AGENT:"


def _fix(q):
    """Hand the open post to the agent session that started this view.

    Saves the request for `push.py fix`, which the agent runs when the writer
    says "fix". The same command is printed and returned, so the page can show
    it for pasting into another session.
    """
    path, site_ref = sources.post_file(_arg(q, "source", "draft"), q["file"][0], _arg(q, "pr", None))
    skip = ",".join(x for x in _arg(q, "skip").split(",") if x)
    try:
        path = path.relative_to(HERE.parent)
    except ValueError:
        pass
    cmd = (f"python3 quarry/push.py prepare {quote_arg(path)}"
           + (f" --site-ref {site_ref}" if site_ref else "") + (f" --skip {skip}" if skip else ""))
    line = f"{HANDOFF} follow quarry/SUGGEST.md, starting with: {cmd}"
    handoff.write(path, site_ref, skip)
    print(line, flush=True)
    return json.dumps({"handoff": line})


def quote_arg(path):
    text = str(path)
    return text if all(c.isalnum() or c in "/._-" for c in text) else "'" + text.replace("'", "'\\''") + "'"


ROUTES = {  # path -> (content type, handler taking the query)
    "/": (HTML, lambda q: (HERE / "view.html").read_text()),
    "/api/drafts": (JSON, lambda q: json.dumps(sources.drafts())),
    "/api/local": (JSON, lambda q: json.dumps(sorted(sources.LOCAL))),
    "/api/published": (JSON, lambda q: json.dumps(sources.published())),
    "/api/pr": (JSON, _pr),
    "/api/rules": (JSON, lambda q: json.dumps(sources.rules(), ensure_ascii=False)),
    "/api/guide": (MARKDOWN, lambda q: (HERE / "GUIDE.md").read_text()),
    "/api/lint": (JSON, _lint),
}
POST_ROUTES = {"/api/fix": (JSON, _fix)}
STALE = None  # set at startup: a warning when this checkout is behind its remote
ROUTES["/api/freshness"] = (JSON, lambda q: json.dumps({"warning": STALE}))


def error_status(e):
    """HTTP code and message for an error. ToolError is looked up now, since the
    lint engine is reloaded on every request."""
    for kind, code, text in [(FileNotFoundError, 404, "not found: {}"),
                             (sources.lint.ToolError, 404, "{}"), (ValueError, 400, "{}")]:
        if isinstance(e, kind):
            return code, text.format(e)
    return 500, f"{type(e).__name__}: {e}"


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype=JSON):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.route(ROUTES)

    def do_POST(self):
        self.route(POST_ROUTES)

    def route(self, routes):
        url = urlparse(self.path)
        if url.path not in routes:
            self.send(404, json.dumps({"error": "not found"}))
            return
        ctype, handler = routes[url.path]
        try:
            self.send(200, handler(parse_qs(url.query)), ctype)
        except Exception as e:  # show errors in the page instead of crashing
            code, text = error_status(e)
            self.send(code, json.dumps({"error": text}))

    def log_message(self, *args):
        """Keep the terminal quiet: don't log every request."""


def register_posts(paths):
    """Posts given with --post appear under "Opened from terminal"."""
    for f in paths:
        path = Path(f).expanduser().resolve()
        if not path.is_file():
            sys.exit(f"error: no such post file: {f}")
        name = path.name if path.name not in sources.LOCAL else f"{path.parent.name}/{path.name}"
        sources.LOCAL[name] = path


def pr_query(n):
    """The view's query for a website PR's post; with several posts, the first one."""
    try:
        posts = sources.pr_posts(n)["posts"]
    except Exception as e:  # the view still opens; the PR can be loaded from the left
        print(f"warning: couldn't load PR #{n}: {e}", flush=True)
        return ""
    if not posts:
        print(f"warning: PR #{n} has no blog posts", flush=True)
        return ""
    if len(posts) > 1:
        print(f"PR #{n} has {len(posts)} posts ({', '.join(posts)}); opening {posts[0]}", flush=True)
    return f"/?source=pr&pr={n}&file={quote(posts[0])}"


def bind(first_port):
    """A server on the first free port of ten, since another view may already use one."""
    for port in range(first_port, first_port + 10):
        try:
            return ThreadingHTTPServer(("127.0.0.1", port), Handler)
        except OSError:
            continue
    sys.exit(f"error: ports {first_port}-{first_port + 9} are all in use")


def main():
    ap = argparse.ArgumentParser(description="Local browser view for the blog lint.")
    ap.add_argument("--post", action="append", default=[], metavar="FILE",
                    help="open the view on this post file (repeatable)")
    ap.add_argument("--pr", type=int, metavar="N", help="open the view on the blog post in this website PR")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-browser", action="store_true", help="print the URL without opening it")
    a = ap.parse_args()
    global STALE
    register_posts(a.post)
    STALE = freshness.warning()
    if STALE:
        print(f"warning: {STALE}", flush=True)
    server = bind(a.port)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    if a.pr:
        url += pr_query(a.pr)
    elif sources.LOCAL:
        url += f"/?source=local&file={quote(next(iter(sources.LOCAL)))}"
    print(f"Blog lint view running at {url}  (Ctrl+C to stop)", flush=True)
    if not a.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
