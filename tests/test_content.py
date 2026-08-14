"""The content itself: every claim cited, no hand-typed numbers, and the house style."""

from __future__ import annotations

import os
import re
import unittest

from playbook.claims import names
from playbook.evidence import load
from playbook.render import check_prose, load_chapters, substitute, unused_claims

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")


def content_files() -> list[str]:
    found = [os.path.join(CONTENT, "site.md")]
    chapters = os.path.join(CONTENT, "chapters")
    found += [os.path.join(chapters, name) for name in sorted(os.listdir(chapters))
              if name.endswith(".md")]
    return found


class TestContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = load()
        cls.chapters = load_chapters(cls.evidence)

    def test_no_content_file_writes_a_number_by_hand(self):
        for path in content_files():
            with open(path, encoding="utf-8") as handle:
                check_prose(handle.read(), os.path.basename(path))

    def test_every_claim_is_cited_somewhere(self):
        with open(os.path.join(CONTENT, "site.md"), encoding="utf-8") as handle:
            site = substitute(handle.read(), self.evidence, "site.md")[1]
        self.assertEqual(unused_claims(self.evidence, self.chapters, site), [])

    def test_citations_cover_most_of_the_registry(self):
        cited = set()
        for chapter in self.chapters:
            cited |= chapter.used
        self.assertGreaterEqual(len(cited), len(names()) - 8)

    def test_chapters_are_ordered_and_named(self):
        slugs = [chapter.slug for chapter in self.chapters]
        self.assertEqual(slugs, sorted(slugs))
        for slug in slugs:
            self.assertRegex(slug, r"^\d\d-[a-z-]+$")

    def test_no_em_dash_and_no_stray_placeholder(self):
        for path in content_files():
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            self.assertNotIn("—", text, f"{path} contains an em dash")
            self.assertNotIn("TODO", text, f"{path} still carries a scaffold marker")

    def test_every_chapter_ends_with_something_actionable(self):
        for chapter in self.chapters[1:]:
            self.assertIn("## What to copy", chapter.body,
                          f"{chapter.slug} states findings and asks nothing of the reader")

    def test_the_published_page_exists_and_shows_real_values(self):
        path = os.path.join(ROOT, "docs", "index.html")
        self.assertTrue(os.path.exists(path), "docs/index.html has never been built")
        with open(path, encoding="utf-8") as handle:
            page = handle.read()
        self.assertNotIn("{{", page)
        self.assertIn("fleet-playbook", page)
        for name in ("runs_total", "first_attempt_rate", "api_ledger"):
            self.assertIn(name, page, "the claim table is missing from the page")
        numbers = re.findall(r"\b\d[\d,]*\b", page)
        self.assertGreater(len(numbers), 40, "a page with no numbers on it proves nothing")


if __name__ == "__main__":
    unittest.main()
