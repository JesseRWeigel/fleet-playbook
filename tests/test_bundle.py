"""The downloadable bundle: what is in it, and whether two builds agree byte for byte."""

from __future__ import annotations

import csv
import io
import os
import tempfile
import unittest
import zipfile

from playbook import bundle
from playbook.claims import names
from playbook.evidence import load
from playbook.render import load_chapters


class TestBundle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = load()
        cls.items = bundle.entries(cls.evidence)
        cls.paths = [entry.path for entry in cls.items]

    def test_entries_are_sorted(self):
        self.assertEqual(self.paths, sorted(self.paths))

    def test_the_evidence_travels_with_the_playbook(self):
        for name in self.evidence.manifest["files"]:
            self.assertIn(f"evidence/{name}", self.paths)
        self.assertIn("evidence/manifest.json", self.paths)

    def test_every_chapter_is_present_and_resolved(self):
        chapters = load_chapters(self.evidence)
        for chapter in chapters:
            path = f"chapters/{chapter.slug}.md"
            self.assertIn(path, self.paths)
            text = next(entry.text for entry in self.items if entry.path == path)
            self.assertNotIn("{{", text)
            self.assertTrue(text.startswith("# "))

    def test_the_index_links_every_chapter(self):
        index = next(entry.text for entry in self.items if entry.path == "README.md")
        for chapter in load_chapters(self.evidence):
            self.assertIn(f"chapters/{chapter.slug}.md", index)

    def test_the_claim_table_has_one_row_per_claim(self):
        text = next(entry.text for entry in self.items if entry.path == "claims.csv")
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], ["claim", "value", "source", "method"])
        self.assertEqual(len(rows) - 1, len(names()))
        for row in rows[1:]:
            self.assertEqual(len(row), 4)
            self.assertTrue(all(cell.strip() for cell in row))

    def test_two_builds_agree_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            first, _ = bundle.write(self.evidence, one)
            second, _ = bundle.write(self.evidence, two)
            self.assertEqual(bundle.archive_digest(first), bundle.archive_digest(second))

    def test_the_archive_holds_what_the_tree_holds(self):
        with tempfile.TemporaryDirectory() as out:
            archive, items = bundle.write(self.evidence, out)
            with zipfile.ZipFile(archive) as zf:
                inside = sorted(name for name in zf.namelist())
                self.assertEqual(inside, sorted(f"{bundle.NAME}/{e.path}" for e in items))
                for entry in items:
                    stored = zf.read(f"{bundle.NAME}/{entry.path}").decode("utf-8")
                    self.assertEqual(stored, entry.text)
            for entry in items:
                on_disk = os.path.join(out, bundle.NAME, entry.path)
                self.assertTrue(os.path.exists(on_disk), entry.path)

    def test_archive_timestamps_come_from_the_snapshot(self):
        with tempfile.TemporaryDirectory() as out:
            archive, _ = bundle.write(self.evidence, out)
            captured = self.evidence.captured()
            with zipfile.ZipFile(archive) as zf:
                for info in zf.infolist():
                    self.assertEqual(info.date_time[:3],
                                     (int(captured[0:4]), int(captured[5:7]), int(captured[8:10])))


if __name__ == "__main__":
    unittest.main()
