#!/usr/bin/env python3
"""Rooms plugin: which Room a blog post reads as, and how to strengthen it.

Deterministic: counts the signal families in rooms.json, so the same file
always gets the same result. Advisory only; it never fails a post.

Usage (from the docu-lint repository root):
  python3 lint/plugins/rooms/rooms.py POST.md [POST.md ...]
  python3 lint/plugins/rooms/rooms.py FOLDER        collection overview
  Add --json for machine-readable output.

As a lint plugin, the lint calls run(post) with the post's path, slug,
frontmatter, and raw lines. Parsing, scoring, and suggestions live in the
rooms_*.py modules next to this file.
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from rooms_parse import paragraphs, words  # noqa: E402,F401
from rooms_score import ROOMS, level_of, mix_of, ranges, score_paragraph, top_room  # noqa: E402,F401
from rooms_suggest import advise  # noqa: E402

SETTINGS = HERE / "rooms.json"
TONES = {"focused": "green", "mostly": "green", "leaning": "yellow", "mixed": "yellow",
         "not-enough": "none"}


def load_settings(path=SETTINGS, *, product=None, domain=None):
    cfg = json.loads(Path(path).read_text())
    if product is not None:
        cfg["product"] = product.strip()
    if domain is not None:
        cfg["domain"] = domain.strip().lower()
    brand, host = cfg["product"], cfg["domain"]
    def expand(value):
        if isinstance(value, str):
            return value.replace("{brand}", brand or "your product").replace("{host}", host)
        if isinstance(value, list):
            return [expand(v) for v in value]
        if isinstance(value, dict):
            return {k: expand(v) for k, v in value.items()}
        return value
    cfg = expand(cfg)
    # An empty field must never match a word boundary or the sample brand.
    product_pattern = re.escape(brand) if brand else r"(?!)"
    domain_pattern = re.escape(host) if host else r"(?!)"
    cfg["product_rx"] = re.compile(r"(?<!\w)" + product_pattern + r"(?!\w)", re.I)
    for fam in cfg["families"]:
        fam["domain"] = host
        fam["rx"] = [re.compile(p.replace("{product}", product_pattern)
                                .replace("{domain}", domain_pattern), re.I | re.M)
                     for p in fam.get("patterns", [])]
    return cfg


def score_all(parts, cfg):
    """Number, size, and score every paragraph; returns (parts, all hits)."""
    all_hits = []
    for i, p in enumerate(parts):
        p["index"], p["words"] = i, words(p)
        p["points"], hits = score_paragraph(p, cfg)
        all_hits += hits
    return parts, all_hits


def sections_of(parts, full):
    """The mix and leading Room of each section (heading)."""
    sections = []
    for title in dict.fromkeys(p["section"] for p in parts):
        sp = [p for p in parts if p["section"] == title]
        smix, _ = mix_of(sp, full)
        slead = top_room(smix)
        sections.append({"title": title, "line": sp[0]["section_line"], "mix": smix,
                         "lead": slead, "share": smix[slead], "words": sum(p["words"] for p in sp)})
    return sections


def evidence(all_hits):
    """Hits grouped by signal family: label, Room, total count, and lines."""
    by_family = {}
    for h in all_hits:
        f = by_family.setdefault(h["family"], {"label": h["label"], "room": h["room"],
                                               "count": 0, "lines": []})
        f["count"] += h["count"]
        f["lines"].append(h["line"])
    return by_family


def because_text(by_family, lead):
    """The leading Room's three strongest families, with where they appear."""
    top = sorted((f for f in by_family.values() if f["room"] == lead), key=lambda f: -f["count"])[:3]

    def where(lines):
        shown = sorted(set(lines))
        return ranges(shown[:4]) + (", …" if len(shown) > 4 else "")

    return "; ".join(f"{f['label']} (lines {where(f['lines'])})" for f in top)


def analyze(lines, slug, cfg=None):
    cfg = cfg or load_settings()
    parts, all_hits = score_all(paragraphs(lines), cfg)
    full = cfg.get("full_weight_points", 4)
    mix, counted = mix_of(parts, full)
    total_words = sum(p["words"] for p in parts)
    coverage = round(100 * counted / total_words) if total_words else 0
    level, lead, share, gap = level_of(mix, coverage, cfg["levels"])
    sections, by_family = sections_of(parts, full), evidence(all_hits)
    level, summary, suggestions, minor = advise({
        "level": level, "lead": lead, "share": share, "mix": mix, "parts": parts,
        "hits": all_hits, "slug": slug, "sections": sections, "coverage": coverage,
        "total_words": total_words, "because": because_text(by_family, lead)}, cfg)
    return {
        "name": "rooms", "title": "Rooms", "level": level, "tone": TONES[level],
        "summary": summary, "suggestions": suggestions, "minor": minor,
        "details": {"mix": mix, "lead": lead, "share": share, "gap": gap,
                    "coverage": coverage, "sections": sections,
                    "evidence": sorted(by_family.values(), key=lambda f: (f["room"], -f["count"]))},
    }


def run(post, settings=None):
    """Lint plugin entry point. `post` has path, slug, frontmatter, and lines."""
    return analyze(post["lines"], post["slug"], load_settings(settings or SETTINGS))


def collection(results):
    """Word-weighted mix and level counts across several posts."""
    totals, weight, leads = {r: 0.0 for r in ROOMS}, 0, {}
    for r in (r for r in results if r["level"] != "not-enough"):
        d = r["details"]
        w = sum(s["words"] for s in d["sections"])
        weight += w
        for room in ROOMS:
            totals[room] += w * d["mix"][room]
        leads[d["lead"]] = leads.get(d["lead"], 0) + 1
    mix = {room: round(totals[room] / weight) if weight else 0 for room in ROOMS}
    return {"posts": len(results), "mix": mix, "leading_room_counts": leads}


def post_files(paths):
    """Post files from the arguments; a folder expands to its .md/.mdx posts."""
    files = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(x for x in p.iterdir()
                            if x.suffix in (".md", ".mdx") and not x.name.endswith(".brief.md"))
        else:
            files.append(p)
    return files


def print_result(r):
    d = r["details"]
    print(r["file"])
    print(f"  {r['summary']}")
    print("  Mix: " + " · ".join(f"Room {x} {d['mix'][x]}%" for x in ROOMS) + f"  (coverage {d['coverage']}%)")
    for s in r["suggestions"]:
        print(f"  - {s['text']}")
    if r["minor"]:
        print(f"  Minor: {r['minor']}")
    print()


def print_overview(o):
    print(f"Overview of {o['posts']} posts: "
          + " · ".join(f"Room {x} {o['mix'][x]}%" for x in ROOMS)
          + "  | leading Room counts: "
          + ", ".join(f"Room {k}: {v}" for k, v in sorted(o["leading_room_counts"].items())))


def main():
    ap = argparse.ArgumentParser(description="Which Room a blog post reads as. Advisory only.")
    ap.add_argument("paths", nargs="+", help="post files, or a folder of posts")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cfg = load_settings()
    results = []
    for f in post_files(a.paths):
        results.append(dict(analyze(f.read_text().split("\n"), f.stem, cfg), file=str(f)))
    overview = collection(results) if len(results) > 1 else None
    if a.json:
        json.dump({"posts": results, "overview": overview} if overview else results[0],
                  sys.stdout, indent=2, ensure_ascii=False)
        print()
        return
    for r in results:
        print_result(r)
    if overview:
        print_overview(overview)


if __name__ == "__main__":
    main()
