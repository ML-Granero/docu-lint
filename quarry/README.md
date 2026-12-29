# Lint results → Quarry

Takes a post's lint results and turns them into suggestions and comments in a Quarry document,
where the writer accepts or rejects them. It adds only suggestions and comments: it never edits
the post, the document's text, or git. The lint itself stays a checker.

| Item | Signed | From |
|---|---|---|
| Script suggestion | Blog lint | The lint's fixed replacements ("Github" → "GitHub") |
| Agent suggestion | Claude or Codex | An agent's rewrite of a flagged sentence, re-linted before posting |
| Comment | Blog lint | Findings no suggestion can fix, in one plain sentence each, plus a note on the title saying how the review works. Post-wide findings stay in the lint view. |

Agents follow [`SUGGEST.md`](./SUGGEST.md): the click on Fix with my agent is the go-ahead, and the
writer steers afterwards by commenting in Quarry.

## Use

From the repository root:

```
python3 quarry/push.py prepare <post.md>      # lint, create the doc, write the review file
python3 quarry/push.py post <review.json>     # check rewrites, post everything
```

Options: `prepare --doc <url>` (re-lint an existing document's current text), `--server <url>`
(default `$QUARRY_SERVER`, then `quarry_server` in the lint's `site.json`), `--skip rooms`, `--out <file>`;
`post --agent-name Codex`.

A shared Quarry server may keep documents only for a while, and anyone with a document's URL can
open it. For anything not headed for the public blog, run `quarry server start` and pass
`--server http://127.0.0.1:7831`.

## Files

| Path | What it is |
|---|---|
| `SUGGEST.md` | The agent playbook. |
| `push.py` | `prepare` and `post`. |
| `anchor.py`, `plaintext.py` | Place findings on Quarry's block text (no network). |
| `build.py`, `metrics.py` | Sort findings into script suggestions, agent tasks, and comments. |
| `verify.py`, `resolve.py` | Re-lint each agent rewrite, check numbers, links, code, and product names, and decide suggestion, retry, or comment. |
| `notes.py` | The plain-sentence notes the writer reads in Quarry. |
| `save.py` | Saves the Quarry version to the post's PR as a new commit. |
| `client.py`, `docstate.py` | Quarry HTTP calls (refuses anything but comments and suggestions), and what's already in the document. |
| `title.py` | Shows the post's title as the document's top heading, and moves it back to the frontmatter. |
| `gates.py`, `compare.py` | The brief and coherence gates, and the before/after comparison. |
| `REWRITE.md` | The editing guide agents follow for rewrites. |
| `tests/` | Tests, with saved Quarry block layouts as fixtures. |

How a rule's findings can be fixed (`fix` and `replace` in `rules.json`) is described in the
lint's [`GUIDE.md`](../lint/GUIDE.md).

## Tests

```
python3 -m unittest discover -s quarry/tests
```
