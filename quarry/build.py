"""Turning lint results into review items: script suggestions, agent tasks, and comments.

Every finding ends up somewhere. A finding with a fixed replacement becomes a
script suggestion. Findings on rules with "fix": "agent" are grouped into one
agent task per paragraph, so the agent rewrites the paragraph as a whole.
Paragraphs with links or formatting can't be replaced without breaking them,
so there the task covers only the flagged sentence, or becomes a comment.
Post-wide metrics become goals. Post-wide and unplaced findings stay in the
lint view; the document gets one note on the title that says how the review
works. Every note in the document is a plain sentence (see notes.py).
"""
import re

from anchor import anchor
from metrics import metric_findings
from notes import comment_note, guide_note, script_note

LIGHT_MAX_FINDINGS = 3  # findings on the text (not post-wide counts) a light review can have

COUNT = re.compile(r"\s*\(\d+ found, \d+ allowed\)$")


def message(f):
    return COUNT.sub("", f["message"])


def comment(res, f, a, note=""):
    body = note or comment_note(res["id"], f.get("message", ""))
    return {"kind": "comment", "rule": res["id"], "anchor": a, "body": body}


def script_item(res, f, a):
    if a["formatted"]:
        return comment(res, f, a, f"{script_note(res['id'])} Try \"{f['replacement']}\" here.")
    return {"kind": "suggestion", "by": "script", "rule": res["id"], "anchor": a,
            "replacement": f["replacement"], "body": script_note(res["id"])}


def overlaps(a, b):
    return a["block_id"] == b["block_id"] and a["start"] < b["end"] and b["start"] < a["end"]


class Tasks:
    """Agent tasks, one per paragraph (or per sentence in a formatted paragraph)."""

    def __init__(self, loc):
        self.loc, self.by_key = loc, {}

    def scope(self, a):
        """(scope, anchor) the agent may rewrite for a finding at a, or None."""
        block = self.loc.by_id[a["block_id"]]
        whole = anchor(block, 0, len(block["text"]))
        if not whole["formatted"]:
            return "paragraph", whole
        s = self.loc.sentence_anchor(a["block_id"], *a["py"])
        return None if s["formatted"] else ("sentence", s)

    def add(self, a, finding):
        """Add a finding to its task; False when no task can hold it."""
        found = self.scope(a)
        src = found and self.loc.source(found[1]["block_id"], *found[1]["py"])
        if not src:
            return False
        scope, s = found
        key = (s["block_id"], s["start"], s["end"])
        if key not in self.by_key:
            self.by_key[key] = {"kind": "agent", "scope": scope, "anchor": s, "source": src, "findings": [],
                                "replacement": None, "recipe": None, "reason": None, "skip": None, "keep": None}
        self.by_key[key]["findings"].append(dict(finding, flagged=finding.get("flagged") or a["quote"]))
        return True

    def items(self):
        return list(self.by_key.values())


def finding_item(res, f, loc, tasks):
    """The review item for one finding on the text (None if it joined a task), or False if unplaced."""
    a = loc.place(f)
    if not a:
        return False
    if "replacement" in f:
        return script_item(res, f, a)
    if res["fix"] != "agent":
        return comment(res, f, a)
    entry = {"rule": res["id"], "severity": res["severity"], "message": message(f), "flagged": a["quote"]}
    return None if tasks.add(a, entry) else comment(res, f, a, f"{comment_note(res['id'])} The sentence has a link or "
                                                         "formatting, so it's yours to rephrase.")


def is_light(report, rules):
    """No serious flags in the writing: every AI-slop rule passes and only a few style findings
    sit on the text. Post-wide counts (short sentences) and format checks (frontmatter,
    pictures) say nothing about how the prose reads, so they don't count."""
    metric = {r["id"] for r in rules["rules"] if r["type"] == "metric"}
    failing = [r for r in report["results"] if r["status"] == "fail"]
    if any(r["category"] == "ai-slop" for r in failing):
        return False
    style = [r for r in failing if r["category"] == "style" and r["id"] not in metric]
    return sum(len(r["findings"]) for r in style) <= LIGHT_MAX_FINDINGS


def guide_comment(loc, avoid=(), light=False):
    """The note on the title that says how the review works; it stays open until the round ends."""
    return {"kind": "comment", "rule": "guide", "anchor": loc.first(avoid), "body": guide_note(light),  # rewritten at post time
            "light": light}


def metric_items(res, rule, report, loc, tasks):
    """Goal items for a failing post-wide metric (its findings join the paragraph tasks)."""
    if res["fix"] != "agent":
        return []
    goal, hits = metric_findings(res, rule, report, loc)
    for a, f in hits:
        tasks.add(a, f)
    return [goal] if goal else []


def rule_items(res, rule, report, loc, tasks):
    """Review items for one failing rule. Findings that can't be placed stay in the lint view."""
    if rule["type"] == "metric":
        return metric_items(res, rule, report, loc, tasks)
    return [item for item in (finding_item(res, f, loc, tasks) for f in res["findings"]) if item]


def dedupe_script(items):
    """Two patterns on the same words make one suggestion."""
    out = []
    for it in items:
        if it["kind"] == "suggestion" and any(o["kind"] == "suggestion" and overlaps(o["anchor"], it["anchor"])
                                              for o in out):
            continue
        out.append(it)
    return out


def build(report, loc, rules):
    """Review items for a lint report on the post that loc was built from."""
    by_id, tasks = {r["id"]: r for r in rules["rules"]}, Tasks(loc)
    items = [it for res in report["results"] if res["status"] == "fail"
             for it in rule_items(res, by_id[res["id"]], report, loc, tasks)]
    scripts = [it for it in items if it["kind"] == "suggestion"]
    for t in tasks.items():  # the rewrite must carry these, since overlapping suggestions can't both apply
        t["script_fixes"] = [{"quote": sc["anchor"]["quote"], "replacement": sc["replacement"], "rule": sc["rule"]}
                             for sc in scripts if overlaps(sc["anchor"], t["anchor"])]
    guide = guide_comment(loc, {t["anchor"]["block_id"] for t in tasks.items()}, is_light(report, rules))
    goals = [it for it in items if it["kind"] == "goal"]
    rest = dedupe_script([it for it in items if it["kind"] != "goal"])
    return rest + tasks.items() + goals + [guide]
