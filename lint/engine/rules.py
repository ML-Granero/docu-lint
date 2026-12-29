"""Evaluating one rule from rules.json against a post."""
import re

from .assets import check_assets
from .grading import apply_suppression, level, rule_message
from .text import find


def check_headings(body, allow_title=False):
    """No # heading in the body (the title renders as the page's H1); no skipped levels."""
    findings, prev = [], 1
    for n, line in enumerate(body, 1):
        m = re.match(r"^(#{1,6})\s+\S", line)
        if not m:
            continue
        lvl = len(m.group(1))
        if lvl == 1 and not allow_title:
            findings.append({"line": n, "col": 0, "match": line.strip()[:60],
                             "message": "Top-level # heading in the body: the title already renders as the "
                                        "page's main heading. Use ## for sections."})
        elif lvl > prev + 1:
            findings.append({"line": n, "col": 0, "match": line.strip()[:60],
                             "message": f"Heading skips a level (H{prev} to H{lvl}). Use H{prev + 1}."})
        prev = lvl
    return findings


def _hits(r, ctx):
    return find(r["patterns"], ctx["prose"], ctx["slug"], r.get("case_sensitive", False))


def _pattern(r, res, ctx):
    hits, allowed = _hits(r, ctx), r.get("max", 0)
    res["value"] = f"{len(hits)} found, {allowed} allowed"
    if len(hits) > allowed:
        msg = rule_message(r, ctx["slug"])
        res["findings"] = [dict(h, message=f"{msg} ({res['value']})") for h in hits]


def _required(r, res, ctx):
    if not _hits(r, ctx):
        res["findings"].append({"line": None, "match": None, "message": rule_message(r, ctx["slug"])})


def _metric(r, res, ctx):
    val = ctx["metrics"][r["metric"]]
    res["value"] = val
    if ("max" in r and val > r["max"]) or ("min" in r and val < r["min"]):
        limit = f"max {r['max']}" if "max" in r else f"min {r['min']}"
        res["findings"].append({"line": None, "match": f"{r['metric']} = {val} ({limit})",
                                "message": rule_message(r, ctx["slug"])})


def _headings(r, res, ctx):
    res["findings"] = check_headings(ctx["body"], r.get("allow_title", False))


def _frontmatter(r, res, ctx):
    msg = rule_message(r, ctx["slug"])
    for f in r["fields"]:
        if not ctx["fm"].get(f):
            res["findings"].append({"line": 1, "match": f, "message": f"{msg} ({f})"})


def _assets(r, res, ctx):
    """Returns True when the check can't run (no website checkout)."""
    findings, res["note"] = check_assets(r, ctx)
    if findings is None:
        return True
    res["findings"] = findings
    return False


EVALUATORS = {"pattern": _pattern, "required": _required, "metric": _metric,
              "headings": _headings, "frontmatter": _frontmatter, "assets": _assets}


def evaluate(r, ctx):
    """One rule's result: status, findings, level, and severity."""
    res = {"id": r["id"], "category": r["category"], "severity": r.get("severity", "warning"),
           "fix": r.get("fix", "none"), "status": "pass", "findings": []}
    if EVALUATORS[r["type"]](r, res, ctx):
        res["status"] = "skipped"
        return res
    apply_suppression(r, res, ctx)
    if res["findings"]:
        res["status"] = "fail"
    res["level"] = level(r, res)
    return res
