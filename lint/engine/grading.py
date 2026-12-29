"""Levels, lint-comment suppression, and per-category summaries."""


def rule_message(r, slug):
    return r["message"].replace("{slug}", slug)


def level(r, res):
    """green = pass; yellow = a near miss worth a look; red = clearly off.

    Near miss: a metric within 25% of its limit, or a pattern 1-2 hits over its
    allowance. Format, required and asset rules are red whenever they fail.
    """
    if res["status"] != "fail":
        return "green"
    if all(f.get("level") == "yellow" for f in res["findings"]):
        return "yellow"
    if r["type"] == "metric":
        val, lim = res["value"], r.get("max", r.get("min"))
        return "yellow" if lim and abs(val - lim) / lim <= 0.25 else "red"
    if r["type"] == "pattern" and r["category"] != "format":
        return "yellow" if len(res["findings"]) - r.get("max", 0) <= 2 else "red"
    return "red"


def _partition(rule_id, findings, ctx):
    """Split findings into (kept, switched off by a lint comment)."""
    kept, dropped = [], []
    for f in findings:
        off = ctx["off_by_line"].get(f["line"], set()) if f["line"] else ctx["off_whole"]
        (dropped if rule_id in off or "*" in off else kept).append(f)
    return kept, dropped


def apply_suppression(r, res, ctx):
    """Drop findings switched off by lint comments, and say how many."""
    kept, dropped = _partition(r["id"], res["findings"], ctx)
    if not dropped:
        return
    if r["type"] == "pattern":  # recount what's left against the allowance
        allowed = r.get("max", 0)
        res["value"] = f"{len(kept)} found, {allowed} allowed"
        msg = rule_message(r, ctx["slug"])
        kept = [dict(f, message=f"{msg} ({res['value']})") for f in kept] if len(kept) > allowed else []
    res["findings"], res["suppressed"] = kept, len(dropped)
    note = f"{len(dropped)} finding(s) switched off by lint comments"
    res["note"] = f"{res['note']}; {note}" if res.get("note") else note


def score_level(passed, total):
    pct = passed / total if total else 1
    if pct == 1:
        return "green"
    return "yellow" if pct >= 0.6 else "red"


def summarize(results):
    """Rules passed per category, skipping rules that didn't run."""
    summary = {}
    for res in results:
        if res["status"] == "skipped":
            continue
        c = summary.setdefault(res["category"], {"passed": 0, "total": 0})
        c["total"] += 1
        c["passed"] += res["status"] == "pass"
    for c in summary.values():
        c["level"] = score_level(c["passed"], c["total"])
    return summary
