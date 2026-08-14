"""Build the downloadable bundle: resolved chapters, the claim table, and the evidence itself.

The evidence travels with the product. A playbook that quotes numbers without shipping the record
they came from is asking to be taken on trust, and this one is not asking.

The archive is built deterministically. Names are sorted, timestamps come from the snapshot's
capture date rather than the clock, and permissions are fixed, so two builds of an unchanged tree
produce the same bytes. Verify checks exactly that, because a bundle that differs on every build
cannot be checked for anything else.
"""

from __future__ import annotations

import csv
import hashlib
import io
import os
import zipfile
from dataclasses import dataclass

from playbook.claims import resolve_all
from playbook.evidence import Evidence
from playbook.render import Chapter, load_chapters, reflow

NAME = "fleet-playbook"


@dataclass(frozen=True)
class Entry:
    path: str
    text: str

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


def index_markdown(evidence: Evidence, chapters: list[Chapter]) -> str:
    lines = [
        f"# {NAME}",
        "",
        "Operating notes for running a fleet of coding agents, derived from one fleet's own run",
        "log rather than from advice.",
        "",
        f"Evidence snapshot captured {evidence.captured()}. Every number in these chapters is",
        "computed from the files under `evidence/`, and `claims.csv` lists each one with the file",
        "it came from and how it was derived.",
        "",
        "## Chapters",
        "",
    ]
    for number, chapter in enumerate(chapters, start=1):
        lines.append(f"{number}. [{chapter.title}](chapters/{chapter.slug}.md)")
    lines += [
        "",
        "## Contents",
        "",
        "- `chapters/` the playbook, with every figure already resolved",
        "- `claims.csv` every claim, its value, its source file, and its derivation",
        "- `evidence/` the snapshot the claims were computed from, plus a digest manifest",
        "",
        "## Rebuilding",
        "",
        "```bash",
        "python3 -m playbook build --out dist",
        "bash scripts/verify.sh",
        "```",
        "",
        "MIT licensed. The evidence files are the operating records of the fleet described.",
        "",
    ]
    return "\n".join(lines)


def claims_csv(evidence: Evidence) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["claim", "value", "source", "method"])
    for name, claim in sorted(resolve_all(evidence).items()):
        writer.writerow([name, " ".join(claim.value.split()), claim.source, claim.method])
    return buffer.getvalue()


def entries(evidence: Evidence) -> list[Entry]:
    chapters = load_chapters(evidence)
    items = [Entry("README.md", index_markdown(evidence, chapters)),
             Entry("claims.csv", claims_csv(evidence))]
    for chapter in chapters:
        items.append(Entry(f"chapters/{chapter.slug}.md",
                           reflow(f"# {chapter.title}\n\n{chapter.body}") + "\n"))
    for name in sorted(os.listdir(evidence.directory)):
        with open(os.path.join(evidence.directory, name), encoding="utf-8") as handle:
            items.append(Entry(f"evidence/{name}", handle.read()))
    return sorted(items, key=lambda entry: entry.path)


def write(evidence: Evidence, out: str) -> tuple[str, list[Entry]]:
    """Write the bundle tree and a deterministic archive beside it. Returns the archive path."""
    items = entries(evidence)
    tree = os.path.join(out, NAME)
    for entry in items:
        path = os.path.join(tree, entry.path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(entry.text)

    captured = evidence.captured()
    stamp = (int(captured[0:4]), int(captured[5:7]), int(captured[8:10]), 0, 0, 0)
    archive = os.path.join(out, f"{NAME}.zip")
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for entry in items:
            info = zipfile.ZipInfo(f"{NAME}/{entry.path}", date_time=stamp)
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, entry.text.encode("utf-8"))
    return archive, items


def archive_digest(path: str) -> str:
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()
