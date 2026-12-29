"""A Markdown line as Quarry shows it: markers, emphasis, and link addresses dropped.

Each kept character remembers its column in the source line, so positions in
Quarry's text can be mapped back to the post's Markdown.
"""
import re

LEADS = [re.compile(p) for p in (r"#{1,6}\s+", r"[-*+]\s+", r"\d+\.\s+", r">\s?")]  # heading, list, quote
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def u16(text, i):
    """UTF-16 length of text[:i]."""
    return len(text[:i].encode("utf-16-le")) // 2


def _skip(line, i):
    """True for Markdown syntax Quarry drops from the text: emphasis and code markers."""
    c = line[i]
    if c in "*`~":
        return True
    if c == "_":  # snake_case keeps its underscores
        return not (0 < i < len(line) - 1 and line[i - 1].isalnum() and line[i + 1].isalnum())
    return False


def _emit(line, i, end, out, cols):
    while i < end:
        image, link = IMAGE.match(line, i), LINK.match(line, i)
        if image and image.end() <= end:
            i = image.end()
        elif link and link.end() <= end:
            _emit(line, link.start(1), link.end(1), out, cols)
            i = link.end()
        elif line[i] == "\\" and i + 1 < end:
            out.append(line[i + 1])
            cols.append(i + 1)
            i += 2
        else:
            if not _skip(line, i):
                out.append(line[i])
                cols.append(i)
            i += 1


def _lead(line):
    """Where the text starts after heading, list, and quote markers."""
    i, moved = len(line) - len(line.lstrip()), True
    while moved:
        moved = False
        for rx in LEADS:
            m = rx.match(line, i)
            if m and m.end() > i:
                i, moved = m.end(), True
    return i


def plain_line(line):
    """The line as Quarry shows it, and the source column of each character."""
    out, cols = [], []
    _emit(line, _lead(line), len(line), out, cols)
    return "".join(out), cols


def plain(text):
    return plain_line(text)[0]
