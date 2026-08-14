#!/usr/bin/env python3
"""Capture the evidence snapshot the playbook is built from.

The playbook makes claims about how a fleet of coding agents behaved. Those claims are worth
something only if the reader can see the record they came from, so the record travels with the
product: five files, copied verbatim apart from one sanitising rule, each with its SHA-256
recorded in a manifest the build checks on every run.

Absolute home paths are rewritten to $HOME. They are private, they are not portable, and a
scanner that finds one in a published repository is right to fail.

This script is not part of verify. Verify runs against the committed snapshot, because a fresh
clone on another machine has no fleet to read and a check that cannot run must fail rather than
quietly pass.

    python3 scripts/ingest.py --from ../..
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, "data", "evidence")

SOURCES = ["logs/runs.jsonl", "STATE.md", "RESULTS.md", "THROUGHPUT.md", "AGENTS.md"]
REDACTIONS = [
    (re.compile(r"/home/[a-z][a-z0-9_-]*/"), "$HOME/"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "<email>"),
]


def sanitise(text: str) -> tuple[str, int]:
    """Rewrite the two things that should never travel: a home path and an email address."""
    total = 0
    for pattern, replacement in REDACTIONS:
        text, count = pattern.subn(replacement, text)
        total += count
    return text, total


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="source", required=True,
                        help="path to the fleet root holding logs/runs.jsonl and STATE.md")
    args = parser.parse_args()
    source_root = os.path.abspath(args.source)

    manifest = {"captured": date.today().isoformat(), "files": {}}
    for relative in SOURCES:
        path = os.path.join(source_root, relative)
        if not os.path.exists(path):
            print(f"FAIL {relative} is not under {source_root}")
            return 1
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        text, redactions = sanitise(text)
        name = os.path.basename(relative)
        with open(os.path.join(DEST, name), "w", encoding="utf-8") as handle:
            handle.write(text)
        manifest["files"][name] = {
            "source": relative,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "bytes": len(text.encode("utf-8")),
            "redactions": redactions,
        }
        print(f"  {name}: {len(text.encode('utf-8'))} bytes, {redactions} redaction(s)")

    with open(os.path.join(DEST, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(f"wrote {os.path.join('data', 'evidence', 'manifest.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
