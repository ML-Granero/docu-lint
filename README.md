# Docu Lint

Check English writing for repeated words, vague links, inconsistent product names,
skipped headings and more. The web app runs the Python rules in your browser.
No account, API key or document upload is required.

**[Open Docu Lint](https://ml-granero.github.io/docu-lint/)** · [What’s new](CHANGELOG.md)

The public app runs without Quarry. GitHub Pages serves the app files, and your browser checks your writing on your device.

## Feedback

[GitHub project](https://github.com/ML-Granero/docu-lint) · [Report a bug](https://github.com/ML-Granero/docu-lint/issues/new?template=bug.md) · [Suggest an improvement](https://github.com/ML-Granero/docu-lint/issues/new?template=suggestion.md)

Sign in to GitHub to post feedback. [Browse existing issues](https://github.com/ML-Granero/docu-lint/issues) to see
whether someone has already raised your idea. Reports are public, so please use
made-up examples and leave out private drafts.

## Check a document

Choose **Try a sample**, paste text or drop a file onto the page. Select a writing
profile and click **Check writing**. Click a finding to see the passage. You can
turn off individual rules, edit the extracted text, check again and download a
plain-text report. The original document stays unchanged. Reloading clears the draft.

| Profile | What it checks |
| --- | --- |
| General writing | Wording, repetition, product names, links and heading levels |
| Blog post | Adds editorial rhythm and voice targets and expects the site to supply the page title |
| Documentation | Adds checks for instructions such as “simply run” |
| README | Looks for a section about installation, usage or getting started |
| Changelog | Looks for a version, date or Unreleased heading |

The web app starts in General writing. The CLI defaults to Blog post for compatibility.
The last three profiles build on General writing.

| Input | What to expect |
| --- | --- |
| Paste, Markdown, MDX, plain text | Markdown syntax is recognized. MDX components are never executed. |
| Word (.docx), OpenDocument (.odt) | Paragraphs and standard headings. Image and link checks are skipped. |
| PDF | Selectable text only. Reading order may vary. Structural checks are skipped. |
| HTML | Text, headings, link labels and image alt text. Scripts do not run. |
| Google Docs | Paste text or choose File → Download → Microsoft Word (.docx) first. |

Use a recent browser. The first check downloads the Python runtime, about 14 MB
before compression. Files are limited to 20 MB and checks to 500,000 characters.
Line numbers refer to the extracted text. Scans, images and encrypted files are
unsupported. The checker uses patterns and cannot verify facts or authorship.

## Ask your preferred AI agent for an edit

Choose **Fix it with my AI agent** in the results. Review the instructions,
the draft you just checked and your report. For files, the draft is extracted
text. You can remove anything sensitive before sharing.

- **Copy & open** copies the preview and opens ChatGPT, Claude, Gemini or Copilot.
  Paste it into the chat when ready. Choose **Another agent** to copy only.
- **Prefill the chat directly** is available for shorter ChatGPT and Claude prompts.
  The link contains the preview and sends it to the provider on opening. It may
  be logged, appear in browser history or submit immediately. Keep private
  drafts out of links. If your provider ignores the link, use copy and paste.

Docu Lint remembers the chosen agent in this browser when storage is available.
Checking remains local. Using an external assistant is optional and subject
to its own privacy terms and account limits. No API key or Quarry setup is needed.

## Read your results

Expand any category to see the grade for each rule. AI-likeness shows nine writing
patterns in drafts of at least 150 words. Its score cannot establish authorship.

For marketing drafts, enable **Three Rooms analysis** before checking. Optionally
enter a product and website. The checker uses these as text matches and never visits
the website. It shows how much of the recognized material covers change, stakes
and product, with suggestions and a section breakdown. Both analyses are advisory.

Three Rooms draws on [LEANSTACK](https://leanstack.com/) training. LEANSTACK
was founded by Ash Maurya, author of *Running Lean*. Docu Lint uses its own
[signals and scoring](lint/plugins/rooms/README.md).

## Run the browser app locally

From the repository root run `python3 -m http.server 8000 --bind 127.0.0.1 --directory docs`
and open [localhost](http://127.0.0.1:8000/). All runtime assets are bundled.
Opening the HTML file directly will not start the worker.

## Use the Python CLI

The CLI takes plain text, Markdown and MDX. Use the web app for Word, ODT and PDF.

Use Python 3.11 or newer. The checker uses only the standard library.

```sh
git clone https://github.com/ML-Granero/docu-lint.git
cd docu-lint
python3 lint/lint.py examples/post.md --profile general
python3 lint/lint.py --help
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
- The separate, opt-in [Quarry workflow](quarry/README.md) sends drafts to a server you
  configure with QUARRY_SERVER. Only use a server you trust.

See [CLI and browser options](lint/README.md) for more detail.

## Run the tests

With [Qlty CLI](https://qlty.sh/cli) and npm installed, run `npm run quality` to
check the source with Bandit, Ruff and Biome, scan for duplication and complex
functions, and run all Python tests. Qlty runs on the project code only. The web
app never connects to Qlty. To run just the Python tests, use the commands below.

```sh
python3 -m unittest discover -s lint/tests
python3 -m unittest discover -s lint/plugins/rooms/tests
python3 -m unittest discover -s quarry/tests
```

## Publish with GitHub Pages

In Settings → Pages choose **Deploy from a branch**, select **main** and **/docs**,
then save. GitHub publishes changes from that folder automatically. No server
functions or paid services are used.

The [web build](web/build.mjs) copies the generic Python engine, rules, profiles and
pinned browser dependencies into the site. After editing the engine or dependencies,
use Node 22.13+ and run `npm ci --ignore-scripts` followed by `npm run build`.
Commit the updated assets with your changes. Keep private drafts and site settings
outside docs. [Third-party notices](docs/lib/NOTICE.txt).


## Keep readers informed

When a change affects writers, update [What’s new](CHANGELOG.md) in the same
change. Put the newest date first. Describe what readers can do, where to find
it and any limits that matter. Include fixes in terms of the problem readers
experienced. Leave out internal maintenance and changes still in planning.
