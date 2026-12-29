"""Keeping each rewrite to what Phase 1 flagged.

A rewrite must address at least one of its findings, and every change it makes
must fall inside a flagged sentence or the sentence right next to one (two
sentences merged). An edit the lint didn't ask for is rejected, however good.
"""
import difflib
import re

from anchor import SENTENCE_END

TOKEN = re.compile(r"\w+|\s+|[^\w\s]")
EMDASH = "—"
RHYTHM = {"short-sentences", "sentence-length"}


def sentences(text):
    """(start, end) of each sentence in text."""
    bounds = [0] + [m.end() for m in SENTENCE_END.finditer(text)] + [len(text)]
    return [(s, e) for s, e in zip(bounds, bounds[1:]) if text[s:e].strip()]


def _short(text):
    return sum(1 for s, e in sentences(text) if len(text[s:e].split()) <= 8)


def _flagged(text, findings):
    """Indexes of the sentences a finding points at."""
    spans, hit = sentences(text), set()
    for f in findings:
        mark = EMDASH if f["rule"] == "emdash-density" else f.get("flagged") or ""
        for i, (s, e) in enumerate(spans):
            piece = text[s:e]
            if mark and (mark in piece or (f["rule"] in RHYTHM and piece.strip() == mark.strip())):
                hit.add(i)
    return hit


def _changes(old, new):
    """(start, end) in old of every changed stretch."""
    a = [(m.group(0), m.start()) for m in TOKEN.finditer(old)]
    b = [m.group(0) for m in TOKEN.finditer(new)]
    out = []
    for op, i1, i2, _, _ in difflib.SequenceMatcher(None, [t for t, _ in a], b, autojunk=False).get_opcodes():
        if op != "equal":
            start = a[i1][1] if i1 < len(a) else len(old)
            end = a[i2 - 1][1] + len(a[i2 - 1][0]) if i2 > i1 else start
            out.append((start, end))
    return out


def outside_problem(old, new, findings):
    """A reason the rewrite changes text away from its findings, or None."""
    spans, flagged = sentences(old), _flagged(old, findings)
    if not flagged:
        return None  # nothing to anchor on (a heading, a one-sentence task): the whole text is in scope
    allowed = {j for i in flagged for j in (i - 1, i, i + 1) if 0 <= j < len(spans)}
    for start, end in _changes(old, new):
        touched = {i for i, (s, e) in enumerate(spans) if s <= end and start < e or (start == end and s <= start <= e)}
        if not touched & allowed:
            return f"changes text the lint didn't flag (\"{old[start:end].strip()[:40]}\"): change only what the findings point to"
    return None


def counts_problem(old, new, findings):
    """For a task whose findings are all post-wide counts: a reason it fixes none of them, or None."""
    rules = {f["rule"] for f in findings}
    if rules - RHYTHM - {"emdash-density"}:
        return None  # phrase findings: check_task already requires them to clear
    if "emdash-density" in rules and new.count(EMDASH) < old.count(EMDASH):
        return None
    if rules & RHYTHM and (_short(new) < _short(old) or len(sentences(new)) < len(sentences(old))):
        return None
    return "doesn't fix any flagged spot: fix one of the findings, or keep the paragraph"


def problem(item):
    """A reason the rewrite strays from its findings, or None."""
    old, new = item["anchor"]["quote"], item.get("replacement") or ""
    return counts_problem(old, new, item["findings"]) or outside_problem(old, new, item["findings"])
