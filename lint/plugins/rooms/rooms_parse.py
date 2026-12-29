"""Splitting a post into paragraphs, grouped by section."""
import re

WORD = re.compile(r"[A-Za-z0-9'’]+")
LINK = re.compile(r"\[([^\]]*)\]\((\S+?)\)")


def frontmatter_end(lines):
    """Index of the first line after the frontmatter (0 when there is none)."""
    if lines and lines[0].strip() == "---":
        return next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
    return 0


class Splitter:
    """Builds paragraphs line by line, tracking the current section and code blocks."""

    def __init__(self, lines, start):
        self.lines, self.out, self.buf = lines, [], []
        self.section, self.section_line, self.code_start = "Introduction", start + 1, None

    def add(self, start, end, kind, text):
        self.out.append({"start": start, "end": end, "kind": kind, "text": text,
                         "section": self.section, "section_line": self.section_line})

    def flush(self):
        if self.buf:
            self.add(self.buf[0][0], self.buf[-1][0], "prose", "\n".join(t for _, t in self.buf))
            self.buf.clear()

    def fence(self, n):
        if self.code_start is None:
            self.flush()
            self.code_start = n
        else:
            self.add(self.code_start, n, "code", "\n".join(self.lines[self.code_start:n - 1]))
            self.code_start = None

    def line(self, n, line):
        heading = re.match(r"^#{1,6}\s+(.*)", line)
        if heading:
            self.flush()
            self.section, self.section_line = heading.group(1).strip(), n
            self.add(n, n, "heading", self.section)
        elif line.strip():
            self.buf.append((n, line))
        else:
            self.flush()


def paragraphs(lines):
    """Split a post into paragraphs: [{start, end, text, kind, section, section_line}].

    Frontmatter is skipped, a fenced code block is one paragraph of kind
    "code", and a heading starts a new section (and is its own paragraph).
    Line numbers are 1-based and match the file.
    """
    start = frontmatter_end(lines)
    s = Splitter(lines, start)
    for i in range(start, len(lines)):
        if lines[i].strip().startswith("```"):
            s.fence(i + 1)
        elif s.code_start is None:
            s.line(i + 1, lines[i])
    s.flush()
    return s.out


def words(p):
    if p["kind"] == "code":
        return min(20 + 3 * p["text"].count("\n"), 60)
    return len(WORD.findall(LINK.sub(r"\1", p["text"])))
