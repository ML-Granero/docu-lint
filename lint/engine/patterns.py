"""Matching rule patterns on a post's lines, with their fixed replacements."""
import re


def replacement(m, template):
    """A pattern's fixed replacement for one match, keeping a capital at the start."""
    out = m.expand(template)
    if out and m.group(0)[:1].isupper() and out[:1].islower():
        out = out[0].upper() + out[1:]
    return out


def find(patterns, body, slug="", case_sensitive=False):
    """Matches of each pattern: a regex string, or {"pattern": ..., "replace": ...}."""
    hits = []
    for p in patterns:
        src, template = (p, None) if isinstance(p, str) else (p["pattern"], p.get("replace"))
        rx = re.compile(src.replace("{slug}", re.escape(slug)), 0 if case_sensitive else re.I)
        for n, line in enumerate(body, 1):
            for x in rx.finditer(line):
                hit = {"line": n, "col": x.start(), "match": x.group(0)}
                if template is not None:
                    hit["replacement"] = replacement(x, template)
                hits.append(hit)
    return sorted(hits, key=lambda h: (h["line"], h["col"]))
