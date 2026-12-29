# Docu Lint rules

The rules are grouped into three clusters, plus an overall AI-likeness score. Plugins add checks
that only make sense for one site (see Plugins at the end). Each section below explains why it
exists, where it comes from, and what it checks.

## Writing profiles

The web app starts with General writing. The CLI defaults to Blog post.
Use `--profile general` to allow a document title and skip the five blog metrics.
The docs, readme and changelog profiles also use the general checks.

- **docs** flags instructions such as “just click” or “simply install” so you can check for missing prerequisites.
- **readme** looks for a heading such as “Usage” or “Quick start”.
- **changelog** looks for a release heading with a version, ISO date or “Unreleased”.

The heading checks look for Markdown headings. The web app skips structural checks
on PDFs and skips image and link rules for Word and ODT. The web app includes
AI-likeness and optional Three Rooms feedback. Site-specific plugins run locally.

## Where the rules come from

- **The site's published posts.** They set the standard: style limits were measured on them and are
  re-measured as more posts are published (`baseline` in `site.json` says when and where).
- **The site's voice guide** (`voice_guide` in `site.json`), which describes how the blog sounds.
- **Common AI-detection signals**, the patterns editors and detection tools use to spot
  machine-written text.
- **Long-standing prose linters** for wordiness, filler, and typos.

## Severity

Every rule has a severity, separate from its color (the color says how far off the post is):

- **Error:** breaks publishing or display (required fields, pictures). Fix before publishing.
- **Warning:** style or clarity, measured against the published posts.
- **Suggestion:** advisory judgments (the AI-likeness score and the Rooms plugin). Consider it; it
  never counts as a failure.

## Switching a rule off in a post

For a deliberate choice, add an HTML comment in the post (it doesn't show on the site):

- `<!-- lint ignore rule-id -->` covers the next paragraph only.
- `<!-- lint disable rule-id -->` turns it off from there on, until `<!-- lint enable rule-id -->`.
  Without an id, all rules.
- A `disable` anywhere also turns off that rule's whole-post findings (such as the em-dash
  count). Switched-off findings are still counted in the results.

Rule ids are shown next to each finding. Inline code and link addresses are never checked for
phrases, so a flagged word inside a command or a URL isn't reported.

## How a finding can be fixed

The lint never edits a post. Each rule says how its findings could be fixed, for the tools that
propose changes (such as `quarry/`):

- **A fixed replacement.** A pattern written as `{"pattern": ..., "replace": ...}` has one right
  fix, and its findings carry it as `replacement` (for example "Github" → "GitHub"). A pattern gets
  a replacement only when the fix keeps the meaning, reads correctly in every sentence the pattern
  can match, and is the only reasonable fix. That rules out fixes that would break "a"/"an":
  "an added bonus" can't become "an bonus".
- **`fix` on the rule** covers its other findings: `replace` (every pattern has a replacement),
  `agent` (an agent may propose a rewrite for the writer to accept or reject), or `none` (left to
  the writer, such as a missing field or the right picture). A rule without `fix` is `none`.

A new replacement needs an example sentence in `tests/test_lint.py`. The test checks that the fix
clears the finding and adds none.

## Reading the highlights

The post text next to the rules list uses two kinds of highlight:

- **Shaded line:** something on that line was flagged. Red means at least one red finding;
  yellow means the worst finding there is yellow.
- **Marked words:** the exact words that triggered a finding. The marker is always the same
  color; the line shading shows how serious it is.

Findings about the whole post, such as the em-dash count, average sentence length, or no numbers,
are not tied to a line. They appear in the rules list as "whole post" and are not highlighted in
the text. Words counted by the AI-likeness score are marked too, even when they break no rule; if
that signal is green, the words are marked but the line is not shaded. Line numbers count from
the top of the file, including the fields at the top, so they match the file in an editor or on
GitHub. Clicking a line number in the rules list jumps to that line.

## AI slop

**Why:** readers stop trusting a post the moment it sounds machine-written.

**Based on:** the voice guide's list of things the blog never does, and phrases common in
AI-generated text.

- **AI openers:** "In today's…", "delve", "let's explore", "it's worth noting".
- **Hype:** "revolutionary", "the future is here", "best-in-class".
- **"It isn't X. It's Y.":** fine once, a tell when repeated.
- **Setup phrases:** "Here's the thing", "the real truth". They delay the point.
- **Telling readers how they feel:** "you're probably frustrated…".

Every phrase rule reports how many it found and how many are allowed.

## Style

**Why:** to keep new posts sounding like the blog readers already know.

**Based on:** measurements of the published posts. A post is compared with them, not with an
ideal.

- **Em-dashes:** published posts use about 2 per 1,000 words; flagged above 5.
- **Very short sentences:** 5–12% of sentences in published posts; flagged above 15%.
- **Sentence length:** published posts average 18–26 words; flagged under 17.
- **"We" voice:** the company speaks as a team; flagged under 1.5 uses per 1,000 words (every
  published post uses it at least 1.9 times).
- **Concrete numbers:** claims are backed by figures; flagged when a post has none.
- **Hedging:** "might potentially", "it could be argued". Positions are stated directly.
- **Redundant pairs:** "end result", "past history", "each and every".
- **Absolutes with qualifiers:** "very unique", "more optimal".
- **Corporate catchphrases:** "move the needle", "low-hanging fruit", "circle back".
- **Repeated words:** "the the".
- **Stacked punctuation:** "!!", "?!".
- **Product names:** GitHub, JavaScript, TypeScript, Node.js, PostgreSQL, MySQL. A site's own brand
  spellings come from a plugin.

The last six come from long-standing prose linters (proselint, write-good, markdownlint) and
were checked to raise almost nothing on the published posts.

## Format

**Why:** so the post reads and displays correctly.

- **Links:** the text says where it goes (not "here" or "click here"), with both text and a URL.
- **Image alt text:** every image describes what it shows.
- **Headings:** sections start at `##` (the title is the page's main heading) and don't skip
  levels.

A site's own requirements (frontmatter fields, picture folders) come from a plugin.

## AI-likeness score

Expand **AI-likeness** to see nine patterns, including repeated transitions, em dashes
and uniform sentence lengths. Each bar shows the strength of a pattern on the
checker’s scale. A higher bar means a closer match. The weighted score runs from
0 to 100. Under 30 is low, 30–59 medium and 60 or above high. It is neither a
probability nor evidence of authorship. Drafts under 150 words get no score.

## Three Rooms

Turn on **Three Rooms analysis** before checking a draft. The optional product
and website fields help the checker recognize product mentions and links.
Room 1 describes a change, Room 2 explains its stakes, and Room 3 shows how a
product helps. The percentages describe the mix of recognized signals. There
is no ideal split. Drafts under 150 words or below 30% signal coverage get
an explanation instead of a mix. The web version looks for a next step without
requiring campaign tracking links.

Inspired by [LEANSTACK](https://leanstack.com/) training. Docu Lint defines
the scoring rules. Both advisory analyses leave your category grades unchanged.

## Plugins

A site turns plugins on in `site.json`. Two kinds:

- **Code plugins** (`plugins/<name>/<name>.py`) are advisory: they report, and never change the
  scores above. Example: `rooms`.
- **Rule packs** (`plugins/<name>/rules.json`) add rules like the ones above, for one site's
  requirements (required frontmatter, picture folders, brand spelling).

Each plugin has a README. Leave a plugin out of one run with `--skip <name>`.
