"""AI-likeness: a weighted 0-100 score from surface signals."""
from .text import find


def signal_level(norm):
    if norm >= 0.67:
        return "red"
    return "yellow" if norm >= 0.34 else "green"


def band_of(score, bands):
    if score >= bands["high"]:
        return "high"
    return "medium" if score >= bands["low"] else "low"


def _signal(s, body, m):
    """One signal's entry; its strength scales from the human value (0) to the AI value (1)."""
    hits = []
    if "patterns" in s:
        hits = find(s["patterns"], body)
        val = round(len(hits) * 1000 / max(m["word_count"], 1), 1)
    else:
        val = m[s["metric"]]
    span = s["ai"] - s["human"]
    norm = min(max((val - s["human"]) / span, 0), 1) if span else 0
    return {"id": s["id"], "label": s["label"], "value": val, "human": s["human"], "ai": s["ai"],
            "strength": round(norm * 100), "hits": hits, "level": signal_level(norm)}, norm


def ai_likeness(body, m, cfg):
    """Weighted 0-100 score: each signal scales from its human value (0) to its AI value (1)."""
    need = cfg.get("min_words", 0)
    if m["word_count"] < need:
        return {"score": None, "band": "too short", "level": "none", "signals": [],
                "note": f"Too short to score: {m['word_count']} words (needs {need})."}
    signals, total, weights = [], 0.0, 0.0
    for s in cfg["signals"]:
        entry, norm = _signal(s, body, m)
        signals.append(entry)
        total += norm * s["weight"]
        weights += s["weight"]
    score = round(100 * total / weights) if weights else 0
    band = band_of(score, cfg["bands"])
    signals.sort(key=lambda s: -s["strength"])
    return {"score": score, "band": band, "signals": signals,
            "level": {"low": "green", "medium": "yellow", "high": "red"}[band]}
