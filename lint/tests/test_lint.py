"""Tests for lint.py features that aren't rule thresholds.

Run from the repository root:
  python3 -m unittest discover -s lint/tests -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

LINT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LINT))
import lint  # noqa: E402

from engine import config  # noqa: E402

RULES = config.load_rules()  # rules.json plus the packs this site turns on (site.json)
HEAD = "---\ntitle: T\npublishDate: 2026-09-25\nauthor: A\nauthorTitle: B\ndescription: d\n---\n\n"


def run(body, skip=("rooms",)):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "test-post.md"
        path.write_text(HEAD + body)
        report = lint.run(path, RULES, skip=set(skip))
    return {r["id"]: r for r in report["results"]}, report


class LintFeatures(unittest.TestCase):
    def test_new_rules_fire(self):
        res, _ = run("The end result was very unique and the the team loved it!! "
                     "We shipped it on Github. Move the needle.\n\n"
                     "See [click here](https://example.com) and ![](/x.png).\n\n# Body title\n")
        for rule in ("redundant-pairs", "uncomparables", "doubled-words", "hyperbolic-punctuation",
                     "product-names", "corporate-speak", "link-text", "image-alt-text", "headings"):
            self.assertEqual(res[rule]["status"], "fail", rule)

    def test_inline_code_and_urls_are_skipped(self):
        res, _ = run("Run `delve into logs` and read [docs](https://example.com/delve).\n")
        self.assertEqual(res["ai-openers"]["status"], "pass")

    def test_hidden_urls_are_not_empty_links(self):
        res, _ = run("Read [the docs](https://example.com/guide).\n")
        self.assertEqual(res["link-text"]["status"], "pass")

    def test_ignore_comment_covers_next_paragraph_only(self):
        res, _ = run("<!-- lint ignore corporate-speak -->\nIt is low-hanging fruit.\n\n"
                     "It is low-hanging fruit again.\n")
        self.assertEqual(len(res["corporate-speak"]["findings"]), 1)
        self.assertEqual(res["corporate-speak"]["suppressed"], 1)

    def test_disable_turns_off_whole_post_findings(self):
        res, _ = run("<!-- lint disable concrete-numbers -->\nNo figures here at all.\n")
        self.assertEqual(res["concrete-numbers"]["status"], "pass")

    def test_enable_restores_a_rule(self):
        res, _ = run("<!-- lint disable doubled-words -->\nthe the\n\n<!-- lint enable -->\nto to\n")
        self.assertEqual([f["match"] for f in res["doubled-words"]["findings"]], ["to to"])

    def test_wider_setup_phrases_and_longer_frames(self):
        res, _ = run("Here's the part that's easy to miss: this isn't a slow-build problem that goes away "
                     "with a faster CI runner next quarter. It's structural.\n")
        self.assertEqual(res["heres-the-setup"]["status"], "fail")
        self.assertEqual(len(res["not-x-its-y"]["findings"]), 0)  # one frame is allowed
        self.assertIn("1 found", res["not-x-its-y"]["value"])

    def test_every_rule_has_a_severity(self):
        res, _ = run("Text.\n")
        self.assertTrue(all(r["severity"] in ("error", "warning", "suggestion") for r in res.values()))

    def test_short_posts_get_no_ai_likeness_score(self):
        _, report = run("A short post.\n")
        self.assertIsNone(report["ai_likeness"]["score"])


# One sentence per fixed replacement: (sentence, the sentence with the fix applied).
FIXES = [
    ("It might potentially fail.", "It might fail."),
    ("It could possibly fail.", "It could fail."),
    ("Ignore past history.", "Ignore history."),
    ("Tests are absolutely essential.", "Tests are essential."),
    ("Each and every build counts.", "Every build counts."),
    ("A free gift for you.", "A gift for you."),
    ("Learn the basic fundamentals.", "Learn the fundamentals."),
    ("It will completely eliminate flakes.", "It will eliminate flakes."),
    ("Our future plans are big.", "Our plans are big."),
    ("Join together with them.", "Join with them."),
    ("Combine together both sets.", "Combine both sets."),
    ("Collaborate together on it.", "Collaborate on it."),
    ("Repeat again tomorrow.", "Repeat tomorrow."),
    ("That is a true fact.", "That is a fact."),
    ("Revert back the change.", "Revert the change."),
    ("The risk still remains.", "The risk remains."),
    ("They are few in number.", "They are few."),
    ("Enter your PIN number.", "Enter your PIN."),
    ("A very unique case.", "A unique case."),
    ("The the build broke.", "The build broke."),
    ("It broke!!", "It broke!"),
    ("It broke?!", "It broke?"),
    ("It broke!?", "It broke?"),
    ("We use Github.", "We use GitHub."),
    ("We use Gitlab.", "We use GitLab."),
    ("We use Javascript.", "We use JavaScript."),
    ("We use Typescript.", "We use TypeScript."),
    ("We use NodeJS.", "We use Node.js."),
    ("We use Nodejs.", "We use Node.js."),
    ("We use Postgresql.", "We use PostgreSQL."),
    ("We use PostgreSql.", "We use PostgreSQL."),
    ("We use Mysql.", "We use MySQL."),
]


def fixed(body, res):
    """Apply every replacement from the lint's findings, right to left on each line."""
    lines = body.split("\n")
    hits, end = [], {}
    for f in sorted((f for r in res.values() for f in r["findings"] if "replacement" in f),
                    key=lambda f: (f["line"], f["col"])):
        if f["col"] >= end.get(f["line"], 0):  # two patterns on the same words: fix once
            hits.append(f)
            end[f["line"]] = f["col"] + len(f["match"])
    for f in reversed(hits):
        n, c = f["line"] - len(HEAD.split("\n")), f["col"]
        lines[n] = lines[n][:c] + f["replacement"] + lines[n][c + len(f["match"]):]
    return "\n".join(lines)


def failing(res):
    return {i for i, r in res.items() if r["status"] == "fail"}


class Fixes(unittest.TestCase):
    def test_fix_values(self):
        for r in RULES["rules"]:
            self.assertIn(r.get("fix", "none"), ("replace", "agent", "none"), r["id"])
            if r.get("fix") == "replace":  # every pattern carries its replacement
                self.assertTrue(all(isinstance(p, dict) for p in r["patterns"]), r["id"])

    def test_every_replacement_has_an_example(self):
        import re
        for r in (r for r in RULES["rules"] if not r.get("plugin")):  # packs test their own
            for p in r.get("patterns", []):
                if isinstance(p, dict):
                    flags = 0 if r.get("case_sensitive") else re.I
                    self.assertTrue(any(re.search(p["pattern"], s, flags) for s, _ in FIXES),
                                    f"{r['id']}: no example for {p['pattern']}")

    def test_replacements_fix_and_add_nothing(self):
        for sentence, want in FIXES:
            with self.subTest(sentence):
                res, _ = run(sentence + "\n")
                self.assertEqual(fixed(sentence + "\n", res), want + "\n")
                before, after = failing(res), failing(run(want + "\n")[0])
                self.assertFalse(after - before, "the fix added a finding")
                fixed_rules = {i for i, r in res.items() if any("replacement" in f for f in r["findings"])}
                self.assertFalse(after & fixed_rules, "the fix didn't clear its finding")

    def test_replacements_keep_a_and_an(self):
        """'an added bonus' -> 'an bonus' breaks, so a fix must start with the same kind of sound."""
        def vowel(word):
            return word[:1].lower() in "aeio" or (word[:1].lower() == "u" and not word.lower().startswith("uni"))
        for sentence, want in FIXES:
            res, _ = run(sentence + "\n")
            for f in (f for r in res.values() for f in r["findings"] if "replacement" in f):
                verb = f["match"].lower().startswith("completely ")  # no article before a verb
                if f["replacement"][:1].isalpha() and not verb:
                    self.assertEqual(vowel(f["match"]), vowel(f["replacement"]), f["match"])

    def test_findings_carry_column_and_fix(self):
        res, _ = run("We use Github and it might potentially break.\n")
        f = res["product-names"]["findings"][0]
        self.assertEqual((f["col"], f["replacement"]), (7, "GitHub"))
        self.assertEqual(res["product-names"]["fix"], "replace")
        self.assertEqual(res["hedging"]["fix"], "agent")
        self.assertEqual(res["image-alt-text"]["fix"], "none")

    def test_patterns_without_a_replacement_get_none(self):
        res, _ = run("It could be argued that this is fine.\n")
        self.assertNotIn("replacement", res["hedging"]["findings"][0])


class FixWithAgent(unittest.TestCase):
    def test_handoff_line_names_the_post_and_the_playbook(self):
        import contextlib
        import io
        import server
        import sources
        from unittest.mock import patch
        draft = "sample.md"
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(sources, "drafts", return_value=[draft]), patch("handoff.write"):
            res = json.loads(server._fix({"file": [draft], "source": ["draft"], "skip": ["rooms"]}))
        line = out.getvalue().strip()
        self.assertEqual(res["handoff"], line)
        self.assertTrue(line.startswith(server.HANDOFF))
        self.assertIn("quarry/SUGGEST.md", line)
        self.assertIn(f"push.py prepare drafts/{draft} --skip rooms", line)

    def test_unknown_draft_is_refused(self):
        import sources
        with self.assertRaises(FileNotFoundError):
            sources.post_file("draft", "no-such-post.mdx")


if __name__ == "__main__":
    unittest.main()


class Handoff(unittest.TestCase):
    def test_button_request_is_taken_once(self):
        import handoff
        with tempfile.TemporaryDirectory() as d:
            handoff.FILE, saved = Path(d) / "handoff.json", handoff.FILE
            try:
                self.assertIsNone(handoff.take())
                handoff.write(Path("post.md"), "refs/remotes/origin/pr/7", "rooms")
                request = handoff.take()
                self.assertEqual((request["post"], request["site_ref"], request["skip"]),
                                 ("post.md", "refs/remotes/origin/pr/7", "rooms"))
                self.assertIsNone(handoff.take())
            finally:
                handoff.FILE = saved


class Freshness(unittest.TestCase):
    def git(self, repo, *args):
        lint.tool("git", "-C", repo, *args, check=True)

    def test_counts_commits_behind_upstream(self):
        import freshness
        with tempfile.TemporaryDirectory() as d:
            origin, clone = Path(d) / "origin", Path(d) / "clone"
            self.git(d, "init", "-q", "-b", "main", str(origin))
            for n in range(3):
                self.git(origin, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                         "commit", "-q", "--allow-empty", "-m", f"c{n}")
            self.git(d, "clone", "-q", str(origin), str(clone))
            self.git(clone, "reset", "-q", "--hard", "HEAD~2")
            freshness.REPO, saved = clone, freshness.REPO
            try:
                self.assertEqual(freshness.behind(fetch=False), 2)
                self.assertIn("2 commits behind", freshness.warning(fetch=False))
                self.git(clone, "pull", "-q", "--ff-only")
                self.assertIsNone(freshness.warning(fetch=False))
            finally:
                freshness.REPO = saved
