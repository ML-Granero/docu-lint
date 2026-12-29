"""Quarry HTTP calls for the lint-to-Quarry step. Standard library only.

Writes are limited to creating a document, adding comments and suggestions,
and resolving the tool's own guide note at the end: this step never edits a
post's text or decides on the writer's items.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path


ALLOWED_OPS = {"comment.add", "suggestion.add"}
AGENT_ID = "ai:docu-lint"


class QuarryError(Exception):
    pass


def server_url(explicit=None):
    """--server, then $QUARRY_SERVER, then site.json's quarry_server."""
    url = explicit or os.environ.get("QUARRY_SERVER") or _site_server()
    if not url:
        raise QuarryError("no Quarry server: pass --server, set QUARRY_SERVER, or set quarry_server in site.json")
    return checked(url.rstrip("/"))


def _site_server():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lint"))
    from engine import config
    return config.site().get("quarry_server")


def checked(url):
    """Only http(s) URLs are opened."""
    if not url.startswith(("https://", "http://")):
        raise QuarryError(f"Quarry server must be an http(s) URL: {url}")
    return url


def parse_doc_url(url):
    """(server, secret) from a tmp document URL such as https://host/tmp/<secret>."""
    m = re.match(r"^(https?://[^/]+)/(?:v1/)?tmp/(?:documents/)?([0-9a-f]+)", url.strip())
    if not m:
        raise QuarryError(f"not a Quarry tmp document URL: {url}")
    return m.group(1), m.group(2)


class Doc:
    def __init__(self, server, secret):
        self.server, self.secret = checked(server.rstrip("/")), secret
        self.api = f"{self.server}/v1/tmp/documents/{secret}"

    @property
    def url(self):
        return f"{self.server}/tmp/{self.secret}"  # nosec B108: a URL path, not a file

    @classmethod
    def create(cls, server, markdown):
        res = _request("POST", f"{checked(server.rstrip('/'))}/v1/tmp/documents", {"content": markdown})
        return cls(server, res["document"]["path"])

    def markdown(self):
        req = urllib.request.Request(self.api, headers={"X-Agent-Id": AGENT_ID})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310: checked() allows http(s) only
                return r.read().decode()
        except urllib.error.URLError as e:
            raise QuarryError(f"can't read the Quarry document: {e}") from None

    def blocks(self):
        return _request("GET", f"{self.api}/blocks")

    def review(self):
        return _request("GET", f"{self.api}/review")

    def _guide_ops(self, guide_marks, make_op):
        """One op per open note of the tool's own whose text starts with one of guide_marks."""
        notes = [c for c in self.review().get("comments", [])
                 if (c.get("body") or "").startswith(tuple(guide_marks)) and c.get("by") == "Docu Lint"]
        if not notes:
            return None
        return _request("POST", f"{self.api}/transactions", {
            "client_tx_id": f"docu-lint-{uuid.uuid4()}", "base_clock": self.blocks()["document_clock"],
            "actor": {"kind": "agent", "id": AGENT_ID, "label": "Docu Lint"},
            "ops": [make_op(c) for c in notes]})

    def resolve_guide(self, *guide_marks):
        """Resolve the tool's own "how this review works" note; it touches nothing else."""
        return self._guide_ops(guide_marks, lambda c: {"op": "comment.resolve", "item_id": c["id"]})

    def edit_guide(self, body, *guide_marks):
        """Rewrite the tool's own guide note; it touches nothing else."""
        return self._guide_ops(guide_marks, lambda c: {"op": "comment.edit", "item_id": c["id"], "body": body})

    def add(self, ops, base_clock, label):
        """Post comments and suggestions in one transaction, signed with label."""
        bad = {op["op"] for op in ops} - ALLOWED_OPS
        if bad:
            raise QuarryError(f"refusing ops other than comments and suggestions: {sorted(bad)}")
        if not ops:
            return None
        return _request("POST", f"{self.api}/transactions", {
            "client_tx_id": f"docu-lint-{uuid.uuid4()}", "base_clock": base_clock,
            "actor": {"kind": "agent", "id": AGENT_ID, "label": label}, "ops": ops})


def _request(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Content-Type": "application/json", "X-Agent-Id": AGENT_ID})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310: checked() allows http(s) only
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        raise QuarryError(f"{method} {url.split('/documents/')[0]}/…: HTTP {e.code} {detail}") from None
    except urllib.error.URLError as e:
        raise QuarryError(f"can't reach Quarry at {url.split('/v1/')[0]}: {e.reason}") from None
