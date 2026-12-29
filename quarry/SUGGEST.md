# Lint results → Quarry suggestions

Turns a post's lint results into suggestions and comments in a Quarry document, so the writer
works through them where they edit. Shared by Claude Code and Codex: run it by asking the agent to
open and follow this file.

## Purpose and scope

- **Input:** a blog post (`.md` or `.mdx`), linted by `lint/lint.py`.
- **Output:** a Quarry document with **only suggestions and comments**. Nothing in this playbook
  edits the post, the Quarry document's text, or git.
- Three kinds of item:
  - **Script suggestions** come from the lint's fixed replacements (signed **Blog lint**). They stay
    exactly as the rules define them.
  - **Agent suggestions** are your rewrites of flagged sentences (signed with your agent name).
  - **Comments** hold everything else (signed **Blog lint**).
- **Not in scope:** publishing, merging, or editing a PR itself, and rewriting text that wasn't
  flagged. The only write outside Quarry is step 6's save: one new commit on the post's PR, after
  the writer says yes.

## Inputs

- Required: the post path, from the repository root.
- Optional: an existing Quarry tmp document URL (`--doc`), a Quarry server (`--server`, default
  `$QUARRY_SERVER`, then `quarry_server` in `site.json`), `--skip <plugin>`.
- A post from a website PR: save it from the PR head (`git -C <website> fetch origin
  pull/<n>/head:refs/remotes/origin/pr/<n>`, then `git show <ref>:src/content/blog/<post>.md`), keep
  its file name, and pass `--site-ref refs/remotes/origin/pr/<n>` so its pictures are checked
  against the PR.
- A shared Quarry server may keep documents only for a while, and anyone with a document's URL can open it. Use it only
  for posts headed for the public blog; use a local server (`quarry server start`) otherwise.

## Steps

### 1. Prepare

```
python3 quarry/push.py prepare <post.md>
```

Started from the lint view's **Fix with my agent** button, the writer comes back and says **fix**.
Run `python3 quarry/push.py fix` instead: it runs `prepare` on the post the button
sent, with its `--site-ref` and skipped plugins. If it says no post is waiting, ask the writer to
click the button first. Pass on any `warning:` line in one plain sentence.

It lints the post, creates the Quarry document, places every finding, and writes a review file
(default `tmp/blog-quarry/<post>/review.json`). It prints the counts and the numbered agent tasks.
Nothing is posted yet, and the document stays unshared until step 4.

### 2. Go straight to the rewrites

Don't ask anything first: no notes, no choices. The click on **Fix with my agent** (and the
**fix** that follows it) is the go-ahead. The writer steers after the suggestions are in Quarry, by accepting, rejecting, and
commenting (step 5). Don't show the Quarry document or a summary of the review until step 4 opens
it with the suggestions.

### 3. Write the suggestions

Read [`REWRITE.md`](./REWRITE.md) first. It is the editing guide: the stance, the voice, and one
recipe per rule. Then work in three passes, all in the review file.

**3a. Read the whole post and write the brief.** Read the post from top to bottom before changing
anything. Fill the review file's `brief`:

- `thesis`: the argument in one sentence.
- `arc`: how the sections build, in order.
- `protect`: the lines to keep (the hook, the closing, any line the post builds toward).
- `voice`: what every rewrite must keep consistent (tone, person, recurring terms).

Every rewrite has to serve this brief. By default, protect the opening, the closing, and any line the
post builds toward: the writer can still ask for changes in Quarry.

**3b. Triage: zoom out before changing anything.** Each item with `"kind": "agent"` is one
paragraph (`"scope": "paragraph"`), or one sentence when its paragraph has links or formatting. Its
`findings` list everything flagged there. Goals (`"kind": "goal"`) are post-wide counts: they point
at where to look, and they never require an edit.

For each task, first decide **change or keep**, with the brief in mind: would a senior engineer read
this paragraph as well written? Keep is a normal outcome, not an exception. Change it only when a
rewrite would clearly read better, not to bring a count down. When `prepare` says the review is
**light** (no serious flags), propose only small fixes to the flagged spots, as minimal edits
(for a flagged short sentence: join it to its neighbor if they're one thought). They're posted as
optional tweaks. Keep everything else as it is.

**3c. Rewrite what you decided to change.** For each task, do one of:

- Set `replacement` to the rewritten paragraph (or sentence), `recipe` to the recipe from
  `REWRITE.md` you used for the main finding (`rule-id/recipe`), and `reason` to one short sentence
  for the writer. The reason is the note they read in Quarry: say what reads better, in plain
  words, as an editor would. No rule names, recipes, commands, or dashes ("Opens with the point
  instead of a line about the industry.").
- Set `keep` to a short reason when the paragraph reads best as it is: it already reads well, the
  flag is a count rather than a problem in this paragraph, or it's the one frame a rule allows.

Rules for every rewrite:

- **Only what Phase 1 flagged.** Every change must address one of the task's findings, inside a
  flagged sentence or the sentence right next to it (when merging two). Don't change anything else,
  even something you'd improve: a typo, an unclear word, or a better phrasing the lint didn't flag
  stays as it is. `post` rejects a rewrite that fixes none of its findings or edits unflagged text.

- Rewrite like an editor, following `REWRITE.md`. Dash-for-comma swaps and "It isn't X. It's Y."
  frames turned into "Y rather than X" are rejected. A rewrite that barely changes the words gets a
  hint in the preview: if the paragraph already reads well, keep it instead. In a full (not light)
  review, `preview` and `post` hold the whole round when most rewrites barely change the words:
  moving a dash to parentheses or a colon across the post isn't a rewrite.
- The reason says what reads better, never a count ("to get under 15%" is not a reason).
- Stay inside the task's text. Keep every claim, number, link, inline code span, and product name.
  Add no new facts.
- Apply every fix in the task's `script_fixes`, exactly as listed (for example "Github" →
  "GitHub", "might potentially" → "might"). Overlapping suggestions can't both apply in Quarry, so
  the rewrite carries them and they aren't posted separately; `post` checks they're all there. If
  the task ends as `keep` or `skip`, the script fixes are posted on their own.
- Clear the task's named findings and trigger no new ones.
- Write plain text: no Markdown.

**3d. Preview, then check coherence.**

```
python3 quarry/push.py preview <review.json>
```

It writes `preview.md`, the post with every rewrite applied, and lints it as a whole. "Needs work"
lines (new findings, or a round made mostly of near-copies) must be fixed. "Advice" lines (a goal still missed) and "hint" lines (a rewrite
that barely changes the words, a note that cites a count) are for your judgment: act on them only
if the prose gets better. Read the preview end to end, the way a reader would, and re-run
`preview` after any change. Then answer each item of the review
file's `coherence` section in one line ("ok: …" or "fixed: …"):

- `transitions`: each rewrite flows from the sentence before and into the one after.
- `repetition`: no word, phrase, or sentence opening now repeats nearby.
- `argument`: the post still makes its case in the same order, with nothing lost.
- `hook_and_close`: the opening and the closing still land.
- `voice`: it reads as one writer, in the published posts' voice.
- `tells`: none of the other tells listed in `REWRITE.md` (reflexive lists of three, trailing "-ing"
  clauses, aphoristic closers, pronouns that changed referent).

`post` refuses to run until the brief is filled and the coherence pass matches the current
preview. Changing any rewrite afterwards means running `preview` and the pass again.

### 4. Check and post

```
python3 quarry/push.py post <review.json> --agent-name <Claude|Codex>
```

It checks the brief and the coherence pass, then re-lints a copy of the post with each rewrite
applied. A rewrite passes when its findings are
gone, no rule gets more findings, and no number, link, code span, or product name changed. Then it
lints all the rewrites applied together, since they can tip a post-wide count that each one alone
doesn't (merging sentences raises the share of short ones, for example). A retry marked `[all]`
means the combination: change or drop one rewrite.

- **Exit 2:** some rewrites failed and nothing was posted. Revise only the listed items once, run
  `preview` and the coherence pass again, then `post`. On the second run, rewrites that still fail
  become comments. Goals still missed never block: `post` prints them for you, and `compare` shows
  them to the writer.
- **Success:** it posts script suggestions and comments as **Blog lint** and your rewrites under
  your agent name, then opens the Quarry document in the browser and prints its URL (add
  `--no-browser` in a session without a browser). Running it again on the same document skips items
  that are already open.

Then tell the writer, in one message and nothing else:

> Your review is open in Quarry: <document URL>. Work through it there: accept, reject, comment,
> or edit. Say **next** whenever you want me to pick it up: I'll answer your comments with new
> suggestions, or wrap up when nothing's left open.

For a **light** review, lead with what to expect: "Not much to do here: this post already reads
well. The suggestions in Quarry are a few small, optional tweaks." The guide note in Quarry leads the
same way, and each tweak's note starts with "A small, optional tweak". If the triage found nothing
worth changing, say so ("Not much to do here: nothing to change.").

`post` narrows each rewrite to the words that changed: a one-word fix shows as a one-word
suggestion, not a replaced paragraph. Big rewrites still replace the paragraph.


### 5. Wait for "next"

Don't watch the document. The writer works in Quarry at their own pace and comes back to the
terminal when they want you. Each time they say **next** (or anything like "check my comments",
"I'm done"), run:

```
python3 quarry/push.py status <review.json>
```

- **Comments waiting for an answer** (`status` lists them): read `/blocks` and `/review`, treat each
  comment or reply as the writer's notes ("keep this line", "more casual", "skip this one"), reply in
  its thread (`comment.reply`), and propose any change as a **new suggestion** (`suggestion.add`),
  never as an edit, even when a comment says "change this" (stricter than Quarry's default). The same
  scope rule applies: change what the comment asks for, nothing else. Then say you've answered in
  Quarry and that they can say **next** again when ready.
- **Suggestions or comments still open, none waiting for you:** say how many are open, and that
  they can say **next** when they've finished, or **done** to wrap up as it is.
- **Nothing open** (`status` prints `done`), or the writer says **done**: go to step 6.

Don't accept, reject, or resolve the writer's items; the writer decides in Quarry.

### 6. Wrap up: compare, then offer to save

```
python3 quarry/push.py compare <review.json>
```

It saves the document's current text under the post's file name (title back in the frontmatter),
resolves the guide note, lints the text, and prints the comparison with the lint at prepare time:
AI-likeness, changed metrics, and each rule as fixed, better, open, worse, or new. Show that
comparison as printed.

**If the post comes from a website PR, ask once:** "Save this version to PR #N as a new commit?"
(save, or don't save). On save:

```
python3 quarry/push.py save <review.json>
```

It commits the Quarry version on top of the PR's branch and pushes it: a normal new commit, so it
shows in the PR's activity and can be reverted. It never force-pushes, rewrites history, or edits
the PR's title or description, and its message never includes the Quarry link. It refuses if the PR
has new commits since the round started, or is closed.

After a save, say so and offer the next round without starting it:

> Saved as a new commit on PR #N. Want me to run the blog lint on the new version?

If they say yes, open the lint view on the PR (`?source=pr&pr=N&file=<post>`) as
`lint/AGENTS.md` describes. If they don't save, or the post isn't from a PR, the round
ends with the comparison. Don't list remaining findings or propose other next steps.

Quarry never commits anything: its documents aren't connected to GitHub. The only write outside
Quarry is `save`, after the writer says yes.

## Messages to the writer

Talk to the writer in short, friendly lines, one emoji at the start. Never show raw commands, file
paths, review-file fields, or tool output: say what's happening in plain words. Use these, filling
in the details:

| Moment | Message |
|---|---|
| The click arrives | ✨ On it: reviewing *<post title>*. Back shortly with suggestions in Quarry. |
| Rewrites take a while | ✍️ Still writing: <N> paragraphs to go. |
| Posted (full review) | 📝 Your review is ready in Quarry: <link>. Accept, reject, comment, or edit there, then say **next**. |
| Posted (light review) | 🌿 Not much to do here: <post title> already reads well. A few small, optional tweaks are in Quarry: <link>. Say **next** when you're done. |
| Posted (nothing to change) | 🌿 Not much to do here: nothing to change in <post title>. The doc is in Quarry if you want to edit anything: <link>. Say **next** when you're done. |
| Comments answered | 💬 Answered <N> comments with new suggestions in Quarry. Say **next** when you're ready. |
| Still open | ⏳ <N> suggestions and <M> comments still open. Say **next** when you're done, or **done** to wrap up as it is. |
| Wrap-up | 📊 Here's what changed: then the comparison, as a short list (AI-likeness, rules fixed, what's still open). |
| Save question | 💾 Save this version to PR #<N> as a new commit? |
| Saved | ✅ Saved as a new commit on PR #<N>. Want me to run the blog lint on the new version? |
| Something failed | ⚠️ <what failed, in one plain sentence>, and what you'll do or need from them. |

## Outputs

- The Quarry document with suggestions and comments.
- The review file, with the lint snapshot (`lint`: counts, metrics, AI-likeness, Rooms mix), the
  brief, the coherence pass, and each item's outcome. A new round writes `review-2.json`, `review-3.json`, …
- After step 6: the Quarry version under `<review file>.quarry/<post file name>`, the printed
  comparison, and, if the writer said yes, one new commit on the post's PR.

## Validation and completion

A round is done when the writer has said they're finished, `compare` has printed the comparison,
and the writer has answered the save question (for a PR post). Every agent task ended as a
suggestion, a keep, a skip, or a failed-check comment. Nothing was edited.

Halt and tell the writer when:

- `prepare` can't reach Quarry or the post file doesn't exist.
- `post` says the document changed since prepare: run `prepare --doc` again.
- A rewrite fails twice: it's posted as a comment; mention it.

## Limitations

- Findings on text with links or formatting are comments, not suggestions: a suggestion would
  break the link or formatting in Quarry.
- Quarry keeps the frontmatter as hidden metadata, so the document shows the title as its top
  heading; reading the document back moves that heading into the frontmatter's `title`, edits
  included. Other frontmatter findings go in the post-wide comment, which sits on the title.
- Quarry rewraps paragraphs, so the Markdown it exports differs in line breaks from the original
  file.

## Runtime notes

- **Claude Code:** use `--agent-name Claude`.
- **Codex:** use `--agent-name Codex`.
