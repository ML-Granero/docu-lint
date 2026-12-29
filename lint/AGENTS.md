# Lint a blog post

Run every command from the repository root. Needs Python 3 only.

## 1. Open the results in the local view (default)

The person reviews the results themselves. Start the view on the post, in the background (it
keeps running):

```
python3 lint/server.py --post <path/to/post.md>
```

For a website PR, use `--pr <number>` instead of `--post`: the view opens on the PR's post.

Wait for the line `Docu Lint view running at <url>`, then reply only:

> The lint finished. The results are open at <url>. To get suggestions in Quarry, click
> **✨ Fix with my agent** there, then say **fix** here.

If the server printed a `warning:` line first (for example, this checkout is behind its remote),
pass it on in one plain sentence and offer to fix it. Do not summarize or interpret the findings
unless the person asks. Opening another view while one
is running is fine: it uses the next free port.

Don't watch the view's output. The **Fix with my agent** button saves the request, and the view
tells the person to come back and say **fix**. When they do (or say "go", "fix it", or similar),
follow `quarry/SUGGEST.md`, starting with `python3 quarry/push.py fix`.

- Pasted text: save it as `<post-slug>.md` first; the slug is used for the tracking-link check.
- A post on a checked-out website branch: pass its path inside the website clone.
- Live posts: start the view without `--post` and tell the person to pick the post on the left.

## 2. Fallback: debrief in the chat

Only if the view can't be used: the server fails to start, there's no browser (a remote or
headless session), or the person asks for a summary. Run:

```
python3 lint/lint.py <post.md>          # add --skip rooms to leave Rooms out
```

Report errors first, then red and yellow warnings: line number, the words flagged, a concrete
fix. Then the AI-likeness score and the Rooms suggestion, as advice. Skip what passes. Rule
meanings: `lint/GUIDE.md`.

To turn the results into suggestions and comments in Quarry instead, follow
`quarry/SUGGEST.md`.

In both cases: edit the post only if asked, and never commit or publish. To keep a flagged choice,
add `<!-- lint ignore <rule-id> -->` above that paragraph.

## Troubleshooting

| Problem | Fix |
|---|---|
| `can't open file …` | Not in the repository root: `cd` there first. |
| `no such post file` | Check the path; relative paths start from the repository root. |
| `website checkout not found` | Clone the website repo (`repo` in `site.json`) into one of its `clone_candidates`, or `export BLOG_SITE_REPO=<path-to-website>`. |
| `Missing file` for a picture that exists | Pictures are read from git, not the folder: commit it (the post's own clone is used), or `git -C <website> fetch origin` if it's already merged. |
| PR won't load in the view | Check the PR number and access to the website repo; run `gh auth login` for titles. |
| `ports … are all in use` | Stop old views: `kill $(lsof -t -iTCP:8765-8774)`. |
| Rooms says "Not enough to tell" or "Too short" | Not an error: too few Room signals, or under 150 words. |
| AI-likeness shows "Too short to score" | Not an error: posts under 150 words get no score. |
