# Blog content lint

Checks a blog post against fixed rules and reports findings with line numbers. It's a script,
not an AI, so the same post always gets the same result. It reports only: nothing blocks or
edits a post.

| Check | What it covers |
|---|---|
| AI slop | Phrases that read as machine-written. |
| Style | Rhythm and voice, compared with the published posts. |
| Format | Link text, image alt text, heading levels. |
| AI-likeness | A 0–100 estimate of being flagged as AI-written. |
| Plugins | Site-specific checks, turned on in `site.json`: rule packs (such as required frontmatter, picture folders, brand spelling) and advisory code plugins. |

Colors: 🟢 pass, 🟡 near miss, 🔴 clearly off. Severity: error (breaks publishing), warning
(style), suggestion (advisory). To keep a deliberate choice, add `<!-- lint ignore rule-id -->`
above the paragraph. Details for every rule: [`GUIDE.md`](./GUIDE.md) (also the **Guide** tab).

## Setup

1. Python 3 (`python3 --version`). No other dependencies.
2. **`site.json`**: the only file with site-specific settings (website repo, published branch,
   content folders, clone locations, voice guide, Quarry server, plugins). Edit it, or point
   `BLOG_SITE_CONFIG` at your own. Without it, the lint runs the generic rules only.
3. A clone of the website repo, in one of `site.json`'s `clone_candidates` or at
   `BLOG_SITE_REPO`, for picture checks, live posts, and PRs. A post file inside a website clone is
   checked against that clone. Without one, those checks are skipped.
4. Optional: `gh` signed in, for PR titles in the browser view.

## Use

From the repository root:

```
python3 lint/server.py                  # browser view
python3 lint/server.py --post <post.md> # browser view, opened on that post
python3 lint/lint.py <post.md>          # terminal
```

In the browser view, **Fix with my agent** hands the open post to the agent session that started
the view, which turns the results into suggestions and comments in Quarry
([`../quarry/`](../quarry/README.md)).

Options: `--skip <plugin>`, `--json`, `--site-ref <ref>` (check pictures against a website branch,
e.g. `HEAD` for a checked-out branch). For agents: [`AGENTS.md`](./AGENTS.md).

Posts come from local files, the site's published branch, and its PRs.

## Files

| Path | What it is |
|---|---|
| `rules.json` | The generic rules and AI-likeness signals. |
| `site.json` | Site-specific settings and which plugins are on. |
| `lint.py` | The checker's entry point. |
| `engine/` | The checker's parts: reading posts, rules, grading, pictures, AI-likeness, plugins, output. |
| `server.py`, `sources.py`, `view.html` | The browser view and where it gets posts. |
| `plugins/` | Site-specific plugins, each with a README: rule packs (`rules.json`) and code plugins (`<name>.py`). |
| `GUIDE.md` | What each rule checks and why. |
| `tests/` | Tests for the lint's features. |

## Changing rules

Edit `rules.json` or `plugins/rooms/rooms.json`, then **Re-run lint**. Update `GUIDE.md` in the
same change, and run the tests:

```
python3 -m unittest discover -s lint/tests
python3 -m unittest discover -s lint/plugins/rooms/tests
```
