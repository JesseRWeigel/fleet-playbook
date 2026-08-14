"""Token substitution, the no-hand-typed-numbers rule, reflow, and the markdown subset."""

from __future__ import annotations

import os
import tempfile
import unittest

from playbook.claims import names
from playbook.evidence import load
from playbook.render import (RenderError, check_prose, load_chapters, reflow, substitute,
                             to_html, unused_claims)


class TestSubstitution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = load()

    def test_a_token_becomes_its_value(self):
        text, used = substitute("runs: {{runs_total}}", self.evidence, "sample")
        self.assertNotIn("{{", text)
        self.assertEqual(used, {"runs_total"})
        self.assertRegex(text, r"runs: [\d,]+")

    def test_an_unknown_token_is_a_failure(self):
        """Dormant while every token is real, so nothing else would ever exercise it."""
        with self.assertRaises(RenderError):
            substitute("{{a_claim_nobody_wrote}}", self.evidence, "sample")

    def test_repeated_tokens_are_counted_once(self):
        _, used = substitute("{{runs_total}} and {{runs_total}}", self.evidence, "sample")
        self.assertEqual(used, {"runs_total"})


class TestProseRule(unittest.TestCase):
    def test_clean_prose_is_accepted(self):
        check_prose("The log holds {{runs_total}} runs, and none were typed in.", "sample")

    def test_a_hand_typed_number_is_rejected(self):
        with self.assertRaises(RenderError) as raised:
            check_prose("The log holds 255 runs.", "sample")
        self.assertIn("by hand", str(raised.exception))

    def test_a_number_inside_a_fence_is_allowed(self):
        check_prose("before\n```\nlogrun.py --exit 0\n```\nafter", "sample")

    def test_a_number_after_a_closed_fence_is_still_rejected(self):
        with self.assertRaises(RenderError):
            check_prose("```\nfine 1\n```\nnot fine 2", "sample")

    def test_the_failure_names_the_line(self):
        with self.assertRaises(RenderError) as raised:
            check_prose("clean line\nanother clean line\n7 runs", "sample")
        self.assertIn("line 3", str(raised.exception))


class TestChapters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = load()

    def test_the_real_chapters_load(self):
        chapters = load_chapters(self.evidence)
        self.assertGreater(len(chapters), 4)
        for chapter in chapters:
            self.assertTrue(chapter.title)
            self.assertTrue(chapter.summary)
            self.assertNotIn("{{", chapter.body)
            self.assertGreater(len(chapter.used), 0, f"{chapter.slug} cites no evidence")

    def test_a_chapter_without_a_heading_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "01-broken.md"), "w", encoding="utf-8") as handle:
                handle.write("no heading here\n")
            with self.assertRaises(RenderError):
                load_chapters(self.evidence, tmp)

    def test_an_empty_chapter_directory_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RenderError):
                load_chapters(self.evidence, tmp)

    def test_uncited_claims_are_reported(self):
        """The dead-claim guard, exercised against a corpus that cites nothing."""
        self.assertEqual(unused_claims(self.evidence, [], set()), sorted(names()))


class TestReflow(unittest.TestCase):
    def test_prose_is_rewrapped_within_the_width(self):
        source = "one two three four five six seven eight nine ten eleven twelve thirteen"
        wrapped = reflow(source, width=20)
        self.assertGreater(len(wrapped.splitlines()), 2)
        for line in wrapped.splitlines():
            self.assertLessEqual(len(line), 26)

    def test_fenced_blocks_and_tables_are_left_alone(self):
        source = "```\na very long command line that must not be rewrapped at all ever\n```\n" \
                 "| a very long table row that must not be rewrapped either | second cell |"
        self.assertEqual(reflow(source, width=20), source)

    def test_list_items_keep_their_own_lines(self):
        source = "- first item\n- second item"
        self.assertEqual(reflow(source, width=20), source)


class TestMarkdown(unittest.TestCase):
    def test_headings_lists_tables_and_code(self):
        html = to_html("## Title\n\n- one\n- two\n\n| a | b |\n|---|---|\n| c | d |\n\n```\nx=1\n```")
        self.assertIn("<h2>Title</h2>", html)
        self.assertIn("<li>one</li>", html)
        self.assertIn("<th>a</th>", html)
        self.assertIn("<td>d</td>", html)
        self.assertIn("<pre><code>x=1</code></pre>", html)

    def test_inline_marks(self):
        html = to_html("a **bold** word, `code`, and a [link](https://example.test).")
        self.assertIn("<strong>bold</strong>", html)
        self.assertIn("<code>code</code>", html)
        self.assertIn('<a href="https://example.test">link</a>', html)

    def test_angle_brackets_are_escaped(self):
        html = to_html("a <script>alert(1)</script> in prose")
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_wide_content_gets_its_own_scroll_container(self):
        html = to_html("| a | b |\n|---|---|\n| c | d |")
        self.assertIn('<div class="scroll">', html)


if __name__ == "__main__":
    unittest.main()
