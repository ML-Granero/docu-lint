"""Narrowing a rewrite to the words that changed, so a small tweak is a small redline.

A rewrite that changes one or two spots in a paragraph is posted as one
suggestion from the first change to the last, instead of replacing the whole
paragraph. Big rewrites still replace the paragraph.
"""
import difflib
import re

from plaintext import u16

MAX_SHARE = 0.6  # narrow only when the changed span is under this share of the text


TOKEN = re.compile(r"\w+|\s+|[^\w\s]")


def _tokens(text):
    """(token, start offset) pairs: words, runs of space, and single punctuation marks."""
    return [(m.group(0), m.start()) for m in TOKEN.finditer(text)]


def _changed_span(old, new):
    """((old start, old end), (new start, new end)) from the first changed token to the last, or None."""
    a, b = _tokens(old), _tokens(new)
    ops = [op for op in difflib.SequenceMatcher(None, [t for t, _ in a], [t for t, _ in b],
                                                autojunk=False).get_opcodes() if op[0] != "equal"]
    if not ops:
        return None
    (_, i1, _, j1, _), (_, _, i2, _, j2) = ops[0], ops[-1]

    def bounds(toks, i, j, text):
        start = toks[i][1] if i < len(toks) else len(text)
        end = toks[j - 1][1] + len(toks[j - 1][0]) if j > i else start
        return start, end
    return bounds(a, i1, i2, old), bounds(b, j1, j2, new)


def narrowed(anchor, replacement):
    """(anchor, replacement) covering only the changed span, or the originals when the change is big."""
    old = anchor["quote"]
    span = _changed_span(old, replacement)
    if not span:
        return anchor, replacement
    (os_, oe), (ns, ne) = span
    if oe - os_ > MAX_SHARE * len(old) or oe == os_:  # big rewrite, or a pure insertion: keep it whole
        return anchor, replacement
    text, (start, _) = anchor["text"], anchor["py"]
    s, e = start + os_, start + oe
    tight = dict(anchor, start=u16(text, s), end=u16(text, e), quote=text[s:e], py=[s, e])
    return tight, replacement[ns:ne]
