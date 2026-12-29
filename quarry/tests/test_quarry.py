"""Tests for the lint-to-Quarry step. No network: block layouts are saved Quarry reads.

Run from the repository root:
  python3 -m unittest discover -s quarry/tests -v
"""
import json
import sys
import unittest
from pathlib import Path

QUARRY = Path(__file__).resolve().parents[1]
FIXTURES = QUARRY / "tests" / "fixtures"
sys.path.insert(0, str(QUARRY))
sys.path.insert(0, str(QUARRY.parent / "lint"))

import anchor  # noqa: E402
import build  # noqa: E402
import client  # noqa: E402
import gates  # noqa: E402
import lint  # noqa: E402
import push  # noqa: E402
import resolve  # noqa: E402
import save  # noqa: E402
import scope  # noqa: E402
import docstate  # noqa: E402
import verify  # noqa: E402

from engine import config  # noqa: E402

RULES = config.load_rules()


def load(name):
    post = FIXTURES / f"{name}.mdx"
    blocks = json.loads((FIXTURES / f"{name}.blocks.json").read_text())["blocks"]
    return post, anchor.Located(post.read_text().split("\n"), blocks)


def items_for(name):
    post, loc = load(name)
    return build.build(lint.run(post, RULES, skip={"rooms"}), loc, RULES), post


def findings(post):
    report = lint.run(post, RULES, skip={"rooms"})
    return [(r["id"], f) for r in report["results"] for f in r["findings"]]


class Anchoring(unittest.TestCase):
    def test_every_block_is_found(self):
        for name in ("findings", "edge-cases", "rhythm-sample", "plain-sample"):
            _, loc = load(name)
            self.assertEqual(len(loc.spans), len(loc.blocks), name)

    def test_findings_land_on_the_flagged_words(self):
        post, loc = load("findings")
        for rule, f in findings(post):
            if f.get("col") is None or rule == "link-text":
                continue
            a = loc.place(f)
            self.assertIsNotNone(a, (rule, f))
            self.assertEqual(a["quote"], f["match"], rule)

    def test_repeats_pick_the_right_occurrence(self):
        post, loc = load("findings")
        github = [loc.place(f) for rule, f in findings(post) if rule == "product-names" and f["match"] == "Github"]
        self.assertEqual(len({(a["block_id"], a["start"]) for a in github}), len(github))

    def test_wrapped_line_maps_back_to_the_source(self):
        post, loc = load("findings")
        f = next(f for rule, f in findings(post) if rule == "hedging" and f["match"] == "might potentially")
        a = loc.place(f)
        self.assertEqual(loc.source(a["block_id"], *a["py"]), [[f["line"], f["col"]],
                                                               [f["line"], f["col"] + len(f["match"])]])

    def test_link_and_bold_text_is_marked_formatted(self):
        post, loc = load("findings")
        bold = next(f for rule, f in findings(post) if rule == "product-names" and f["line"] == 13)
        link = next(f for rule, f in findings(post) if rule == "link-text")
        self.assertTrue(loc.place(bold)["formatted"])
        self.assertTrue(loc.place(link)["formatted"])

    def test_utf16_offsets(self):
        self.assertEqual(anchor.u16("a😀b", 2), 3)


class Building(unittest.TestCase):
    def test_kinds(self):
        items, _ = items_for("findings")
        script = {(it["rule"], it["anchor"]["quote"]) for it in items if it["kind"] == "suggestion"}
        self.assertIn(("product-names", "Javascript"), script)
        self.assertIn(("hedging", "might potentially"), script)
        agent = [it for it in items if it["kind"] == "agent"]
        self.assertTrue(all(it["source"] and not it["anchor"]["formatted"] for it in agent))
        comments = {it.get("rule") for it in items if it["kind"] == "comment"}
        self.assertLessEqual({"link-text", "guide"}, comments)

    def test_one_task_per_paragraph(self):
        items, _ = items_for("findings")
        agent = [it for it in items if it["kind"] == "agent"]
        keys = [(it["anchor"]["block_id"], it["anchor"]["start"]) for it in agent]
        self.assertEqual(len(keys), len(set(keys)))
        last = next(it for it in agent if it["anchor"]["quote"].startswith("It could be argued"))
        self.assertEqual(last["scope"], "paragraph")
        self.assertEqual({f["rule"] for f in last["findings"]}, {"hedging", "corporate-speak", "emdash-density"})

    def test_formatted_paragraph_narrows_to_the_sentence(self):
        items, _ = items_for("findings")
        shift = next(it for it in items if it["kind"] == "agent" and "paradigm shift" in it["anchor"]["quote"])
        self.assertEqual(shift["scope"], "sentence")  # the list item starts in bold
        self.assertEqual(shift["anchor"]["quote"], "The final outcome was a paradigm shift.")
        self.assertEqual({f["rule"] for f in shift["findings"]}, {"hype", "redundant-pairs"})

    def test_formatted_replacement_becomes_a_comment(self):
        items, _ = items_for("findings")
        bold = [it for it in items if it["kind"] == "comment" and it["rule"] == "product-names"]
        self.assertEqual(len(bold), 1)
        self.assertIn('Try "GitHub" here', bold[0]["body"])

    def test_notes_are_plain_sentences(self):
        items, _ = items_for("findings")
        for it in items:
            if it["kind"] in ("comment", "suggestion"):
                body = it["body"]
                self.assertNotIn("lint ignore", body)
                self.assertNotIn("warning ·", body)
                self.assertNotIn("—", body)
                self.assertLess(len(body), 400, body)

    def test_rewrite_note_names_the_fixes_it_carries(self):
        import notes
        fixes = [{"rule": "product-names", "quote": "Javascript", "replacement": "JavaScript"},
                 {"rule": "product-names", "quote": "Typescript", "replacement": "TypeScript"},
                 {"rule": "doubled-words", "quote": "the the", "replacement": "the"}]
        note = notes.rewrite_note("Takes the position.", fixes)
        self.assertEqual(note, "Takes the position. It also spells JavaScript and TypeScript the way the brands do "
                               "and drops the repeated word.")

    def test_one_guide_note_and_no_post_wide_recap(self):
        items, _ = items_for("findings")
        guides = [it for it in items if it.get("rule") == "guide"]
        self.assertEqual(len(guides), 1)
        self.assertTrue(guides[0]["body"].startswith("How this review works"))
        self.assertFalse([it for it in items if it.get("rule") == "post"])

    def test_guide_note_avoids_rewritable_paragraphs(self):
        items, _ = items_for("rhythm-sample")
        post = next(it for it in items if it.get("rule") == "guide")
        tasks = {it["anchor"]["block_id"] for it in items if it["kind"] == "agent"}
        self.assertTrue(tasks)
        self.assertNotIn(post["anchor"]["block_id"], tasks)

    def test_every_finding_on_the_text_is_accounted_for(self):
        items, post = items_for("findings")
        text = json.dumps(items)
        for rule, f in findings(post):
            if f.get("col") is not None:
                self.assertIn(rule, text, rule)

    def test_post_wide_metric_becomes_a_goal_and_paragraph_findings(self):
        post, loc = load("rhythm-sample")
        items = build.build(lint.run(post, RULES, skip={"rooms"}), loc, RULES)
        goal = next(it for it in items if it["kind"] == "goal" and it["rule"] == "emdash-density")
        self.assertGreater(goal["target"], 0)
        dashes = [f for it in items if it["kind"] == "agent" for f in it["findings"] if f["rule"] == "emdash-density"]
        self.assertTrue(dashes and all(f["flagged"] == "—" for f in dashes))


class Verifying(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items, cls.post = items_for("findings")
        cls.checker = verify.Checker(cls.post, RULES)

    def task(self, text):
        return dict(next(it for it in self.items if it["kind"] == "agent" and it["anchor"]["quote"].startswith(text)))

    def test_good_rewrite_passes(self):
        t = self.task("The final outcome")
        t["replacement"] = "The outcome changed how we work."
        self.assertIsNone(self.checker.check_task(t))

    def test_rewrite_may_fix_product_names(self):
        t = self.task("In today's world")
        t["replacement"] = "Teams ship on GitHub every day."
        self.assertIsNone(self.checker.check_task(t))

    def test_rewrite_that_keeps_the_finding_fails(self):
        t = self.task("It's a revolutionary")
        t["replacement"] = "It's a revolutionary shift for teams."
        self.assertIn("doesn't clear", self.checker.check_task(t))

    def test_rewrite_that_changes_facts_fails(self):
        t = self.task("It's a revolutionary")
        t["replacement"] = "It changes 3 things for teams."
        self.assertIn("changes facts", self.checker.check_task(t))

    def test_rewrite_that_adds_a_finding_fails(self):
        t = self.task("The final outcome")
        t["replacement"] = "The outcome will move the needle."
        self.assertIn("adds findings", self.checker.check_task(t))


class Guards(unittest.TestCase):
    def test_punctuation_swap_is_rejected(self):
        old = "It learned insecure code as a common way to solve a problem — because it was."
        self.assertIn("punctuation swap", verify.swap_only(old, old.replace(" —", ",")))
        self.assertIsNone(verify.swap_only(old, "Insecure code was a common way to solve the problem, so that is "
                                                "what it learned."))

    def test_parentheses_and_colons_are_allowed_when_that_is_the_recipe(self):
        old = "Every engine — linter, scanner, checker — parses one grammar."
        new = "Every engine (linter, scanner, checker) parses one grammar."
        self.assertIsNone(verify.swap_only(old, new, "emdash-density/parenthesize-aside"))
        self.assertIn("punctuation swap", verify.swap_only(old, new, "emdash-density/split"))
        self.assertIn("punctuation swap", verify.swap_only(old, old.replace(" —", ","), "emdash-density/parenthesize-aside"))

    def test_reversed_frame_is_rejected(self):
        old = "What's changed isn't the catalog. It's the rate."
        self.assertIn("reversed frame", verify.frame_swap(old, "The rate changed, rather than the catalog.",
                                                         {"not-x-its-y"}))
        self.assertIsNone(verify.frame_swap(old, "The catalog hasn't changed, but the rate has.", {"not-x-its-y"}))
        self.assertIsNone(verify.frame_swap(old, "The rate changed, rather than the catalog.", {"hype"}))

    def test_recipes_come_from_the_guide(self):
        known = resolve.recipes()
        self.assertIn("fold-aside", known["emdash-density"])
        self.assertIn("lead-with-y", known["not-x-its-y"])
        task = {"findings": [{"rule": "emdash-density"}], "recipe": "emdash-density/comma"}
        self.assertIn("unknown recipe", resolve.recipe_problem(task, known))
        self.assertIsNone(resolve.recipe_problem(dict(task, recipe="emdash-density/split"), known))

    def test_post_needs_the_brief_and_a_current_coherence_pass(self):
        items, _ = items_for("findings")
        review = {"items": items, "brief": {}, "coherence": {}}
        self.assertIn("brief", gates.missing_brief(review))
        review["brief"] = dict.fromkeys(gates.BRIEF, "x")
        self.assertIsNone(gates.missing_brief(review))
        task = next(it for it in items if it["kind"] == "agent")
        task["replacement"] = "Rewritten."
        self.assertIn("preview", gates.missing_coherence(review))
        review["preview"] = gates.fingerprint(review)
        self.assertIn("coherence", gates.missing_coherence(review))
        review["coherence"] = dict.fromkeys(gates.COHERENCE, "ok")
        self.assertIsNone(gates.missing_coherence(review))
        task["replacement"] = "Rewritten again."  # a changed rewrite needs a new preview
        self.assertIn("preview", gates.missing_coherence(review))

    def test_kept_task_with_named_findings_becomes_a_comment(self):
        items, post = items_for("findings")
        task = next(it for it in items if it["kind"] == "agent" and it["anchor"]["quote"].startswith("It could be"))
        task["keep"] = "the writer's strongest line"
        _, comments, retry = resolve.resolve_agent_items({"items": [task]}, verify.Checker(post, RULES))
        self.assertEqual(retry, {})
        self.assertIn("I left this one as it is", comments[0]["body"])


class Comparing(unittest.TestCase):
    def test_comparison_marks_each_rule(self):
        import compare
        before = {"ai_likeness": 39, "metrics": {"emdash_per_1000_words": 15.5}, "rooms_mix": None,
                  "counts": {"emdash-density": 1, "not-x-its-y": 5, "we-voice": 1, "hype": 0, "headings": 0}}
        after = {"ai_likeness": 17, "metrics": {"emdash_per_1000_words": 4.7}, "rooms_mix": None,
                 "counts": {"emdash-density": 0, "not-x-its-y": 2, "we-voice": 1, "hype": 1, "headings": 0}}
        text = "\n".join(compare.lines(before, after))
        for rule, mark in (("emdash-density", "fixed"), ("not-x-its-y", "better"), ("we-voice", "open"),
                           ("hype", "new")):
            self.assertRegex(text, rf"{rule}.*{mark}")
        self.assertNotIn("headings", text)

    def test_new_round_never_overwrites_a_review(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            self.assertEqual(push.next_review(folder).name, "review.json")
            (folder / "review.json").write_text("{}")
            self.assertEqual(push.next_review(folder).name, "review-2.json")


class Folding(unittest.TestCase):
    def test_tasks_list_the_script_fixes_inside_them(self):
        items, _ = items_for("findings")
        last = next(it for it in items if it["kind"] == "agent" and it["anchor"]["quote"].startswith("It could be"))
        self.assertIn({"quote": "Github", "replacement": "GitHub", "rule": "product-names"}, last["script_fixes"])

    def test_rewrite_must_carry_the_script_fixes(self):
        task = {"replacement": "We use Github daily.", "script_fixes": [
            {"quote": "Github", "replacement": "GitHub", "rule": "product-names"}]}
        self.assertIn("script fixes", resolve.script_fix_problem(task))
        task["replacement"] = "We use GitHub daily."
        self.assertIsNone(resolve.script_fix_problem(task))

    def test_carried_script_suggestions_are_not_posted_separately(self):
        items, _ = items_for("findings")
        task = next(it for it in items if it["kind"] == "agent" and it["script_fixes"])
        carried = resolve.folded({"items": items}, [task])
        inside = [i for i, it in enumerate(items) if it["kind"] == "suggestion"
                  and build.overlaps(it["anchor"], task["anchor"])]
        self.assertEqual(carried, set(inside))
        self.assertTrue(inside)


class Title(unittest.TestCase):
    def test_title_round_trips_through_the_document(self):
        import title
        post = (FIXTURES / "findings.mdx").read_text()
        shown = title.with_title(post)
        self.assertIn("\n# Fixture post\n", shown)
        back = title.restore_title(shown.replace("# Fixture post", "# Edited in Quarry"))
        self.assertIn("title: Edited in Quarry\n", back)
        self.assertEqual(title.restore_title(shown), post)  # untouched title: the file comes back as written
        colon = title.restore_title(shown.replace("# Fixture post", "# Linting: a primer"))
        self.assertIn('title: "Linting: a primer"', colon)
        self.assertNotIn("# Edited in Quarry", back)
        self.assertEqual(title.restore_title(post), post)  # no heading on top: unchanged


class Saving(unittest.TestCase):
    def test_only_pr_posts_can_be_saved(self):
        self.assertEqual(save.pr_number({"site_ref": "refs/remotes/origin/pr/49"}), 49)
        self.assertIsNone(save.pr_number({"site_ref": None}))
        self.assertIsNone(save.pr_number({"site_ref": "origin/main"}))

    def test_refuses_a_pr_that_moved_or_is_closed(self):
        from unittest import mock
        moved = {"state": "OPEN", "isCrossRepository": False, "headRefOid": "new", "headRefName": "b", "url": "u"}
        with mock.patch.object(save, "pr_info", return_value=moved):
            with self.assertRaisesRegex(save.SaveError, "new commits"):
                save.check_pr(49, {"pr_head": "old"})
        with mock.patch.object(save, "pr_info", return_value=dict(moved, state="MERGED", headRefOid="old")):
            with self.assertRaisesRegex(save.SaveError, "merged"):
                save.check_pr(49, {"pr_head": "old"})

    def test_commit_message_never_holds_the_quarry_link(self):
        msg = save.message("post.md", ["  AI-likeness  52 -> 3"])
        self.assertNotRegex(msg, r"https?://")
        self.assertIn("Apply Docu Lint review of post.md", msg)


class Light(unittest.TestCase):
    def test_light_review_leads_with_what_to_expect(self):
        import notes
        self.assertTrue(notes.guide_note(light=True).startswith("Not much to do here"))
        self.assertIn("Here's one small, optional tweak.", notes.guide_note(light=True, tweaks=1))
        self.assertIn("Here are a few small, optional tweaks.", notes.guide_note(light=True, tweaks=3))
        self.assertTrue(notes.guide_note().startswith("How this review works"))
        nothing = notes.guide_note(light=True, nothing=True, has_pr=False)
        self.assertIn("nothing to change", nothing)
        for absent in ("small tweaks", "accept or reject", "PR"):
            self.assertNotIn(absent, nothing)
        self.assertIn("offers to save it to the PR", notes.guide_note(has_pr=True))
        self.assertIn("say next", notes.guide_note())
        self.assertNotIn("PR", notes.guide_note(has_pr=False))

    def test_heavily_flagged_post_is_not_light(self):
        post, _ = load("findings")
        self.assertFalse(build.is_light(lint.run(post, RULES, skip={"rooms"}), RULES))

    def test_counts_and_format_findings_dont_make_a_post_heavy(self):
        post, _ = load("rhythm-sample")  # rhythm counts, frontmatter, picture only
        self.assertTrue(build.is_light(lint.run(post, RULES, skip={"rooms"}), RULES))


class Hints(unittest.TestCase):
    def test_goals_are_advice_not_problems(self):
        post, _ = load("rhythm-sample")
        checker = verify.Checker(post, RULES)
        goal = {"rule": "emdash-density", "metric": "emdash_per_1000_words", "limit": ("max", 5), "goal": "g"}
        problems, advice = checker.check_together([], set(), [goal])
        self.assertEqual(problems, [])
        self.assertIn("emdash-density", advice[0])

    def test_hints_flag_barely_changed_rewrites_and_count_talk(self):
        old = "The agent only edits files. It cannot commit, push, call GitHub or add secrets."
        item = {"replacement": "The agent only edits files, and it cannot commit, push, call GitHub or add secrets.",
                "reason": "Gets the short sentences under 15%."}
        hints = verify.hints(item, old)
        self.assertTrue(any("barely changes" in h for h in hints))
        self.assertTrue(any("cites a count" in h for h in hints))
        self.assertEqual(verify.hints({"replacement": "Something else entirely, written fresh.",
                                       "reason": "Reads more directly."}, old), [])

    def test_full_review_made_mostly_of_near_copies_is_held(self):
        old = "The agent only edits files — it cannot commit, push, call GitHub or add secrets."
        copy = (old, old.replace(" — it", " (it").replace("secrets.", "secrets)."))
        fresh = (old, "Editing files is all the agent does; commits, pushes, GitHub calls and secrets are off limits.")
        self.assertIn("2 of 3", verify.mostly_cosmetic([copy, copy, fresh]))
        self.assertIsNone(verify.mostly_cosmetic([copy, fresh, fresh]))
        self.assertIsNone(verify.mostly_cosmetic([copy, copy, fresh], light=True))
        self.assertIsNone(verify.mostly_cosmetic([copy, copy]))


class Narrowing(unittest.TestCase):
    def anchor(self, text, start=0):
        full = "Intro. " * bool(start) + text
        s = len(full) - len(text)
        return {"text": full, "quote": text, "py": [s, len(full)], "start": s, "end": len(full), "block_id": "b"}

    def test_small_tweak_becomes_a_small_redline(self):
        import narrow
        a = self.anchor("Something goes wrong. You fix the path, push, and wait again.", start=1)
        t, r = narrow.narrowed(a, "Something goes wrong. You fix it, push, and wait again.")
        self.assertEqual((t["quote"], r), ("the path", "it"))
        self.assertEqual(t["text"][t["py"][0]:t["py"][1]], "the path")

    def test_big_rewrite_keeps_the_paragraph(self):
        import narrow
        a = self.anchor("Something goes wrong. You fix the path, push, and wait again.")
        t, _ = narrow.narrowed(a, "Coverage setup used to take an afternoon of guessing.")
        self.assertEqual(t, a)

    def test_light_tweaks_are_marked_optional(self):
        import notes
        self.assertTrue(notes.rewrite_note("Matches what went wrong.", [], light=True)
                        .startswith("A small, optional tweak: matches"))


class Scope(unittest.TestCase):
    def task(self, findings):
        text = ("If you set up coverage, you remember the loop. Something goes wrong in your authorization. "
                "You fix the path, push, and wait again. Maybe you get it done in an afternoon.")
        return {"anchor": {"quote": text}, "findings": findings}

    def test_edit_that_fixes_no_finding_is_rejected(self):
        t = self.task([{"rule": "short-sentences", "flagged": "You fix the path, push, and wait again."}])
        t["replacement"] = t["anchor"]["quote"].replace("You fix the path", "You fix it")
        self.assertIn("doesn't fix any flagged spot", scope.problem(t))

    def test_merging_the_flagged_sentence_passes(self):
        t = self.task([{"rule": "short-sentences", "flagged": "You fix the path, push, and wait again."}])
        t["replacement"] = t["anchor"]["quote"].replace("authorization. You fix", "authorization, so you fix")
        self.assertIsNone(scope.problem(t))

    def test_edit_away_from_the_findings_is_rejected(self):
        t = self.task([{"rule": "short-sentences", "flagged": "You fix the path, push, and wait again."}])
        t["replacement"] = (t["anchor"]["quote"].replace("authorization. You fix", "authorization, so you fix")
                            .replace("you remember the loop", "you know the loop"))  # two sentences away
        self.assertIn("didn't flag", scope.problem(t))


class Next(unittest.TestCase):
    def test_waiting_lists_comments_whose_last_word_is_the_writers(self):
        rev = {"comments": [
            {"status": "open", "by": "Writer", "body": "Keep this line", "replies": []},
            {"status": "open", "by": "Docu Lint", "body": "Link text...", "replies": [{"by": "Writer", "body": "ok?"}]},
            {"status": "open", "by": "Writer", "body": "Shorter?", "replies": [{"by": "Claude", "body": "Done"}]},
            {"status": "resolved", "by": "Writer", "body": "old", "replies": []}]}
        self.assertEqual([c["body"] for c in docstate.waiting(rev)], ["Keep this line", "Link text..."])


class Posting(unittest.TestCase):
    def test_client_refuses_edits(self):
        doc = client.Doc("http://127.0.0.1:1", "0")
        for op in ("replace_block_content", "delete_block", "suggestion.accept", "insert_markdown"):
            with self.assertRaises(client.QuarryError):
                doc.add([{"op": op}], "clock", "Docu Lint")

    def test_doc_url_parsing(self):
        self.assertEqual(client.parse_doc_url("https://quarry.example.com/tmp/0dbb4bff"),
                         ("https://quarry.example.com", "0dbb4bff"))
        with self.assertRaises(client.QuarryError):
            client.parse_doc_url("https://example.com/doc")

    def test_agent_work_skips_text_with_an_open_suggestion(self):
        items, _ = items_for("findings")
        a = next(it for it in items if it["kind"] == "agent")["anchor"]
        open_review = {"suggestions": [{"anchor": {"blockId": a["block_id"], "startOffset": a["start"],
                                                   "endOffset": a["start"] + 1}}]}
        kept = push.pending(items, open_review)
        self.assertNotIn(a, [it["anchor"] for it in kept if it["kind"] == "agent"])
        self.assertEqual(len(kept), len(items) - 1)

    def test_only_comments_and_suggestions_are_built(self):
        items, _ = items_for("findings")
        for it in items:
            if it["kind"] in ("suggestion", "comment"):
                self.assertTrue(all(op["op"] in client.ALLOWED_OPS for op in push.ops_for(it)))


if __name__ == "__main__":
    unittest.main()
