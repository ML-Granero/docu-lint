"""The short notes a writer reads in Quarry: plain sentences, no rule ids or commands.

Rule ids, severities, and "lint ignore" hints stay in the review file and the
lint view; in the document, every note reads like a quick word from an editor.
"""

# Why a script suggestion is right, in one short sentence.
SCRIPT = {
    "product-names": "That's how the brand spells it.",
    "doubled-words": "This word was repeated.",
    "hyperbolic-punctuation": "One mark is enough.",
    "hedging": "Saying it directly reads stronger.",
    "redundant-pairs": "Same meaning, fewer words.",
    "uncomparables": "This word doesn't take a qualifier.",
}

# What a comment on the text asks of the writer (findings no suggestion can fix).
COMMENT = {
    "link-text": "Link text works best when it says where the link goes, such as \"the quick start guide\".",
    "image-alt-text": "This image needs a short description for readers who can't see it.",
    "headings": "Check this heading's level against the rest of the post's section headings.",
    "headings/top": "This heading is the same size as the title. A section heading fits better here.",
    "headings/skip": "This heading skips a level. It should match the other section headings.",
}

# What a flagged sentence needs, when it can't get a rewrite (it has a link or formatting).
AGENT = {
    "ai-openers": "This opening reads as machine-written. Leading with the point would be stronger.",
    "hype": "This word promises more than the sentence shows. The concrete claim would land better.",
    "not-x-its-y": "The \"it isn't X, it's Y\" turn reads as formulaic. Stating the point directly would be stronger.",
    "heres-the-setup": "This phrase delays the point. The sentence works without it.",
    "telling-feelings": "This tells readers how they feel. Describing the situation lets them feel it.",
    "hedging": "This hedge weakens the point. Saying it directly reads stronger.",
    "redundant-pairs": "One of these words already says it.",
    "uncomparables": "This word doesn't take a qualifier.",
    "corporate-speak": "This phrase is a stock expression. Saying the concrete thing would be clearer.",
}

GUIDE_MARK = "How this review works"
LIGHT_LEAD = "Not much to do here: this post already reads well. Here{} small, optional {}."
NOTHING_LEAD = "Not much to do here: this post already reads well, and there's nothing to change."
# Prefixes the tool's own guide note can start with, for status and compare.
GUIDE_PREFIXES = (GUIDE_MARK, "Not much to do here")


def _ending(has_pr):
    return "shows what changed and offers to save it to the PR" if has_pr else "shows what changed"


def light_lead(tweaks=2):
    return LIGHT_LEAD.format("'s one" if tweaks == 1 else " are a few", "tweak" if tweaks == 1 else "tweaks")


def guide_note(light=False, nothing=False, has_pr=True, tweaks=2):
    """The note on the title, written at post time so it matches what was posted.

    With suggestions or comments it explains how to work through them. With nothing to
    change it only says how to ask for something anyway and how to finish. It mentions
    saving to a PR only when the post comes from one. Nothing happens on its own: the
    writer says next in the terminal.
    """
    if nothing:
        return (f"{NOTHING_LEAD} If you'd still like something changed, comment on it or edit the text. When "
                f"you're ready, say next to your agent in the terminal, and it {_ending(has_pr)}.")
    body = (f"{GUIDE_MARK}: accept or reject each suggestion, and resolve comments once you've handled them. "
            "Comment on anything you'd like changed, or edit the text yourself. When you're ready, say next to "
            "your agent in the terminal. It answers your comments with new suggestions, or, once nothing's "
            f"left open, {_ending(has_pr)}.")
    return f"{light_lead(tweaks)} {body}" if light else body


GUIDE = guide_note()


def script_note(rule):
    return SCRIPT.get(rule, "A small fix the blog lint suggests.")


def comment_note(rule, finding_message=""):
    if rule == "headings":
        rule = "headings/top" if "Top-level" in finding_message else "headings/skip"
    return COMMENT.get(rule) or AGENT.get(rule) or "Worth a second look."


def _fix_phrase(fix):
    if fix["rule"] == "doubled-words":
        return "drops the repeated word"
    if fix["rule"] == "hyperbolic-punctuation":
        return "uses a single mark"
    if not fix["replacement"]:
        return f"drops \"{fix['quote']}\""
    return f"says \"{fix['replacement']}\" instead of \"{fix['quote']}\""


def _phrases(fixes):
    names = list(dict.fromkeys(f["replacement"] for f in fixes if f["rule"] == "product-names"))
    out = []
    if names:
        listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        out.append(f"spells {listed} the way the {'brand does' if len(names) == 1 else 'brands do'}")
    return out + list(dict.fromkeys(_fix_phrase(f) for f in fixes if f["rule"] != "product-names"))


def rewrite_note(reason, fixes, light=False):
    """The agent's reason, plus the script fixes the rewrite carries, in plain words.
    In a light review it's marked as an optional small tweak."""
    note = (reason or "").strip()
    if light and note:
        note = f"A small, optional tweak: {note[0].lower()}{note[1:]}"
    phrases = _phrases(fixes)
    if phrases:
        joined = phrases[0] if len(phrases) == 1 else ", ".join(phrases[:-1]) + " and " + phrases[-1]
        note = f"{note} It also {joined}.".strip()
    return note or "A clearer version of this paragraph."


def kept_note(reason, skipped=False):
    if skipped:
        return f"Left as it is, as you asked: {reason}"
    return f"I left this one as it is: {reason}"


FAILED = "I couldn't write a version of this that passes the checks, so it's yours to adjust."
