"""Post-wide metrics as goals plus the places that drive them.

The lint reports em-dash density and sentence rhythm for the whole post. For
the agent this becomes a goal ("drop at least 9 of the 13 em-dashes") and one
finding per em-dash or short sentence, so each lands in its paragraph's task.
"""
import math

EMDASH = "—"


def _emdash(rule, metrics, loc):
    wc = max(metrics["word_count"], 1)
    count = round(metrics["emdash_per_1000_words"] * wc / 1000)
    target = count - math.floor(rule["max"] * wc / 1000)
    goal = f"Drop at least {target} of the {count} em-dashes across the post (max {rule['max']} per 1,000 words)."
    hits = [(a, {"flagged": EMDASH, "message": "Em-dash. " + goal}) for a in loc.occurrences(EMDASH)]
    return target, goal, hits


def _rhythm(rule, loc):
    sents = loc.sentences(prose_only=True)
    short = [s for s in sents if len(s["quote"].split()) <= 8]
    n, words = len(sents), sum(len(s["quote"].split()) for s in sents)
    if not n:
        return 0, "", []
    if rule["metric"] == "short_sentence_pct":
        lim = rule["max"] / 100
        target = math.ceil((len(short) - lim * n) / (1 - lim))
        goal = (f"Merge or lengthen at least {target} of the {len(short)} sentences of 8 words or fewer "
                f"(max {rule['max']}% of sentences).")
    else:
        target = math.ceil(n - words / rule["min"])
        goal = f"End with at least {target} fewer sentences, so they average {rule['min']} words."
    return target, goal, [(s, {"flagged": s["quote"], "message": "Short sentence. " + goal}) for s in short]


def metric_findings(res, rule, report, loc):
    """(goal or None, [(anchor, finding)]) for a failing post-wide metric."""
    metrics = report["metrics"]
    if rule["metric"] == "emdash_per_1000_words":
        target, goal, hits = _emdash(rule, metrics, loc)
    else:
        target, goal, hits = _rhythm(rule, loc)
    if target <= 0 or not hits:
        return None, []
    limit = ("max", rule["max"]) if "max" in rule else ("min", rule["min"])
    found = [(a, dict(f, rule=res["id"], severity=res["severity"])) for a, f in hits]
    return {"kind": "goal", "rule": res["id"], "metric": rule["metric"], "value": metrics[rule["metric"]],
            "limit": limit, "target": target, "goal": goal}, found
