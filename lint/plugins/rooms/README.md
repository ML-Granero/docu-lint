# Rooms plugin (site-specific)

An advisory code plugin for one blog's content strategy. Turn it on in `site.json`.


**Why:** to show what job a post is doing from a marketing standpoint, and how to do that job
better. It advises; it never fails a post or changes the scores above. It runs with every lint
and can be switched off (the **Rooms** checkbox, or `--skip rooms`).

**Based on:** the Three Rooms framework. A reader moves through three rooms in order:

- **Room 1, the shift:** a change in software development that is happening now, whether or not
  Acme exists, backed by evidence.
- **Room 2, the stakes:** who wins and who loses from that change, shown with examples, stories,
  or data.
- **Room 3, the path:** the product. Not a blatant pitch: set up the problem, say what a good
  solution needs, then show Acme, with a practical example and a call to action.

The source's 60/30/10 split is meant for social channels; for the product's own blog there is no
target mix.

**How it reads a post:** no Room is declared. The plugin counts 36 families of signals (12 per
Room, such as change-over-time language, comparisons and cost, or product names and commands) in
each paragraph, shares each paragraph among the Rooms, and weights by length. The same post always
gets the same result. It reports:

- **The mix,** for the whole post and each section, adding to 100%.
- **A level:** focused (85% or more in one Room), mostly (70–84%), leaning (50–69%), or mixed
  (under 50%, or the top two Rooms within 15 points). If under 30% of the text matches any signal,
  it says there's not enough to tell.
- **Suggestions to strengthen the post as what it already is:** parts that pull toward another
  Room (with line numbers), and what the leading Room is missing. For example, a Room 3 post
  without a call to action. A one-line minor note covers the case where the post was meant for a
  different audience.
- **For a mixed post:** a suggestion to check whether it could be two or three separate posts, and
  which sections lead which Room.
- **Order:** readers move through the Rooms in order, so product content that comes before the
  shift or the stakes is flagged.
- Posts under 150 words are too short to judge.

The signals and thresholds live in `lint/plugins/rooms/rooms.json`.

## Source

This independent analysis draws on the Three Rooms framework from [LEANSTACK](https://leanstack.com/)’s “Building a 100X Content Marketing Pipeline with AI” training. LEANSTACK was founded by [Ash Maurya](https://ashmaurya.com/about), author of *Running Lean*. Docu Lint defines the signals and thresholds in `rooms.json`.
