#!/usr/bin/env python3
"""Deterministic fingerprint of what this build produces. Measurements, never verdicts.

Nothing here decides whether anything is correct. It prints every claim value, the shape of every
rendered chapter, and a digest of every file the bundle would contain, then hashes the lot. The
sabotage harness compares that hash, so anything the fingerprint does not cover is a place a
sabotage can hide.

No absolute path, clock reading, or temporary directory name reaches the output. A fingerprint
that varies with where the tree lives makes the null control fail and voids the whole run.
"""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from playbook import bundle  # noqa: E402
from playbook.claims import resolve_all  # noqa: E402
from playbook.evidence import load  # noqa: E402
from playbook.render import load_chapters  # noqa: E402


def short(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def main() -> int:
    evidence = load()
    lines = ["=== evidence"]
    for name, entry in sorted(evidence.manifest["files"].items()):
        lines.append(f"  {name} bytes={entry['bytes']} sha={entry['sha256'][:16]}")
    lines.append(f"  runs={len(evidence.runs)} projects={len(evidence.by_slug())}")

    lines.append("=== claims")
    for name, claim in sorted(resolve_all(evidence).items()):
        value = " ".join(claim.value.split())
        lines.append(f"  {name}={value} src={claim.source} kind={claim.kind}")

    lines.append("=== chapters")
    for chapter in load_chapters(evidence):
        lines.append(f"  {chapter.slug} title={chapter.title!r} cites={len(chapter.used)} "
                     f"chars={len(chapter.body)} sha={short(chapter.body)}")

    lines.append("=== bundle")
    with tempfile.TemporaryDirectory(prefix="fleet-playbook-measure-") as out:
        archive, items = bundle.write(evidence, out)
        for entry in items:
            lines.append(f"  {entry.path} chars={len(entry.text)} sha={entry.digest[:16]}")
        lines.append(f"  archive sha={bundle.archive_digest(archive)[:16]}")

    print("\n".join(lines))
    print(f"\nFINGERPRINT {hashlib.sha256(chr(10).join(lines).encode()).hexdigest()}")
    print(f"LINES {len(lines)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
