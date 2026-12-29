"""The steps the agent must finish before anything is posted.

- The brief (step 3a): what the post argues and what the rewrites must protect.
- The preview and coherence pass (step 3d): the post read end to end with every
  rewrite applied, one answer per checklist item. The preview is tied to the
  exact rewrites it was made from, so changing a rewrite means a new preview.
"""
import hashlib
import json
from pathlib import Path

import verify

BRIEF = {
    "thesis": "the post's argument in one sentence",
    "arc": "how the sections build, in order",
    "protect": "lines to keep: the hook, the closing, any line the post builds toward",
    "voice": "what the rewrites must keep consistent (tone, person, terms)",
}
COHERENCE = {
    "transitions": "each rewrite flows from the sentence before and into the one after",
    "repetition": "no word, phrase, or sentence opening now repeats nearby",
    "argument": "the post still makes its case in the same order, nothing lost",
    "hook_and_close": "the opening and the closing still land",
    "voice": "it reads as one writer, in the published posts' voice",
    "tells": "no reflexive lists of three, trailing -ing clauses, aphoristic closers, or shifted pronouns",
}


def rewrites(review):
    return [it for it in review["items"] if it["kind"] == "agent" and it.get("replacement")
            and not it.get("skip") and not it.get("keep")]


def fingerprint(review):
    """Identifies the exact set of rewrites a preview was made from."""
    data = json.dumps([[it["anchor"]["block_id"], it["anchor"]["start"], it["replacement"]]
                       for it in rewrites(review)], ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()[:12]


def _unanswered(section, keys):
    return [k for k in keys if not str((section or {}).get(k) or "").strip()]


def missing_brief(review):
    if not any(it["kind"] == "agent" for it in review["items"]):
        return None
    gaps = _unanswered(review.get("brief"), BRIEF)
    return f"brief: fill {', '.join(gaps)} (step 3a)" if gaps else None


def missing_coherence(review):
    """What's left before post, or None."""
    if not rewrites(review):
        return None
    if review.get("preview") != fingerprint(review):
        return "preview: run `push.py preview` on the current rewrites, then do the coherence pass (step 3d)"
    gaps = _unanswered(review.get("coherence"), COHERENCE)
    return f"coherence: answer {', '.join(gaps)} after reading the preview (step 3d)" if gaps else None


def cosmetic(review, checker):
    """A reason to hold the review when most rewrites barely change the words."""
    pairs = [(verify.source_text(checker.raw, it["source"]), it["replacement"]) for it in rewrites(review)]
    return verify.mostly_cosmetic(pairs, review.get("light", False))


def write_preview(review, checker, path):
    """Write the post with every rewrite applied; return the lines to print."""
    edits = [(it["source"], it["replacement"]) for it in rewrites(review)]
    Path(path).write_text("\n".join(verify.apply(checker.raw, edits)))
    goals = [it for it in review["items"] if it["kind"] == "goal"]
    targeted = {f["rule"] for it in rewrites(review) for f in it["findings"]}
    problems, advice = checker.check_together(edits, targeted, goals)
    problems += filter(None, [cosmetic(review, checker)])
    review["preview"] = fingerprint(review)
    lines = [f"Preview with {len(edits)} rewrites applied: {path}"]
    lines += [f"  needs work: {p}" for p in problems] or ["  lint: no new findings"]
    lines += [f"  advice (not required): {a}" for a in advice]
    for i, it in enumerate(review["items"]):
        if it in rewrites(review):
            old = verify.source_text(checker.raw, it["source"])
            lines += [f"  hint [{i}]: {h}" for h in verify.hints(it, old, review.get("light", False))]
    lines.append("Read it end to end, then answer each item in the review file's coherence section:")
    lines += [f"  {k}: {v}" for k, v in COHERENCE.items()]
    return lines
