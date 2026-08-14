"""The snapshot loader, including the checks that are dormant while the snapshot is intact."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest

from playbook.evidence import Evidence, EvidenceError, load

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def copy_evidence(destination: str) -> str:
    source = os.path.join(ROOT, "data", "evidence")
    shutil.copytree(source, destination)
    return destination


class TestLoading(unittest.TestCase):
    def test_the_committed_snapshot_loads(self):
        evidence = load()
        self.assertGreater(len(evidence.runs), 0)
        self.assertEqual(sorted(evidence.manifest["files"]),
                         ["AGENTS.md", "RESULTS.md", "STATE.md", "THROUGHPUT.md", "runs.jsonl"])

    def test_an_edited_snapshot_is_refused(self):
        """The digest guard. Dormant while nothing has been edited, which is why it needs this."""
        with tempfile.TemporaryDirectory() as tmp:
            directory = copy_evidence(os.path.join(tmp, "evidence"))
            path = os.path.join(directory, "THROUGHPUT.md")
            with open(path, "a", encoding="utf-8") as handle:
                handle.write("\nan edit nobody recorded\n")
            with self.assertRaises(EvidenceError):
                Evidence(directory)

    def test_a_missing_file_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = copy_evidence(os.path.join(tmp, "evidence"))
            os.remove(os.path.join(directory, "RESULTS.md"))
            with self.assertRaises(EvidenceError):
                Evidence(directory)

    def test_an_empty_run_log_is_refused(self):
        """Every number downstream would be vacuous, and a vacuous number reads like a real one."""
        with tempfile.TemporaryDirectory() as tmp:
            directory = copy_evidence(os.path.join(tmp, "evidence"))
            with open(os.path.join(directory, "manifest.json"), encoding="utf-8") as handle:
                manifest = json.load(handle)
            with open(os.path.join(directory, "runs.jsonl"), "w", encoding="utf-8") as handle:
                handle.write("")
            manifest["files"]["runs.jsonl"]["sha256"] = (
                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
            with open(os.path.join(directory, "manifest.json"), "w", encoding="utf-8") as handle:
                json.dump(manifest, handle)
            with self.assertRaises(EvidenceError):
                Evidence(directory)


class TestReading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = load()

    def test_runs_carry_both_outcomes(self):
        codes = {run.exit_code for run in self.evidence.runs}
        self.assertIn(0, codes)
        self.assertTrue(any(code != 0 for code in codes),
                        "a log with no failures cannot show that failures are recorded")
        for run in self.evidence.runs:
            self.assertEqual(run.passed, run.exit_code == 0)

    def test_runs_are_grouped_oldest_first(self):
        for slug, runs in self.evidence.by_slug().items():
            stamps = [run.ts for run in runs]
            self.assertEqual(stamps, sorted(stamps), f"{slug} is out of order")
            self.assertTrue(all(run.slug == slug for run in runs))

    def test_a_section_stops_at_the_next_heading(self):
        section = self.evidence.section("AGENTS.md", "Definition of done")
        self.assertIn("The verify command exits 0", section)
        self.assertNotIn("Verification protocol", section)
        self.assertNotIn("Model routing", section)

    def test_an_absent_section_raises(self):
        with self.assertRaises(EvidenceError):
            self.evidence.section("AGENTS.md", "A heading nobody wrote")

    def test_tables_parse_with_their_headers(self):
        tables = self.evidence.tables("THROUGHPUT.md")
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0].header, ("Effort", "Count", "Rough agent-hours each"))
        self.assertEqual(len(tables[0].rows), 4)
        self.assertTrue(all(len(row) == 3 for row in tables[0].rows))

    def test_a_state_note_is_found_by_slug(self):
        note = self.evidence.state_note("breakeven")
        self.assertIn("break-even", note)
        with self.assertRaises(EvidenceError):
            self.evidence.state_note("a-project-that-never-existed")

    def test_bold_leads_are_found(self):
        leads = self.evidence.bold_leads("AGENTS.md", "Known traps")
        self.assertGreater(len(leads), 5)
        self.assertTrue(all(lead.strip() for lead in leads))

    def test_nothing_private_survived_ingest(self):
        """Home paths and email addresses are rewritten on capture. Written out again here."""
        import re

        home = re.compile(r"/home/[a-z][a-z0-9_-]*/")
        email = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
        for name in self.evidence.manifest["files"]:
            text = self.evidence.doc(name)
            self.assertIsNone(home.search(text), f"{name} carries a home path")
            self.assertIsNone(email.search(text), f"{name} carries an email address")


if __name__ == "__main__":
    unittest.main()
