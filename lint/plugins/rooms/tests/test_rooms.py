"""Tests for the Rooms plugin.

Run from the docu-lint repository root:
  python3 -m unittest discover -s lint/plugins/rooms/tests -v

Tests use local fixtures.
"""
import json
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PLUGIN = TESTS.parent
LINT = PLUGIN.parents[1]
sys.path.insert(0, str(PLUGIN))
sys.path.insert(0, str(LINT))
import rooms  # noqa: E402

FIXTURES = TESTS / "fixtures"


def analyze(path):
    path = Path(path)
    return rooms.analyze(path.read_text().split("\n"), path.stem)


class Settings(unittest.TestCase):
    def test_optional_brand_and_literal_matches(self):
        cfg = rooms.load_settings(product="", domain="")
        self.assertIsNone(cfg["product_rx"].search("Acme and other products"))
        custom = rooms.load_settings(product="A.B", domain="demo.test")
        self.assertIsNotNone(custom["product_rx"].search("Meet A.B today"))
        self.assertIsNone(custom["product_rx"].search("Meet AxB today"))
        self.assertEqual(rooms.load_settings()["product"], "Acme")

    def test_external_links(self):
        from rooms_score import external
        self.assertFalse(external("https://docs.demo.test/start", "demo.test"))
        self.assertTrue(external("https://other.test/demo.test", "demo.test"))
        self.assertTrue(external("https://demo.test", ""))


class Fixtures(unittest.TestCase):
    def test_each_room_is_recognized(self):
        for name, room in [("room1-shift", 1), ("room2-stakes", 2), ("room3-feature", 3)]:
            r = analyze(FIXTURES / f"{name}.md")
            self.assertEqual(r["details"]["lead"], room, name)
            self.assertEqual(r["level"], "focused", name)

    def test_mixed_post_gets_a_split_suggestion(self):
        r = analyze(FIXTURES / "mixed.md")
        self.assertEqual(r["level"], "mixed")
        self.assertIn("could be 3 separate posts", r["suggestions"][0]["text"])

    def test_few_signals_is_not_enough_to_tell(self):
        r = analyze(FIXTURES / "sparse.md")
        self.assertEqual(r["level"], "not-enough")
        self.assertEqual(r["suggestions"], [])

    def test_product_before_shift_gets_an_order_suggestion(self):
        r = analyze(FIXTURES / "product-first.md")
        self.assertTrue(any("Readers follow the Rooms in order" in x["text"] for x in r["suggestions"]))
        self.assertFalse(any("in order" in x["text"] for x in analyze(FIXTURES / "room1-shift.md")["suggestions"]))

    def test_short_posts_are_not_judged(self):
        r = analyze(FIXTURES / "sparse.md")
        self.assertIn("Too short to judge", r["summary"])

    def test_mix_adds_up_to_100(self):
        for f in FIXTURES.glob("*.md"):
            mix = analyze(f)["details"]["mix"]
            if any(mix.values()):
                self.assertEqual(sum(mix.values()), 100, f.name)

    def test_same_file_same_result(self):
        for f in FIXTURES.glob("*.md"):
            self.assertEqual(json.dumps(analyze(f), sort_keys=True),
                             json.dumps(analyze(f), sort_keys=True), f.name)

    def test_suggests_missing_cta(self):
        r = analyze(FIXTURES / "room3-feature.md")
        texts = " ".join(s["text"] for s in r["suggestions"])
        self.assertIn("utm_content=room3-feature", texts)
        self.assertTrue(r["minor"])

    def test_levels_follow_share_gap_and_coverage(self):
        lv = rooms.load_settings()["levels"]
        cases = [
            ({1: 90, 2: 5, 3: 5}, 80, "focused"),
            ({1: 75, 2: 20, 3: 5}, 80, "mostly"),
            ({1: 60, 2: 30, 3: 10}, 80, "leaning"),
            ({1: 55, 2: 42, 3: 3}, 80, "mixed"),    # within the gap: drops a level
            ({1: 40, 2: 35, 3: 25}, 80, "mixed"),
            ({1: 90, 2: 5, 3: 5}, 20, "not-enough"),
        ]
        for mix, coverage, expected in cases:
            self.assertEqual(rooms.level_of(mix, coverage, lv)[0], expected, mix)


if __name__ == "__main__":
    unittest.main()
