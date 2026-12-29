# docu-lint

Review Markdown and MDX drafts from a terminal or local browser. Find vague links,
missing alt text, heading jumps, repeated phrasing and inconsistent product spelling.
Each finding points to the line you can edit. The checker leaves your files unchanged.

## Try it

Use Python 3.11 or newer. The checker uses only the standard library.

```sh
git clone https://github.com/ML-Granero/docu-lint.git
cd docu-lint
python3 lint/lint.py examples/post.md
python3 lint/lint.py examples/post.md --json
python3 lint/server.py --post examples/post.md
```

The example deliberately spells GitHub incorrectly and uses “click here” as link text.
Replace the example path with any draft. The browser view runs on localhost.
The AI-likeness score counts writing patterns and cannot establish authorship.

## Adapt it to your blog

- Start with the [rule guide](lint/GUIDE.md). Adjust style thresholds in
  [rules.json](lint/rules.json) to suit your own posts.
- Put local posts in `drafts/` or pass a file directly. For optional website checks,
  copy `lint/site.example.json` to `lint/site.json` and edit the paths relative to
  the repository root. Add a `repo` value such as `owner/website` for PR lookups.
- The example enables [Rooms](lint/plugins/rooms/README.md), an advisory check
  for the intended audience of a post. Customize the sample product in rooms.json.
- The optional [Quarry workflow](quarry/README.md) sends drafts to a server you
  configure with QUARRY_SERVER. Only use a server you trust.

See [CLI and browser options](lint/README.md) for more detail.

## Run the tests

```sh
python3 -m unittest discover -s lint/tests
python3 -m unittest discover -s lint/plugins/rooms/tests
python3 -m unittest discover -s quarry/tests
```
