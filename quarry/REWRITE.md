# How to rewrite a paragraph for the blog

Read this before writing any rewrite in `SUGGEST.md` step 3. It says how to turn lint findings into
edits that read like a good blog post, not like a find-and-replace. It's built from common traits of
widely admired engineering and product blogs and from standard style references (plain words,
cutting what isn't needed, claims as strong as the evidence allows).

## The stance

You are the post's editor. A finding tells you a paragraph has a problem; it doesn't tell you the
fix. Every rewrite has to read better than the original to an experienced reader, not just pass the
lint.

- **Only what the lint flagged.** Every edit answers a finding. Leave everything else exactly as the
  writer wrote it, even what you'd change yourself: that's the writer's call, not the lint's.
- **Rewrite the problem, not the symptom.** Swapping "—" for "," or deleting a phrase is not a
  rewrite. Decide what the sentence is trying to do, then write it the way a good human writer would.
  `post` rejects punctuation swaps, except the two recipes that are punctuation by nature: an aside
  moved into parentheses (`parenthesize-aside`) and a list introduced by a colon (`introduce-list`).
- **Don't trade one tell for another.** "It isn't X. It's Y." turned into "Y rather than X" or "Y, not
  X" is the same pattern reversed. `post` rejects it.
- **Density is the problem, not the device.** Good writers use a dash, a short line, or a contrast now
  and then. What reads as machine-written is the reflex: the same move in every paragraph.
- **Keep what the paragraph is for.** Its claim, its evidence, and its place in the argument stay. Its
  wording can change.
- **Keep the writer's best lines.** The brief (step 3a) lists the lines to protect. Rewrite around
  them.
- **One rewrite per paragraph.** A paragraph can carry several findings. Write one version that clears
  all of them and still flows.
- **Decide before you edit.** Zoom out first: does this paragraph already read well? Keep is a normal
  outcome. Post-wide counts ("drop at least 9 of the 13 em-dashes") point at where to look; they
  never justify an edit on their own. A cosmetic change made to move a number (a period turned into
  ", and", a few words added to lengthen a sentence) makes the post worse.
- **Match the size of the edit to the post.** A heavily flagged post needs real rewrites. A post with
  only minor flags gets small, optional fixes to the flagged spots. Write the smallest edit that fixes
  the finding; the tool shows only the words you changed.

## What well-written tech posts do

- **Open with a fact, a number, or the reader's situation,** never with the state of the industry.
- **State the claim early and plainly;** the evidence follows.
- **Let specifics carry the emphasis:** counts, named systems, concrete patterns instead of
  intensifiers. If the post has no number for a claim, name the concrete thing. Never invent a number.
- **Mostly medium declarative sentences,** with a short one about once per section, right after a long
  build, carrying a new fact.
- **Hedge only where unsure, and say so** in the first person. Everything certain stays unqualified.
- **Be candid about tradeoffs.** Admitting what doesn't work earns trust with technical readers.
- **Close on the point or on what the reader can do,** not on a recap or a quotable line.

## The voice

Follow the house voice guide named in `site.json` (`voice_guide`), and match the site's published
posts rather than any one author. Without a voice guide, use these defaults:

- **"We" for what the company did, measured, or believes,** and "you" for the reader. Add "we" only
  where the company actually has a view in the paragraph.
- **Problem, then pivot:** set up the obvious view, then turn on it with *Yet*, *However*, or *But*.
- **Calm about the solution.** Problems can be vivid; the fix is described plainly. No hype, no
  exclamation points.
- **Keep technical nouns constant.** Readers take a new word for a new thing. Don't cycle synonyms.

## Recipes

Each rewrite names the recipe it used in its `recipe` field, as `rule-id/recipe`. When a paragraph
has several findings, name the main one. `post` checks that the recipe exists for one of the
paragraph's rules.

### Em-dashes (`emdash-density`)

First classify what the dash does, then pick the move. Never swap it for a comma by reflex: that
usually makes a comma splice or a run-on.

- **`introduce-list`**: what follows the dash lists or explains what came before. Use a colon after a
  complete lead-in.
- **`parenthesize-aside`**: what follows is skippable color. Use parentheses.
- **`fold-aside`**: the aside matters but interrupts. Move it to the end, or make it a clause of the
  sentence ("which…", "while…").
- **`split`**: the dash joins two complete thoughts. Make them two sentences, each with its own
  subject and verb.
- **`because-clause`**: the dash lands a punchline ("…— because it was."). Give it a full clause that
  says why, or its own sentence. Never leave a dangling dramatic tail.
- **`keep-one`**: one real mid-sentence break per post is fine, where commas would be ambiguous
  because the inserted phrase has commas of its own. Set `keep` and say so.

### "It isn't X. It's Y." (`not-x-its-y`)

- **`lead-with-y`**: state the true claim and leave the wrong one implied.
- **`attribute-and-correct`**: if X is a belief readers really hold, name it ("Many teams assume…")
  and correct it in the next sentence with a fact.
- **`but-in-one-sentence`**: make the contrast inside one sentence with *but*, *yet*, or *since*.
- **`ask-and-answer`**: pose the question the reader has, then answer it. Use rarely.
- **`keep-the-strongest`**: the rule allows one frame per post. Keep it where the misconception is
  central (often the closing) and set `keep` on that paragraph.

Not allowed as a fix: "Y rather than X", "Y, not X", "less X than Y". They are the same frame.

### Setup phrases (`heres-the-setup`)

- **`start-at-the-point`**: delete "The uncomfortable part is that", "Here's the thing", "The real
  problem is", and check that the sentence still stands. If the phrase carried a stance, show it
  through the content.

### AI-sounding openers, hype, and told feelings (`ai-openers`, `hype`, `telling-feelings`)

- **`direct-claim`**: replace the opener ("In today's world", "Let's dive in") with the paragraph's
  claim or a fact about the reader's situation.
- **`fact-not-adjective`**: replace a word of significance ("revolutionary", "game-changing") with the
  fact that would justify it. If the post has no such fact, cut the word. Write "is", not "serves as".
- **`describe-the-situation`**: replace "you're probably frustrated" with the situation that causes
  it, and let the reader feel it.

### Hedging, filler pairs, and corporate phrases (`hedging`, `redundant-pairs`, `uncomparables`, `corporate-speak`)

- **`commit`**: make the claim as strong as it can be without becoming false. Cut stacked qualifiers;
  keep one hedge only on the claim that is really uncertain, preferably as a narrower claim.
- **`plain-words`**: say it in plain words. "Move the needle" becomes what moves. "In close proximity
  to" becomes "near". "More unique" becomes how it differs.

### Sentence rhythm (`short-sentences`, `sentence-length`)

- **`merge-for-flow`**: join a short sentence to its neighbor when they are one thought, with a real
  connective (*because*, *so*, *which*, *and*, *but*), not a comma splice.
- **`keep-the-punch`**: one short sentence per section can stay if it carries a new fact after a long
  build. No more than two short sentences in a row.

## Other tells to avoid in any rewrite

Checked in the coherence pass (step 3d), because the lint doesn't catch them all:

- **Lists of three** by reflex. Use the real number of items.
- **Trailing "-ing" significance clauses** ("…, highlighting the importance of X").
- **Quotable one-liners and tidy summarizing closers** ("Ultimately, …").
- **"The X? A Y."** reveals, and **"Not X. Not Y. Just Z."** Answer directly.
- **Invented labels** unless the post defines and reuses them.
- **Pronouns that changed referent** after restructuring.

## Before and after

Invented examples. Every fact kept, nothing added.

- "Our scheduler retries failed jobs — up to five times, with backoff, across every region." → "Our
  scheduler retries failed jobs up to five times, with backoff, in every region." (`fold-aside`)
- "What's slow isn't the build. It's the queue in front of it." → "The build is fast, but the queue
  in front of it isn't." (`but-in-one-sentence`)
- "Here's the thing: most flaky tests share one cause — shared state between runs." → "Most flaky
  tests share one cause: state shared between runs." (`start-at-the-point`, then `introduce-list`)
- "Caching cut install time. Not by much." → "Caching cut install time, though only a little."
  (`merge-for-flow`)

Weak fixes the guide rejects: ", because it was." for "— because it was." (a comma swap), and "…is
the queue, rather than the build." (the frame reversed).

## Before you hand it over

For every rewrite, read it in its paragraph with the sentence before and after, and check:

1. Does it answer a finding, and only that?
2. Does it flow, and would it fit the site's published posts?
3. Did it only move punctuation, or reverse a frame? Then rebuild it.
4. Is every claim, number, name, link, and code span still there, with nothing new added?
5. Does it repeat a word or opening used nearby, or change what a pronoun refers to?
