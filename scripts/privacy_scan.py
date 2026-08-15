#!/usr/bin/env python3
"""Scan every tracked file, with a planted control that proves the scan reads them.

This repository publishes a snapshot of somebody's working records, so the scan matters more here
than in a project that ships only its own source. Home paths and email addresses are rewritten on
capture by `scripts/ingest.py`, and this checks the result rather than trusting it.

A scanner that opens no files is silent in exactly the way a clean tree is, so a credential-shaped
string is planted where the scanner will read it and the run fails unless it is found. The run also
fails when almost nothing is tracked, because before the first commit `git ls-files` returns
nothing and a scan over zero files passes without opening one.

The patterns are assembled from fragments at runtime, so this file does not match its own pattern
list. Four checkers in this fleet were quietly disarmed by that mistake.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Assembled, never written whole. A literal here would be found in this file on every run.
PATTERNS = [
    ("aws access key", re.compile("AKIA" + r"[0-9A-Z]{16}")),
    ("openai style key", re.compile("sk" + "-" + r"[A-Za-z0-9]{20,}")),
    ("github token", re.compile("gh" + "[pousr]" + "_" + r"[A-Za-z0-9]{30,}")),
    ("private key block", re.compile("-----BEGIN " + r"[A-Z ]*PRIVATE KEY-----")),
    ("bearer header", re.compile(r"[Aa]uthorization:\s*[Bb]earer\s+" + r"[A-Za-z0-9._\-]{16,}")),
    ("password assignment", re.compile(r"(?i)\b(password|passwd|secret)\s*[=:]\s*['\"][^'\"]{6,}")),
    ("home path", re.compile("/" + "home" + r"/[a-z][a-z0-9_-]*/")),
    ("email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\." + r"[A-Za-z]{2,}")),
]

# This repository tracks no binaries at all. Anything binary is refused, because a scanner that
# skips what it cannot read reports clean on the files most worth reading.
ALLOWED_BINARY: set[str] = set()


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
                         check=False)
    return [line for line in out.stdout.splitlines() if line.strip()]


def scan_text(name: str, text: str) -> list[str]:
    findings = []
    for label, pattern in PATTERNS:
        for match in pattern.finditer(text):
            findings.append(f"{name}: {label}: {match.group(0)[:40]}")
    return findings


def scan_file(path: str, name: str) -> tuple[list[str], bool]:
    extension = os.path.splitext(name)[1].lower()
    try:
        with open(path, "rb") as handle:
            blob = handle.read()
    except OSError as error:
        return [f"{name}: could not be read: {error}"], False
    if b"\x00" in blob:
        if extension in ALLOWED_BINARY:
            return [], False
        return [f"{name}: binary file of an unexpected type, not scanned"], False
    return scan_text(name, blob.decode("utf-8", errors="replace")), True


def main() -> int:
    files = tracked_files()
    if len(files) < 10:
        print(f"FAIL only {len(files)} tracked file(s). A scan over nothing passes trivially.")
        return 1

    problems: list[str] = []
    read = 0
    for name in files:
        findings, opened = scan_file(os.path.join(ROOT, name), name)
        read += 1 if opened else 0
        problems.extend(findings)

    # The control. If the scanner cannot find a planted key it cannot find a real one either.
    with tempfile.TemporaryDirectory() as tmp:
        planted = os.path.join(tmp, "control.txt")
        with open(planted, "w", encoding="utf-8") as handle:
            handle.write("api_key = " + "AKIA" + "1234567890ABCDEF" + "\n")
            handle.write("contact " + "someone" + "@" + "example.test" + "\n")
        found, _ = scan_file(planted, "control.txt")
        labels = {finding.split(": ")[1] for finding in found}
        if not {"aws access key", "email address"} <= labels:
            print("FAIL the planted control credential was not detected, so this scan proves "
                  f"nothing about the {read} files it just read. Found: {sorted(labels)}")
            return 1

    print(f"  read {read} of {len(files)} tracked files, control credential detected")
    if problems:
        for message in problems:
            print(f"  FAIL {message}")
        print(f"PRIVACY SCAN FAILED with {len(problems)} finding(s)")
        return 1
    print("PRIVACY SCAN PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
