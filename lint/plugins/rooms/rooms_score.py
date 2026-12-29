"""Scoring paragraphs, the Room mix, and the result level."""
from urllib.parse import urlsplit
from rooms_parse import LINK

ROOMS = (1, 2, 3)


def external(url, domain):
    try:
        host = urlsplit(url).hostname
    except ValueError:
        return False
    return bool(host and (not domain or (host != domain and not host.endswith("." + domain))))


def family_hits(fam, p):
    """What one signal family matches in one paragraph."""
    if p["kind"] == "code":
        return ["code block"] if fam.get("special") == "code_block" else []
    found = [m.group(0) for rx in fam["rx"] for m in rx.finditer(p["text"])]
    if fam.get("special") == "external_link":
        found += [url for _, url in LINK.findall(p["text"])
                  if url.startswith("http") and external(url, fam["domain"])]
    return found


def score_paragraph(p, cfg):
    """Weighted signal points per Room, plus the hits that produced them."""
    points, hits = {r: 0.0 for r in ROOMS}, []
    for fam in cfg["families"]:
        found = family_hits(fam, p)
        if found:
            points[fam["room"]] += min(len(found), cfg["max_hits_per_family"]) * fam["weight"]
            hits.append({"family": fam["id"], "label": fam["label"], "room": fam["room"],
                         "count": len(found), "examples": found[:3], "line": p["start"]})
    return points, hits


def largest_remainder(raw):
    """Round percentages so they add up to exactly 100."""
    mix = {r: int(raw[r]) for r in ROOMS}
    for r in sorted(ROOMS, key=lambda r: -(raw[r] - mix[r]))[:100 - sum(mix.values())]:
        mix[r] += 1
    return mix


def mix_of(parts, full_points=4):
    """Length-weighted Room mix (percent, adding to 100) over scored paragraphs.

    A paragraph counts with all its words once it has `full_points` signal
    points, and proportionally fewer below that.
    """
    totals, counted = {r: 0.0 for r in ROOMS}, 0.0
    for p in parts:
        total = sum(p["points"].values())
        if not total:
            continue
        w = p["words"] * min(1.0, total / full_points)
        counted += w
        for r in ROOMS:
            totals[r] += w * p["points"][r] / total
    if not counted:
        return {r: 0 for r in ROOMS}, 0
    return largest_remainder({r: 100 * totals[r] / counted for r in ROOMS}), counted


def top_room(points):
    """The Room with the most points (ties go to the lower Room)."""
    return max(ROOMS, key=lambda r: (points[r], -r))


def ranked(mix):
    """Rooms from highest to lowest share (ties go to the lower Room)."""
    return sorted(ROOMS, key=lambda r: (-mix[r], r))


def ranges(line_numbers):
    """[3, 4, 5, 9] -> "3–5, 9"."""
    out = []
    for n in sorted(set(line_numbers)):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(f"{a}–{b}" if a != b else f"{a}" for a, b in out)


def level_of(mix, coverage, lv):
    """not-enough / focused / mostly / leaning / mixed, from lead share, gap, coverage."""
    lead, second = ranked(mix)[:2]
    share, gap = mix[lead], mix[lead] - mix[second]
    if coverage < lv["min_coverage"]:
        return "not-enough", lead, share, gap
    steps = ["mixed", "leaning", "mostly", "focused"]
    idx = sum(share >= lv[k] for k in ("leaning", "mostly", "focused"))
    if gap < lv["min_gap"] and idx > 0:
        idx -= 1
    return steps[idx], lead, share, gap
