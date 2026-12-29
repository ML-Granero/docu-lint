"""Turning the agent's work into suggestions, comments, or a request to retry.

A rewrite that passes the checks becomes a suggestion. One that fails gets one
more try; after that it becomes a comment. A task the writer asked to skip, or
the agent kept as is, becomes a comment when it has findings beyond post-wide
counts.
"""
import re
from pathlib import Path

import scope
from narrow import narrowed
from notes import FAILED, kept_note, rewrite_note

MAX_ATTEMPTS = 2
GUIDE = Path(__file__).resolve().parent / "REWRITE.md"


def recipes(guide=GUIDE):
    """{rule id: {recipe ids}} from REWRITE.md: '### Title (`rule`, ...)' then '- **`recipe`**: ...'."""
    out, rules = {}, []
    for line in guide.read_text().split("\n"):
        if line.startswith("### "):
            rules = re.findall(r"`([\w-]+)`", line)
        m = re.match(r"- \*\*`([\w-]+)`\*\*", line)
        if m:
            for r in rules:
                out.setdefault(r, set()).add(m.group(1))
    return out


def recipe_problem(it, known):
    """A reason the task's recipe is missing or unknown, or None."""
    rules = {f["rule"] for f in it["findings"]}
    rule, _, name = (it.get("recipe") or "").partition("/")
    if not name:
        return f"no recipe named: use rule-id/recipe from REWRITE.md for one of {sorted(rules)}"
    if rule not in rules or name not in known.get(rule, set()):
        return f"unknown recipe {it['recipe']}: pick one listed in REWRITE.md for {sorted(rules)}"
    return None


def agent_body(it, light=False):
    return rewrite_note(it.get("reason"), it.get("script_fixes", []), light)


def script_fix_problem(it):
    """A reason the rewrite lacks a script fix inside its paragraph, or None.

    Product names are checked case-sensitively ("Github" must not survive);
    other phrases ignoring case ("might potentially", "the the", "!!").
    """
    text = it.get("replacement") or ""
    missing = [x for x in it.get("script_fixes", [])
               if (x["quote"] in text if x["rule"] == "product-names" else x["quote"].lower() in text.lower())]
    if missing:
        return "doesn't include the script fixes: " + "; ".join(f"{x['quote']} → {x['replacement']}" for x in missing)
    return None


def _attempt(it, problem):
    """Record a check result; True when the item gets one more try."""
    it["attempts"] = it.get("attempts", 0) + 1
    it["problem"] = problem
    return bool(problem) and it["attempts"] < MAX_ATTEMPTS


def _kept(it, checker, out):
    """Skip or keep: a comment for findings that aren't post-wide counts."""
    named = [f for f in it["findings"] if f["rule"] not in checker.metric_rules]
    if named:
        note = kept_note(it["skip"], skipped=True) if it.get("skip") else kept_note(it["keep"])
        out["comments"].append(note_comment(dict(it, findings=named), note))


def _resolve_task(it, checker, known, out, light=False):
    if it.get("skip") or it.get("keep"):
        _kept(it, checker, out)
        return None
    problem = recipe_problem(it, known) or script_fix_problem(it) or scope.problem(it) or checker.check_task(it)
    if _attempt(it, problem):
        return problem
    if problem:
        out["comments"].append(note_comment(it, FAILED))
    else:
        anchor_, text = narrowed(it["anchor"], it["replacement"])
        out["suggestions"].append(dict(it, body=agent_body(it, light), post_anchor=anchor_, post_replacement=text))
    return None


def resolve_agent_items(review, checker):
    """Split agent work into (suggestions, comments, retry reasons)."""
    out, retry, known = {"suggestions": [], "comments": []}, {}, recipes()
    for i, it in enumerate(review["items"]):
        if it["kind"] == "agent":
            problem = _resolve_task(it, checker, known, out, review.get("light", False))
            if problem:
                retry[i] = problem
    return out["suggestions"], out["comments"], retry


def folded(review, suggestions):
    """Indexes of script suggestions carried by a posted rewrite, so they aren't posted on their own."""
    from build import overlaps
    return {i for i, it in enumerate(review["items"]) if it["kind"] == "suggestion"
            and any(overlaps(it["anchor"], s["anchor"]) for s in suggestions if s.get("script_fixes"))}


def check_together(review, suggestions, checker):
    """(retry reason or None, note for the writer or None) for all agent rewrites applied at once.

    Each rewrite is checked alone first; together they can still tip a post-wide
    count (merging sentences raises the share of short ones), or fall short of a
    post-wide goal.
    """
    edits = [(s["source"], s["replacement"]) for s in suggestions]
    targeted = {f["rule"] for s in suggestions for f in s["findings"]}
    goals = [it for it in review["items"] if it["kind"] == "goal"]
    problems, advice = checker.check_together(edits, targeted, goals)
    review["together_attempts"] = review.get("together_attempts", 0) + bool(problems)
    if problems and review["together_attempts"] < MAX_ATTEMPTS:
        return "; ".join(problems), None
    notes = problems + advice
    return None, ("Post-wide counts, advice only: " + "; ".join(notes) + ".") if notes else None


def note_comment(it, note):
    return {"kind": "comment", "anchor": it["anchor"], "body": note}
