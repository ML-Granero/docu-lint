"""Comparing the Quarry version of a post with the lint results it started from.

When the writer is done in Quarry, the document's current text is saved under
the post's own file name, linted again, and compared with the snapshot taken at
prepare time. The new file is what the next lint review opens on.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lint"))
import lint  # noqa: E402


def snapshot(report):
    """The lint numbers worth comparing: counts by rule, metrics, AI-likeness, Rooms mix."""
    rooms = report.get("plugins", {}).get("rooms", {}).get("details", {})
    return {"counts": {r["id"]: len(r["findings"]) for r in report["results"]},
            "metrics": report["metrics"],
            "ai_likeness": (report.get("ai_likeness") or {}).get("score"),
            "rooms_mix": rooms.get("mix")}


def save_version(review, review_path, markdown):
    """Write the document's text to <review file>.quarry/<post file name> and return the path."""
    path = review_path.with_name(f"{review_path.stem}.quarry") / Path(review["post"]).name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown)
    return path


def _row(name, before, after):
    return f"  {name:<28} {before!s:>10}  ->  {after!s:<10}"


def mark(b, a):
    """How a rule's finding count moved."""
    if a == 0:
        return "fixed"
    if b == 0:
        return "new"
    if a == b:
        return "open"
    return "better" if a < b else "worse"


def _metric_lines(before, after):
    return [_row(m, before["metrics"].get(m), v) for m, v in sorted(after["metrics"].items())
            if before["metrics"].get(m) != v]


def _rule_lines(before, after):
    rules = sorted(set(before["counts"]) | set(after["counts"]))
    pairs = [(r, before["counts"].get(r, 0), after["counts"].get(r, 0)) for r in rules]
    return [_row(r, b, a) + f"  {mark(b, a)}" for r, b, a in pairs if b or a]


def _rooms_line(before, after):
    was, now = before.get("rooms_mix"), after.get("rooms_mix")
    if not (was and now):
        return []
    mix = " / ".join(f"R{k} {was[k]}% -> {now.get(k)}%" for k in sorted(was))
    return [f"  {'Rooms mix':<28} {mix}"]


def lines(before, after):
    """The comparison, one line per rule or number that changed."""
    return ([_row("AI-likeness", before["ai_likeness"], after["ai_likeness"])]
            + _metric_lines(before, after) + _rule_lines(before, after) + _rooms_line(before, after))


def compare(review, review_path, markdown, rules, skip=()):
    """(path of the saved version, comparison lines)."""
    path = save_version(review, review_path, markdown)
    report = lint.run(path, rules, review.get("site_ref"), skip=set(skip))
    return path, ["Lint before Quarry -> Quarry version now:", *lines(review["lint"], snapshot(report))]
