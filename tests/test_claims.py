"""Each claim is recomputed here by a short, obvious route and compared to what it printed.

These are unit tests and not the independent check. They import the package on purpose, so a
mistake shared between a claim and its test survives them. `scripts/check_independent.py` is the
one that shares no code.
"""

from __future__ import annotations

import re
import statistics
import unittest
from datetime import date

from playbook.claims import names, resolve, resolve_all
from playbook.evidence import load


def number(text: str) -> float:
    match = re.search(r"-?[\d,.]+", text)
    if not match:
        raise AssertionError(f"no number in {text!r}")
    return float(match.group(0).replace(",", ""))


class TestClaims(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = load()
        cls.claims = resolve_all(cls.evidence)
        cls.runs = cls.evidence.runs
        cls.grouped = cls.evidence.by_slug()

    def value(self, name: str) -> str:
        return self.claims[name].value

    # ------------------------------------------------------------- shape

    def test_every_claim_is_populated(self):
        self.assertGreater(len(names()), 30)
        for name, claim in self.claims.items():
            self.assertTrue(claim.value.strip(), f"{name} rendered empty")
            self.assertTrue(claim.method.strip(), f"{name} has no derivation")
            self.assertTrue(claim.source.strip(), f"{name} names no source")
            self.assertNotIn("{{", claim.value, f"{name} carries an unresolved token")

    def test_every_source_is_a_file_in_the_snapshot(self):
        known = set(self.evidence.manifest["files"]) | {"manifest.json"}
        for name, claim in self.claims.items():
            cited = {part.strip() for part in claim.source.split(" and ")}
            self.assertTrue(cited <= known, f"{name} cites {cited - known}")

    def test_a_missing_claim_raises(self):
        with self.assertRaises(Exception):
            resolve(self.evidence, "a_claim_nobody_wrote")

    # ------------------------------------------------------------- the run log

    def test_totals_reconcile(self):
        self.assertEqual(number(self.value("runs_total")), len(self.runs))
        self.assertEqual(
            number(self.value("runs_passed")) + number(self.value("runs_failed")),
            number(self.value("runs_total")))

    def test_pass_rate_is_over_runs_not_projects(self):
        passing = sum(1 for run in self.runs if run.exit_code == 0)
        self.assertEqual(self.value("run_pass_rate"), f"{100 * passing / len(self.runs):.1f}%")

    def test_first_attempt_rate_reads_the_earliest_run(self):
        earliest = {slug: min(runs, key=lambda run: run.ts) for slug, runs in self.grouped.items()}
        good = sum(1 for run in earliest.values() if run.passed)
        self.assertEqual(self.value("first_attempt_rate"),
                         f"{100 * good / len(earliest):.1f}%")

    def test_regressed_projects_are_pass_then_fail(self):
        expected = 0
        for runs in self.grouped.values():
            outcomes = [run.passed for run in runs]
            if any(outcomes[i] and not outcomes[i + 1] for i in range(len(outcomes) - 1)):
                expected += 1
        self.assertEqual(number(self.value("projects_regressed")), expected)
        self.assertGreater(expected, 0, "the corpus must contain the case this claim is about")

    def test_recovered_projects_start_failing_and_end_passing(self):
        expected = sum(1 for runs in self.grouped.values()
                       if not runs[0].passed and runs[-1].passed)
        self.assertEqual(number(self.value("projects_recovered")), expected)

    def test_ending_failed_names_match_the_count(self):
        listed = [name for name in self.value("project_ending_failed_names").split(", ") if name]
        self.assertEqual(len(listed), number(self.value("projects_ending_failed")))
        for slug in listed:
            self.assertFalse(self.grouped[slug][-1].passed)

    def test_median_is_the_median(self):
        expected = statistics.median(run.seconds for run in self.runs)
        self.assertEqual(self.value("verify_median"), f"{expected:g} s")
        self.assertNotEqual(self.value("verify_median"), self.value("verify_p90"))

    def test_percentile_and_slowest_are_ordered(self):
        self.assertLessEqual(number(self.value("verify_median")), number(self.value("verify_p90")))
        self.assertLessEqual(number(self.value("verify_p90")),
                             number(self.value("verify_slowest")))

    def test_span_is_inclusive_of_both_ends(self):
        days = sorted({run.day for run in self.runs})
        expected = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days + 1
        self.assertEqual(number(self.value("span_days")), expected)
        self.assertLessEqual(number(self.value("active_days")), expected)

    def test_busiest_day_is_a_day_in_the_log(self):
        day = self.value("busiest_day").split(" ")[0]
        self.assertIn(day, {run.day for run in self.runs})
        count = max(sum(1 for run in self.runs if run.day == d)
                    for d in {run.day for run in self.runs})
        self.assertEqual(number(self.value("busiest_day").split("(")[1]), count)

    def test_rerun_table_covers_every_project(self):
        rows = [row for row in self.value("rerun_table").splitlines() if row.startswith("| ")][1:]
        total = 0
        for row in rows:
            cells = [cell.strip() for cell in row.strip("|").split("|")]
            total += int(cells[1].replace(",", ""))
        self.assertEqual(total, len(self.grouped))

    # ------------------------------------------------------------- formatting

    def test_thousands_are_grouped(self):
        self.assertIn(",", self.value("catalog_total"))

    def test_percentages_carry_one_decimal(self):
        for name in ("run_pass_rate", "first_attempt_rate", "catalog_done_rate"):
            self.assertRegex(self.value(name), r"^\d+\.\d%$")

    # ------------------------------------------------------------- the other documents

    def test_effort_bounds_are_ordered_and_derived(self):
        floor = number(self.value("agent_hours_floor"))
        ceiling = number(self.value("agent_hours_ceiling"))
        self.assertLess(floor, ceiling)
        table = self.evidence.tables("THROUGHPUT.md")[0]
        self.assertEqual(number(self.value("catalog_total")),
                         sum(int(row[1]) for row in table.rows))

    def test_days_at_the_cap_follow_from_the_hours(self):
        floor = number(self.value("agent_hours_floor"))
        cap = number(self.value("concurrency_cap"))
        self.assertEqual(self.value("floor_days_at_cap"), f"{floor / cap / 24:.0f} days")

    def test_hardening_counts_come_from_the_right_table(self):
        table = next(t for t in self.evidence.tables("RESULTS.md")
                     if t.header[:2] == ("Project", "Defect"))
        self.assertEqual(number(self.value("hardening_defects")), len(table.rows))
        self.assertEqual(number(self.value("hardening_projects")),
                         len({row[0] for row in table.rows}))
        self.assertLess(number(self.value("hardening_projects")),
                        number(self.value("hardening_defects")))

    def test_state_drift_is_measured_against_the_log(self):
        tables = self.evidence.tables("STATE.md", "Verified, verify command exited 0")
        listed = {row[1] for table in tables for row in table.rows}
        self.assertEqual(number(self.value("state_missing_projects")),
                         len(set(self.grouped) - listed))

    def test_routing_rows_are_counted_from_the_table(self):
        table = next(t for t in self.evidence.tables("AGENTS.md", "Model routing")
                     if t.header == ("Work", "Model"))
        self.assertEqual(number(self.value("routing_rows")), len(table.rows))
        free = number(self.value("routing_free_rows"))
        self.assertGreater(free, 0)
        self.assertLess(free, len(table.rows))

    def test_quoted_findings_appear_verbatim_in_their_source(self):
        pairs = [("api_ledger", "STATE.md"), ("breakeven_finding", "STATE.md"),
                 ("standby_finding", "STATE.md"), ("local_privacy_finding", "STATE.md"),
                 ("determinism_finding", "STATE.md"), ("agent_death_finding", "STATE.md"),
                 ("mid_session_pass_finding", "STATE.md"), ("sandbox_finding", "STATE.md"),
                 ("null_control_rule", "AGENTS.md"), ("skip_rule", "AGENTS.md")]
        for name, document in pairs:
            flattened = " ".join(self.evidence.doc(document).split())
            self.assertIn(" ".join(self.value(name).split()), flattened,
                          f"{name} is not a verbatim quotation of {document}")

    def test_verbatim_blocks_are_tables_where_they_claim_to_be(self):
        for name in ("routing_table", "effort_table", "rerun_table", "blocked_table"):
            lines = self.value(name).splitlines()
            self.assertTrue(all(line.startswith("|") for line in lines), name)
            self.assertGreater(len(lines), 2, name)


if __name__ == "__main__":
    unittest.main()
