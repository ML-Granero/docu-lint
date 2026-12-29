"""Suggestions: what the leading Room is missing, parts pulling elsewhere, order, splits."""
import re

from rooms_score import ROOMS, ranked, top_room



# --- Completeness checks for the leading Room --------------------------------

def _product_after(c, ctx):
    """The product shouldn't appear in the first `percent` of the post."""
    seen = 0
    for p in ctx["parts"]:
        if p["kind"] != "code" and ctx["product"].search(p["text"]):
            return 100 * seen / ctx["total_words"] >= c["percent"], p["start"]
        seen += p["words"]
    return True, None


def _product_not_first(c, ctx):
    prose = [p for p in ctx["parts"] if p["kind"] == "prose"]
    if prose and ctx["product"].search(prose[0]["text"]):
        return False, prose[0]["start"]
    return True, None


def _tracking_link(c, ctx):
    slug = ctx["slug"]
    return any(f"utm_content={slug}" in p["text"] and "utm_source=blog" in p["text"]
               for p in ctx["parts"]), None


def _families(c, ctx):
    return sum(ctx["counts"].get(f, 0) for f in c["families"]) >= c["min"], None


CHECKS = {"product_after": _product_after, "product_not_first": _product_not_first,
          "tracking_link": _tracking_link}


def completeness(room, parts, all_hits, slug, cfg):
    """The leading Room's checks that the post doesn't meet yet."""
    counts = {}
    for h in all_hits:
        counts[h["family"]] = counts.get(h["family"], 0) + h["count"]
    ctx = {"product": cfg["product_rx"], "parts": parts, "counts": counts, "slug": slug,
           "total_words": sum(p["words"] for p in parts) or 1}
    missing = []
    for c in cfg["checks"][str(room)]:
        ok, line = CHECKS.get(c.get("type"), _families)(c, ctx)
        if not ok:
            missing.append({"text": c["message"].replace("{slug}", slug),
                            "lines": [line] if line else None})
    return missing


# --- Parts of the post pulling toward another Room ----------------------------

def strong_paragraphs(parts, cfg):
    """(paragraph, its Room, its points) for paragraphs with full signal strength."""
    full = cfg.get("full_weight_points", 4)
    for p in parts:
        total = sum(p["points"].values())
        if total >= full and p["words"] >= 15:
            yield p, top_room(p["points"]), total


def _add_to_runs(runs, p, room):
    """Merge consecutive paragraphs of the same Room into one run."""
    if runs and runs[-1]["room"] == room and p["index"] == runs[-1]["last"] + 1:
        runs[-1].update(end=p["end"], last=p["index"], words=runs[-1]["words"] + p["words"])
    else:
        runs.append({"room": room, "start": p["start"], "end": p["end"],
                     "last": p["index"], "words": p["words"]})


def _run_text(r, names):
    one = r["start"] == r["end"]
    where = f"Line {r['start']} reads" if one else f"Lines {r['start']}–{r['end']} read"
    it = "it" if one else "them"
    return (f"{where} as Room {r['room']} ({names[str(r['room'])]}). Shorten {it} "
            f"to a sentence or two of context, or move {it} to another post.")


def pulling_parts(lead, parts, cfg, limit=3):
    """Paragraph runs that read clearly as another Room (the parts diluting the post).

    Only paragraphs with full signal strength count, so a single passing word
    doesn't get a paragraph flagged.
    """
    runs = []
    for p, own, total in strong_paragraphs(parts, cfg):
        if own != lead and p["points"][own] / total >= 0.6:
            _add_to_runs(runs, p, own)
    runs.sort(key=lambda x: -x["words"])
    return [{"text": _run_text(r, cfg["room_names"]), "lines": [r["start"], r["end"]]}
            for r in runs[:limit]]


# --- Order and splits ----------------------------------------------------------

def order_suggestion(mix, parts, cfg):
    """Readers move through the Rooms in order: flag product content before the shift or stakes."""
    first = {}
    for p, own, _ in strong_paragraphs(parts, cfg):
        first.setdefault(own, p["start"])
    earlier = [first[r] for r in (1, 2) if r in first]
    if 3 not in first or not earlier or first[3] > min(earlier) or mix[1] + mix[2] < 15:
        return []
    return [{"text": f"Product content starts at line {first[3]}, before the industry shift or "
                     f"stakes (line {min(earlier)}). Readers follow the Rooms in order: shift, "
                     f"stakes, then product. Move the product part after them.",
             "lines": [first[3]]}]


def split_suggestion(mix, sections, cfg):
    big = [r for r in ROOMS if mix[r] >= cfg["levels"]["split_min_share"]]
    leaders = {}
    for s in sections:
        if s["words"] >= 40 and s["share"] >= 50:
            leaders.setdefault(s["lead"], []).append(s["title"])
    named = [f"Room {r}: " + ", ".join(f"\"{t}\"" for t in leaders[r][:3]) for r in sorted(leaders)]
    listed = f" ({'; '.join(named)})" if len(leaders) > 1 else ""
    return [{"text": f"The content is mixed. Check whether it could be {max(len(big), 2)} "
                     f"separate posts{listed}. See the Room guidelines in the Guide tab.",
             "lines": None}]


# --- Putting it together ---------------------------------------------------------

def _leaning_note(mix, names):
    second = ranked(mix)[1]
    return {"text": f"Room {second} ({names[str(second)]}) is a large part of this post "
                    f"({mix[second]}%). Sharpen the focus, or move that part into its own post.",
            "lines": None}


def _lead_suggestions(a, cfg):
    """Suggestions for a post with a leading Room (focused, mostly, or leaning)."""
    level, lead, mix, parts = a["level"], a["lead"], a["mix"], a["parts"]
    out = order_suggestion(mix, parts, cfg) if lead != 3 else []  # Room 3 gets "problem first"
    if level in ("mostly", "leaning"):
        out += pulling_parts(lead, parts, cfg)
    if level == "leaning":
        out.append(_leaning_note(mix, cfg["room_names"]))
    return out + completeness(lead, parts, a["hits"], a["slug"], cfg)


def advise(a, cfg):
    """(level, summary, suggestions, minor note) for an analysed post."""
    lv, level, lead, mix = cfg["levels"], a["level"], a["lead"], a["mix"]
    if a["total_words"] < lv.get("min_words", 0):
        return "not-enough", f"Too short to judge: {a['total_words']} words (needs {lv['min_words']}).", [], None
    if level == "not-enough":
        return level, (f"Not enough to tell: only {a['coverage']}% of the text matched a Room signal, "
                       f"so the mix isn't meaningful."), [], None
    if level == "mixed":
        mix_text = " · ".join(f"Room {r} {mix[r]}%" for r in ROOMS)
        return level, f"Mixed: no Room leads ({mix_text}).", \
            split_suggestion(mix, a["sections"], cfg) + order_suggestion(mix, a["parts"], cfg), None
    label = {"focused": "Focused on", "mostly": "Mostly", "leaning": "Leaning"}[level]
    because = f", based on {a['because']}." if a["because"] else "."
    summary = (f"{label} Room {lead}, {cfg['room_names'][str(lead)]} ({a['share']}%). "
               f"{cfg['purpose'][str(lead)]}{because}")
    return level, summary, _lead_suggestions(a, cfg), cfg["minor"][str(lead)]
