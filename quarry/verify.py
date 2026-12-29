"""Checking agent rewrites before they are posted as suggestions.

A rewrite passes when it is more than a punctuation swap and, in a copy of
the post with it applied:
- the findings it was written for are gone (post-wide metrics are judged
  together, against their goals),
- no rule has more findings than before, and
- numbers, links, inline code, and product names are unchanged.
"""
import difflib
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lint"))
import lint  # noqa: E402

FACTS = [
    re.compile(r"\d[\d,.]*\s*[%xX]?"),             # numbers
    re.compile(r"https?://\S+|\]\([^)]*\)"),         # links
    re.compile(r"`[^`]*`"),                          # inline code
    re.compile(r"\b[A-Z][a-z]+[A-Z][A-Za-z]*\b|\b[A-Z]{2,}\b|\b[A-Z][a-z]+\.js\b"),  # GitHub, CI, Node.js
]


def facts(text):
    return Counter((i, m.group(0).strip()) for i, rx in enumerate(FACTS) for m in rx.finditer(text))


def fixed_names(rules):
    """Wrong spellings the product-names rule fixes, so a rewrite may correct them."""
    r = next((r for r in rules["rules"] if r["id"] == "product-names"), None)
    return {p["replace"] for p in (r or {}).get("patterns", []) if isinstance(p, dict)}


WORD = re.compile(r"[a-z0-9']+")


def _letters(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


PUNCTUATION_RECIPES = {"parenthesize-aside": "(", "introduce-list": ":"}  # REWRITE.md recipes that are punctuation


def _recipe_move(old, new, recipe):
    """True when a punctuation-only change is the move the named recipe calls for."""
    mark = PUNCTUATION_RECIPES.get((recipe or "").partition("/")[2])
    return bool(mark) and new.count(mark) > old.count(mark) and new.count("—") < old.count("—")


def swap_only(old, new, recipe=None):
    """A reason to reject a rewrite that only moved punctuation or barely changed the words.

    A dash turned into parentheses (parenthesize-aside) or a colon (introduce-list)
    is allowed: that is the recipe. A dash turned into a comma is not.
    """
    if _recipe_move(old, new, recipe):
        return None
    if _letters(old) == _letters(new):
        return "punctuation swap only: restructure the sentence (see REWRITE.md)"
    a, b = WORD.findall(old.lower()), WORD.findall(new.lower())
    if "—" in old and difflib.SequenceMatcher(None, a, b).ratio() >= 0.97:
        return "barely changed besides punctuation: restructure the sentence (see REWRITE.md)"
    return None


REVERSED_FRAME = re.compile(r"\brather than\b|,\s*not\s+(?:a|an|the|just|because)\b|\bless \w+ than\b", re.I)


def frame_swap(old, new, rules):
    """A reason to reject an "It isn't X. It's Y." fix that just reverses the frame."""
    if "not-x-its-y" in rules and len(REVERSED_FRAME.findall(new)) > len(REVERSED_FRAME.findall(old)):
        return 'reversed frame ("rather than", ", not …"): restructure instead (see REWRITE.md)'
    return None


COUNT_TALK = re.compile(r"\d|%|\b(limit|goal|count|threshold|metric)s?\b", re.I)


def near_copy(old, new):
    """True when a rewrite keeps nearly every word of the original, in order."""
    a, b = WORD.findall(old.lower()), WORD.findall((new or "").lower())
    return bool(a and b) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.9


def mostly_cosmetic(pairs, light=False):
    """A reason to hold a full review whose rewrites mostly keep the original words.

    pairs: (original, rewrite) for every rewrite. One small fix is fine; a review
    made mostly of them hasn't rewritten anything. Light reviews want small edits.
    """
    if light or len(pairs) < 3:
        return None
    n = sum(near_copy(old, new) for old, new in pairs)
    if n * 2 > len(pairs):
        return (f"{n} of {len(pairs)} rewrites barely change the words. This post needs real rewrites:"
                " rebuild those sentences following REWRITE.md, or keep them")
    return None


def hints(item, old, light=False):
    """Soft notes for the agent, never a rejection: a rewrite that barely changes the words
    (consider keeping the paragraph), or a reason that cites a count instead of the prose."""
    out = []
    if not light and near_copy(old, item.get("replacement")):  # light reviews want small edits
        out.append("barely changes the words: if the paragraph already reads well, keep it instead")
    if COUNT_TALK.search(item.get("reason") or ""):
        out.append("the note cites a count: say what reads better instead")
    return out


def apply(raw_lines, edits):
    """The post's lines with each (source range, replacement) applied, last first."""
    lines = list(raw_lines)
    for ((l1, c1), (l2, c2)), text in sorted(edits, key=lambda e: e[0][0], reverse=True):
        merged = lines[l1 - 1][:c1] + text + lines[l2 - 1][c2:]
        lines[l1 - 1:l2] = [merged]
    return lines


def source_text(raw_lines, rng):
    (l1, c1), (l2, c2) = rng
    if l1 == l2:
        return raw_lines[l1 - 1][c1:c2]
    return " ".join([raw_lines[l1 - 1][c1:]] + raw_lines[l1:l2 - 1] + [raw_lines[l2 - 1][:c2]])


class Checker:
    def __init__(self, post, rules, site_ref=None):
        self.post, self.rules, self.site_ref = Path(post), rules, site_ref
        self.raw = self.post.read_text().split("\n")
        self.before = self.run(self.raw)
        self.names = fixed_names(rules)
        self.metric_rules = {r["id"] for r in rules["rules"] if r["type"] == "metric"}

    def run(self, lines):
        """Lint a copy of the post (same file name, so slug-based rules behave the same)."""
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / self.post.name
            copy.write_text("\n".join(lines))
            report = lint.run(copy, self.rules, self.site_ref, skip={"rooms"})
        counts = {r["id"]: len(r["findings"]) for r in report["results"]}
        return {"counts": counts, "metrics": report["metrics"]}

    def facts_problem(self, old, new):
        before, after = facts(old), facts(new)
        for name in self.names:  # "Github" -> "GitHub" is a fix, not a changed fact
            after.pop((3, name), None)
            before = Counter({k: v for k, v in before.items() if not (k[0] == 3 and k[1].lower() == name.lower())})
        if before != after:
            lost = [k[1] for k in (before - after)]
            added = [k[1] for k in (after - before)]
            return "changes facts: " + ", ".join(
                ([f"drops {lost}"] if lost else []) + ([f"adds {added}"] if added else []))
        return None

    def new_findings(self, after):
        worse = [r for r, n in after["counts"].items() if n > self.before["counts"].get(r, 0)]
        return f"adds findings: {', '.join(worse)}" if worse else None

    def check_task(self, item):
        """None if a rewrite passes, else the reason it fails.

        Findings from post-wide metrics (em-dashes, short sentences) needn't
        clear one by one; check_together judges those against their goals.
        """
        new = item.get("replacement")
        if not new or not new.strip():
            return "no replacement written"
        old = source_text(self.raw, item["source"])
        named = {f["rule"] for f in item["findings"]}
        problem = (swap_only(old, new, item.get("recipe")) or frame_swap(old, new, named)
                   or self.facts_problem(old, new))
        if problem:
            return problem
        after = self.run(apply(self.raw, [(item["source"], new)]))
        problem = self.new_findings(after)
        if problem:
            return problem
        rules = {f["rule"] for f in item["findings"]} - self.metric_rules
        still = [r for r in rules if after["counts"].get(r, 0) >= self.before["counts"].get(r, 0)]
        return f"doesn't clear: {', '.join(still)}" if still else None

    def check_together(self, edits, targeted, goals=()):
        """(problems, advice) with all the rewrites applied at once.

        New findings outside the rules the rewrites target are problems: they
        block posting. Post-wide goals still missed are advice: counts point at
        where to look, they never force an edit.
        """
        after = self.run(apply(self.raw, edits)) if edits else self.before
        counts = {r: n for r, n in after["counts"].items() if r not in targeted}
        problems = [f"together, the rewrites {p}" for p in [self.new_findings({"counts": counts})] if p] if edits else []
        advice = []
        for g in goals:
            kind, limit = g["limit"]
            value = after["metrics"][g["metric"]]
            if (value > limit) if kind == "max" else (value < limit):
                where = "with every rewrite applied" if edits else "as the post stands"
                advice.append(f"{g['rule']} is {value} {where} ({kind} {limit})")
        return problems, advice
