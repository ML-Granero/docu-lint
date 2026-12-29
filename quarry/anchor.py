"""Placing lint findings on the text of a Quarry document. No network.

The lint reports a line and column in the post's Markdown. Quarry keeps each
block as plain text, with formatting and links as ranges and the frontmatter
in metadata. This module maps one onto the other.

Positions inside this module are Python string offsets. Anchors handed to
Quarry are converted to UTF-16 code units, which is what Quarry expects.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lint"))
from engine.text import parse_frontmatter  # noqa: E402

from plaintext import plain, plain_line, u16  # noqa: E402

TEXT_BLOCKS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "code_line"}
SENTENCE_END = re.compile(r"[.!?]+[\"'’”)\]]*\s+")


class Located:
    """A post's body as one plain-text stream, with each Quarry text block found in it."""

    def __init__(self, raw_lines, blocks):
        fm, end = parse_frontmatter(raw_lines)
        chars, self.where = [], []  # where[k] = (line number, column) of stream character k
        for n in range(end + 2 if fm else 1, len(raw_lines) + 1):
            text, cols = plain_line(raw_lines[n - 1])
            chars.append(text + "\n")
            self.where += [(n, c) for c in cols] + [(n, len(raw_lines[n - 1]))]
        self.stream = "".join(chars)
        self.index = {}
        for k, w in enumerate(self.where):
            self.index.setdefault(w, k)
        self.blocks = [b for b in blocks if b["block_type"] in TEXT_BLOCKS and b.get("text", "").strip()]
        self.by_id = {b["block_id"]: b for b in self.blocks}
        self.spans = self._find_blocks()
        self.starts = {b["block_id"]: at for at, b in self.spans}

    def _find_blocks(self):
        """(stream position, block) for each block, searched in document order."""
        spans, pos = [], 0
        for b in self.blocks:
            words = b["text"][:60].split()
            m = re.compile(r"\s+".join(map(re.escape, words))).search(self.stream, pos)
            if m:
                spans.append((m.start(), b))
                pos = m.end()
        return spans

    def _stream_pos(self, line, col):
        """Stream position of the first character Quarry keeps at or after (line, col)."""
        for c in range(col, col + 200):
            if (line, c) in self.index:
                return self.index[(line, c)]
        return None

    def place(self, finding):
        """Anchor for a finding with a line, column and match, or None if it can't be placed."""
        line, col, match = finding.get("line"), finding.get("col"), finding.get("match")
        if not line or col is None or not match:
            return None
        pos = self._stream_pos(line, col)
        spans = [s for s in self.spans if s[0] <= pos] if pos is not None else []
        if not spans:
            return None
        at, block = spans[-1]
        expected, text = pos - at, block["text"]
        bare = re.sub(r"[\[\]()!]", "", match).strip()  # "[click here](" -> "click here"
        for needle, flags in ((match, 0), (plain(match), 0), (plain(match), re.I), (bare, re.I)):
            hits = [m.start() for m in re.finditer(re.escape(needle), text, flags)] if needle else []
            near = [h for h in hits if abs(h - expected) <= 40]
            if near:
                start = min(near, key=lambda h: abs(h - expected))
                return anchor(block, start, start + len(needle))
        return None

    def source(self, block_id, start, end):
        """[[line, col], [line, col]] in the post's Markdown for block text[start:end], or None."""
        at = self.starts.get(block_id)
        if at is None or end <= start or at + end > len(self.where):
            return None
        (l1, c1), (l2, c2) = self.where[at + start], self.where[at + end - 1]
        return [[l1, c1], [l2, c2 + 1]]

    def sentence_anchor(self, block_id, start, end):
        block = self.by_id[block_id]
        return anchor(block, *sentence(block["text"], start, end))

    def sentences(self, prose_only=False):
        """Anchors for every sentence; prose_only leaves out headings, lists and quotes, as the lint does."""
        out = []
        for b in self.blocks:
            if prose_only and (b["block_type"] != "p" or b.get("attrs", {}).get("listStyleType")):
                continue
            bounds = [0] + [m.end() for m in SENTENCE_END.finditer(b["text"])] + [len(b["text"])]
            for s, e in zip(bounds, bounds[1:]):
                if b["text"][s:e].strip():
                    out.append(anchor(b, *sentence(b["text"], s, s)))
        return out

    def first(self, avoid=()):
        """Where post-wide findings go: the first sentence of the first block not in avoid
        (blocks an agent may rewrite, which would orphan a comment anchored there)."""
        block = next((b for b in self.blocks if b["block_id"] not in avoid), self.blocks[0])
        return anchor(block, *sentence(block["text"], 0, 0))

    def occurrences(self, needle):
        """Anchors for every occurrence of needle in the post's text blocks."""
        return [anchor(b, m.start(), m.end())
                for b in self.blocks for m in re.finditer(re.escape(needle), b["text"])]


def sentence(text, start, end):
    """Bounds of the sentence or sentences covering text[start:end]."""
    bounds = [0] + [m.end() for m in SENTENCE_END.finditer(text)] + [len(text)]
    s = max(b for b in bounds if b <= start)
    e = min((b for b in bounds if b >= max(end, s + 1)), default=len(text))
    while e > s and text[e - 1].isspace():
        e -= 1
    return s, e


def formatted(block, start, end):
    """True when text[start:end] touches a link or formatting, which a suggestion would break."""
    lo, hi = u16(block["text"], start), u16(block["text"], end)
    ranges = [(r["start"], r["end"]) for r in block.get("marks", []) + block.get("links", [])]
    return any(a < hi and lo < b for a, b in ranges)


def anchor(block, start, end):
    text = block["text"]
    return {"block_id": block["block_id"], "start": u16(text, start), "end": u16(text, end),
            "quote": text[start:end], "text": text, "py": [start, end],
            "formatted": formatted(block, start, end)}
