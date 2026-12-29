"""What's already in the Quarry document: open items to skip, and changes since prepare."""
import sys

import build


def pending(items, doc_review):
    """Leave out agent work on text that already has an open suggestion awaiting the writer."""
    open_ = [{"block_id": x["anchor"]["blockId"], "start": x["anchor"]["startOffset"],
              "end": x["anchor"]["endOffset"]}
             for x in doc_review.get("suggestions", []) if x.get("anchor")]
    out = []
    for it in items:
        if it["kind"] == "agent" and any(build.overlaps(it["anchor"], o) for o in open_):
            continue
        out.append(it)
    return out


def already_open(doc_review):
    """(block, quote, body) of open comments and suggestions, to skip on a re-run."""
    seen = set()
    for x in doc_review.get("comments", []) + doc_review.get("suggestions", []):
        anchor_ = x.get("anchor") or {}
        seen.add((anchor_.get("blockId"), x.get("quote"), x.get("body")))
    return seen


def check_unchanged(doc, review):
    """The current clock, if every anchored block still has the text it had at prepare time."""
    now = doc.blocks()
    if now["document_clock"] == review["base_clock"]:
        return now["document_clock"]
    texts = {b["block_id"]: b.get("text") for b in now["blocks"]}
    for it in review["items"]:
        if "anchor" in it and texts.get(it["anchor"]["block_id"]) != it["anchor"]["text"]:
            sys.exit("The Quarry document changed since prepare. Run prepare again with --doc.")
    return now["document_clock"]


AGENT_NAMES = {"Blog lint", "Claude", "Codex"}


def waiting(doc_review):
    """Open comments whose latest word is the writer's: a new comment, or a reply to one of ours."""
    out = []
    for c in doc_review.get("comments", []):
        if c.get("status") != "open":
            continue
        last = (c.get("replies") or [c])[-1]
        if last.get("by") not in AGENT_NAMES:
            out.append(c)
    return out


def still_open(doc_review, guide_prefixes):
    """(open suggestions, open comments) other than the tool's guide note."""
    sugg = [x for x in doc_review.get("suggestions", []) if x.get("status") == "open"]
    comm = [x for x in doc_review.get("comments", []) if x.get("status") == "open"
            and not (x.get("body") or "").startswith(tuple(guide_prefixes))]
    return len(sugg), len(comm)
