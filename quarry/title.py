"""The post's title as the first heading of the Quarry document, and back.

Quarry keeps frontmatter as hidden document metadata, so the writer wouldn't
see the title. The document gets it as a top heading instead; when the text
comes back from Quarry, that heading returns to the frontmatter's title,
edits included, so the lint never sees a heading in the body.
"""
import re

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
TITLE = re.compile(r"^title:\s*(.*)$", re.M)
HEADING = re.compile(r"\A\s*# (.+)\n+")


def _unquote(value):
    value = value.strip()
    return value[1:-1] if len(value) > 1 and value[0] == value[-1] and value[0] in "'\"" else value


def with_title(markdown):
    """The post with its frontmatter title added as a top heading."""
    m = FRONTMATTER.match(markdown)
    title = m and TITLE.search(m.group(1))
    if not title:
        return markdown
    return f"{markdown[:m.end()]}\n# {_unquote(title.group(1))}\n\n{markdown[m.end():].lstrip()}"


def restore_title(markdown):
    """The document's text with its top heading moved back into the frontmatter title."""
    m = FRONTMATTER.match(markdown)
    if not m:
        return markdown
    body = markdown[m.end():]
    heading = HEADING.match(body)
    if not heading:
        return markdown
    title, current = heading.group(1).strip(), TITLE.search(m.group(1))
    if current and _unquote(current.group(1)) == title:
        fm = m.group(1)  # unchanged: keep the line exactly as written
    else:
        line = f"title: {_yaml(title)}"
        fm = TITLE.sub(lambda _: line, m.group(1)) if current else f"{m.group(1)}\n{line}"
    return f"---\n{fm}\n---\n\n{body[heading.end():]}"


def _yaml(value):
    """The title as a YAML value, quoted only when it has to be."""
    if re.search(r":\s|\s#|^[\s'\"\[\]{}>|*&!%@`-]", value):
        return '"' + value.replace('"', '\\"') + '"'
    return value
