"""Reading a post: frontmatter, body lines, lint comments, masking, metrics."""
import re
from pathlib import Path

from .patterns import find  # noqa: F401  (lint.py and the tests import it from here)

DIRECTIVE = re.compile(r"<!--\s*lint\s+(disable|enable|ignore)\b([^>]*?)-->", re.I)


def parse_directive(line):
    """(action, rule ids) for a lint comment, or None. No ids means all rules ("*")."""
    m = DIRECTIVE.search(line)
    if not m:
        return None
    return m.group(1).lower(), set(m.group(2).replace(",", " ").split()) or {"*"}


def _apply_directive(state, action, ids):
    if action == "disable":
        state["active"] |= ids
        state["whole"] |= ids
    elif action == "enable":
        state["active"] = set() if "*" in ids else state["active"] - ids
    else:
        state["pending"] = ids


def _advance_ignore(state, line):
    """An ignore covers the next paragraph: from its first line to the next blank line."""
    if state["pending"] and line.strip():
        state["ignoring"], state["pending"] = state["pending"], None
    elif state["ignoring"] and not line.strip():
        state["ignoring"] = None


def directives(lines):
    """Read lint comments: (rules off per line number, rules off for the whole post)."""
    state = {"active": set(), "whole": set(), "pending": None, "ignoring": None}
    off_by_line = {}
    for n, line in enumerate(lines, 1):
        found = parse_directive(line)
        if found:
            _apply_directive(state, *found)
            continue
        _advance_ignore(state, line)
        off = state["active"] | (state["ignoring"] or set())
        if off:
            off_by_line[n] = off
    return off_by_line, state["whole"]


def mask(line):
    """Hide inline code and URLs (keeping columns) so phrase rules skip them.

    They become "·" rather than spaces, so a hidden URL doesn't look like an
    empty link.
    """
    def blank(m):
        return "·" * len(m.group(0))

    line = re.sub(r"`[^`]*`", blank, line)
    line = re.sub(r"(?<=\]\()[^)\s]*", blank, line)
    return re.sub(r"https?://\S+", blank, line)


def parse_frontmatter(lines):
    """(frontmatter dict, index of its closing line)."""
    fm, end = {}, 0
    if not lines or lines[0].strip() != "---":
        return fm, end
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            break
        key, _, val = lines[end].partition(":")
        if val:
            fm[key.strip()] = val.strip().strip('"').strip("'")
    return fm, end


def blank_body(lines, fm, end):
    """Blank frontmatter, code blocks, and lint comments so line numbers stay true."""
    body, in_code = [], False
    for n, line in enumerate(lines):
        if n <= end and fm:
            body.append("")
        elif line.strip().startswith("```"):
            in_code = not in_code
            body.append("")
        else:
            body.append("" if in_code or DIRECTIVE.search(line) else line)
    return body


def read_text(path):
    try:
        value = Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{Path(path).name}: save as UTF-8 text or paste the text into Docu Lint.") from None
    if "\x00" in value:
        raise ValueError("Open a plain text file or paste the document text.")
    return value


def load_post(path):
    """Return (frontmatter dict, list of body lines with original numbering)."""
    lines = read_text(path).split("\n")
    fm, end = parse_frontmatter(lines)
    return fm, blank_body(lines, fm, end)


def sentence_lengths(body):
    """Word counts of the prose sentences (headings, lists, quotes, tables left out)."""
    prose = "\n".join(
        line for line in body
        if line.strip() and not re.match(r"\s*(#|[-*]\s|\d+\.\s|>|\|)", line))
    prose = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", prose)
    sents = [s for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", prose))
             if len(s.split()) > 2]
    return [len(s.split()) for s in sents] or [0]


def metrics(body):
    text = "\n".join(body)
    words = re.findall(r"[A-Za-z0-9'’]+", text)
    wc = max(len(words), 1)
    lens = sentence_lengths(body)

    def per_k(n):
        return round(n * 1000 / wc, 1)

    mean = sum(lens) / len(lens)
    sd = (sum((x - mean) ** 2 for x in lens) / len(lens)) ** 0.5
    return {
        "sentence_length_cv": round(sd / mean, 2) if mean else 0,
        "word_count": len(words),
        "emdash_per_1000_words": per_k(len(re.findall(r"—| -- ", text))),
        "short_sentence_pct": round(100 * sum(1 for x in lens if x <= 8) / len(lens)),
        "avg_sentence_words": round(sum(lens) / len(lens), 1),
        "we_per_1000_words": per_k(len(re.findall(r"\b(we|our|us)\b", text, re.I))),
        "number_count": len(re.findall(r"\b\d[\d,.]*\s*[xX%+]?", text)),
    }


def read_post(post, site_ref=None):
    """Everything the rules need about a post, read once."""
    fm, body = load_post(post)
    raw = read_text(post).split("\n")
    off_by_line, off_whole = directives(raw)
    return {"path": post, "slug": Path(post).stem, "fm": fm, "raw": raw, "body": body,
            "prose": [mask(line) for line in body],  # phrase rules skip inline code and URLs
            "off_by_line": off_by_line, "off_whole": off_whole,
            "metrics": metrics(body),  # thresholds were measured on the full text
            "site_ref": site_ref}
