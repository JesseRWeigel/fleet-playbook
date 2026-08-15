#!/usr/bin/env python3
"""A second opinion that imports nothing from the package.

The package parses the run log into objects and computes claims from them. This reads the same
file as text, pulls the fields out with regular expressions, does its own arithmetic, and then
compares the result against two things the package produced: the published page and a freshly
built bundle. A number that only agrees with itself has not been checked.

Independence is proved rather than asserted. This file's own import graph is walked with `ast`,
and the same walker is shown rejecting three probe files that reach the package by direct import,
by `importlib` with a literal name, and by `importlib` with a computed name, and accepting one
that uses the standard library only. A grep would be satisfied by a comment and would miss all
three of the dynamic cases.
"""

from __future__ import annotations

import ast
import csv
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBES = os.path.join(ROOT, "scripts", "probes")
EVIDENCE = os.path.join(ROOT, "data", "evidence")
FORBIDDEN = "playbook"

RECORD = re.compile(
    r'"ts":\s*"(?P<ts>[^"]+)".*?"slug":\s*"(?P<slug>[^"]*)".*?'
    r'"exit_code":\s*(?P<exit_code>-?\d+).*?"seconds":\s*(?P<seconds>[\d.]+)'
)
PAGE_ROW = re.compile(r"<tr><td>([a-z0-9_]+)</td><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td></tr>")


# ----------------------------------------------------------------- independence

def imported_names(path: str) -> set[str]:
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), filename=path)
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.add(node.module.split(".")[0])
            if node.level:
                names.add("<relative>")
        elif isinstance(node, ast.Call):
            target = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if target in ("import_module", "__import__"):
                argument = node.args[0] if node.args else None
                names.add(argument.value.split(".")[0]
                          if isinstance(argument, ast.Constant) and isinstance(argument.value, str)
                          else "<computed>")
    return names


def prove_independence() -> list[str]:
    problems: list[str] = []
    reached = imported_names(os.path.abspath(__file__))
    for banned in (FORBIDDEN, "<computed>", "<relative>"):
        if banned in reached:
            problems.append(f"this checker reaches {banned}")
    if not problems:
        print(f"  independent: imports nothing from {FORBIDDEN}")
    probes = sorted(name for name in os.listdir(PROBES) if name.startswith("probe_"))
    if len(probes) < 4:
        return problems + ["fewer than four probes on disk, so the prover was never shown "
                           "rejecting anything"]
    for name in probes:
        reached = imported_names(os.path.join(PROBES, name))
        rejects = bool({FORBIDDEN, "<computed>"} & reached)
        should_reject = "clean" not in name
        if rejects != should_reject:
            problems.append(f"{name}: the prover said {'reject' if rejects else 'accept'}")
        else:
            print(f"  {'rejected' if rejects else 'accepted'} as required: {name}")
    return problems


# ----------------------------------------------------------------- recomputation

def read_runs(path: str) -> list[dict]:
    runs = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            match = RECORD.search(line)
            if not match:
                raise SystemExit(f"a line of the run log does not parse: {line[:80]}")
            runs.append({"ts": match.group("ts"), "slug": match.group("slug"),
                         "exit_code": int(match.group("exit_code")),
                         "seconds": float(match.group("seconds"))})
    return runs


def middle(values: list[float]) -> float:
    ordered = sorted(values)
    half = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[half]
    return (ordered[half - 1] + ordered[half]) / 2


def day_count(first: str, last: str) -> int:
    """Days between two ISO dates, inclusive, counted without the datetime module."""
    def ordinal(day: str) -> int:
        year, month, date = (int(part) for part in day.split("-"))
        if month <= 2:
            year, month = year - 1, month + 12
        return (365 * year + year // 4 - year // 100 + year // 400
                + (153 * (month - 3) + 2) // 5 + date)

    return ordinal(last) - ordinal(first) + 1


def recompute(runs: list[dict]) -> dict[str, str]:
    grouped: dict[str, list[dict]] = {}
    for run in runs:
        grouped.setdefault(run["slug"], []).append(run)
    for slug in grouped:
        grouped[slug].sort(key=lambda run: run["ts"])

    passing = len([run for run in runs if run["exit_code"] == 0])
    first_good = len([rows for rows in grouped.values() if rows[0]["exit_code"] == 0])
    regressed = 0
    for rows in grouped.values():
        codes = [row["exit_code"] for row in rows]
        if any(codes[i] == 0 and codes[i + 1] != 0 for i in range(len(codes) - 1)):
            regressed += 1
    days = sorted({run["ts"][:10] for run in runs})
    return {
        "runs_total": f"{len(runs):,}",
        "projects_total": f"{len(grouped):,}",
        "runs_passed": f"{passing:,}",
        "runs_failed": f"{len(runs) - passing:,}",
        "run_pass_rate": f"{100 * passing / len(runs):.1f}%",
        "first_attempt_rate": f"{100 * first_good / len(grouped):.1f}%",
        "projects_regressed": f"{regressed:,}",
        "projects_ending_failed":
            f"{len([r for r in grouped.values() if r[-1]['exit_code'] != 0]):,}",
        "verify_median": f"{middle([run['seconds'] for run in runs]):g} s",
        "verify_slowest": f"{max(run['seconds'] for run in runs):g} s",
        "active_days": f"{len(days):,}",
        "span_days": f"{day_count(days[0], days[-1]):,}",
        "log_first_day": days[0],
        "log_last_day": days[-1],
    }


def compare(expected: dict[str, str], published: dict[str, str], where: str) -> list[str]:
    problems = []
    for name, value in sorted(expected.items()):
        if name not in published:
            problems.append(f"{where} does not state {name} at all")
        elif published[name] != value:
            problems.append(f"{where} says {name}={published[name]!r}, recomputed {value!r}")
    return problems


# ----------------------------------------------------------------- the artefacts

def page_claims() -> dict[str, str]:
    path = os.path.join(ROOT, "docs", "index.html")
    if not os.path.exists(path):
        raise SystemExit("docs/index.html has never been built, so there is nothing to check")
    with open(path, encoding="utf-8") as handle:
        page = handle.read()
    return {name: value for name, value, _, _ in PAGE_ROW.findall(page)}


def bundle_claims(out: str) -> tuple[dict[str, str], str]:
    run = subprocess.run([sys.executable, "-m", "playbook", "build", "--out", out],
                         cwd=ROOT, capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": ROOT})
    if run.returncode != 0:
        raise SystemExit(f"the bundle would not build:\n{run.stdout}\n{run.stderr}")
    tree = os.path.join(out, "fleet-playbook")
    with open(os.path.join(tree, "claims.csv"), encoding="utf-8") as handle:
        rows = list(csv.reader(io.StringIO(handle.read())))
    return {row[0]: row[1] for row in rows[1:]}, tree


def digest(path: str) -> str:
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def main() -> int:
    print("independence of this checker")
    problems = prove_independence()
    if problems:
        for message in problems:
            print(f"  FAIL {message}")
        return 1

    print("\nrecomputing the headline numbers from the raw log")
    runs = read_runs(os.path.join(EVIDENCE, "runs.jsonl"))
    expected = recompute(runs)
    print(f"  ok    {expected['runs_total']} runs over {expected['projects_total']} projects, "
          f"{expected['run_pass_rate']} passing, first attempt {expected['first_attempt_rate']}")

    problems += compare(expected, page_claims(), "the published page")
    if not problems:
        print(f"  ok    the published page agrees on all {len(expected)} recomputed values")

    with tempfile.TemporaryDirectory(prefix="fleet-playbook-independent-") as out:
        published, tree = bundle_claims(out)
        problems += compare(expected, published, "the bundle claim table")
        if not problems:
            print(f"  ok    the bundle claim table agrees on all {len(expected)} of them")

        for name in sorted(os.listdir(EVIDENCE)):
            here, there = os.path.join(EVIDENCE, name), os.path.join(tree, "evidence", name)
            if not os.path.exists(there):
                problems.append(f"the bundle ships without evidence/{name}")
            elif digest(here) != digest(there):
                problems.append(f"the bundle's copy of {name} is not the file it was computed from")
        if not problems:
            print("  ok    the evidence in the bundle is byte for byte the evidence on disk")

        # The manifest is checked here too, with an implementation that shares nothing with the
        # loader that normally checks it.
        with open(os.path.join(EVIDENCE, "manifest.json"), encoding="utf-8") as handle:
            manifest = handle.read()
        for name, recorded in re.findall(r'"([^"]+\.(?:md|jsonl))":\s*\{[^}]*?"sha256":\s*"([0-9a-f]{64})"',
                                         manifest, re.S):
            actual = digest(os.path.join(EVIDENCE, name))
            if actual != recorded:
                problems.append(f"{name} does not match the digest recorded for it")
        if not problems:
            print("  ok    every evidence digest recomputes")

    # Control: the comparison must be able to fail, or agreement above means nothing.
    forged = dict(page_claims())
    forged["runs_total"] = "1"
    if not compare(expected, forged, "a forged page"):
        problems.append("control: a page claiming one run compared clean, so this check is blind")
    else:
        print("  ok    control: a forged value is caught by the same comparison")

    print()
    if problems:
        for message in problems:
            print(f"FAIL {message}")
        print(f"INDEPENDENT CHECK FAILED with {len(problems)} problem(s)")
        return 1
    print("INDEPENDENT CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
