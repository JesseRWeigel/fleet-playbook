"""Read the evidence snapshot. Nothing here knows what the playbook says.

The snapshot is five files a fleet of coding agents wrote about itself while running: the
external run log, the hand-maintained state table, a results write-up, a throughput estimate,
and the operating rules the agents were given. `scripts/ingest.py` captured them and recorded a
SHA-256 for each one. Loading checks those digests, because a claim derived from a file that has
been edited by hand is a claim about nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVIDENCE = os.path.join(ROOT, "data", "evidence")


class EvidenceError(RuntimeError):
    """The snapshot cannot be trusted, so no number may be derived from it."""


@dataclass(frozen=True)
class Run:
    """One execution of a project's verify command, recorded by the tool that ran it."""

    ts: str
    task: str
    slug: str
    verify: str
    exit_code: int
    passed: bool
    seconds: float
    repo: str
    notes: str

    @property
    def day(self) -> str:
        return self.ts[:10]


@dataclass(frozen=True)
class Table:
    heading: str
    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


class Evidence:
    def __init__(self, directory: str = EVIDENCE) -> None:
        self.directory = directory
        manifest_path = os.path.join(directory, "manifest.json")
        if not os.path.exists(manifest_path):
            raise EvidenceError(f"no manifest at {manifest_path}")
        with open(manifest_path, encoding="utf-8") as handle:
            self.manifest = json.load(handle)
        self._docs: dict[str, str] = {}
        self._load()

    # ----------------------------------------------------------------- loading

    def _load(self) -> None:
        for name, entry in sorted(self.manifest["files"].items()):
            path = os.path.join(self.directory, name)
            if not os.path.exists(path):
                raise EvidenceError(f"{name} is named in the manifest and missing from disk")
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            if digest != entry["sha256"]:
                raise EvidenceError(
                    f"{name} does not match the digest recorded when it was captured. "
                    f"Re-run scripts/ingest.py rather than editing the snapshot by hand."
                )
            self._docs[name] = text
        self.runs = tuple(self._parse_runs(self._docs["runs.jsonl"]))
        if not self.runs:
            raise EvidenceError("the run log is empty, so every number below would be vacuous")

    @staticmethod
    def _parse_runs(text: str) -> list[Run]:
        runs = []
        for line in text.splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            runs.append(Run(
                ts=record["ts"], task=record["task"], slug=record["slug"],
                verify=record["verify"], exit_code=int(record["exit_code"]),
                passed=bool(record["passed"]), seconds=float(record["seconds"]),
                repo=record["repo"], notes=record["notes"],
            ))
        return runs

    # ----------------------------------------------------------------- reading

    def doc(self, name: str) -> str:
        if name not in self._docs:
            raise EvidenceError(f"{name} is not in the snapshot")
        return self._docs[name]

    def captured(self) -> str:
        return self.manifest["captured"]

    def by_slug(self) -> dict[str, list[Run]]:
        """Every run for a project, oldest first. A project is a slug, not a task id."""
        grouped: dict[str, list[Run]] = {}
        for run in self.runs:
            grouped.setdefault(run.slug, []).append(run)
        return {slug: sorted(rows, key=lambda r: r.ts) for slug, rows in sorted(grouped.items())}

    def section(self, name: str, heading: str) -> str:
        """The body under one markdown heading, up to the next heading at the same depth."""
        text = self.doc(name)
        pattern = re.compile(r"^(#{1,6})\s+" + re.escape(heading) + r"\s*$", re.MULTILINE)
        match = pattern.search(text)
        if not match:
            raise EvidenceError(f"{name} has no heading {heading!r}")
        depth = len(match.group(1))
        rest = text[match.end():]
        following = re.search(r"^#{1," + str(depth) + r"}\s+\S", rest, re.MULTILINE)
        return (rest[:following.start()] if following else rest).strip("\n")

    def tables(self, name: str, heading: str | None = None) -> list[Table]:
        """Every pipe table in a document, or in one section of it."""
        text = self.section(name, heading) if heading else self.doc(name)
        tables: list[Table] = []
        current: list[str] = []
        for line in text.splitlines() + [""]:
            if line.lstrip().startswith("|"):
                current.append(line.strip())
                continue
            if len(current) >= 2:
                table = self._build_table(heading or "", current)
                if table is not None:
                    tables.append(table)
            current = []
        return tables

    @staticmethod
    def _build_table(heading: str, lines: list[str]) -> Table | None:
        def cells(row: str) -> tuple[str, ...]:
            return tuple(cell.strip() for cell in row.strip("|").split("|"))

        header = cells(lines[0])
        if not re.fullmatch(r"[\s|:-]+", lines[1]):
            return None
        body = tuple(cells(line) for line in lines[2:] if line.strip("| "))
        return Table(heading=heading, header=header, rows=body)

    def bold_leads(self, name: str, heading: str) -> list[str]:
        """The bolded opening phrase of each item in a section written as bolded paragraphs."""
        return re.findall(r"^\*\*(.+?)\*\*", self.section(name, heading), re.MULTILINE | re.DOTALL)

    def state_note(self, slug: str) -> str:
        """The note column of one project's row in the state table."""
        for table in self.tables("STATE.md"):
            for row in table.rows:
                if len(row) >= 5 and row[1] == slug:
                    return row[4]
        raise EvidenceError(f"STATE.md has no row for {slug}")


def load(directory: str = EVIDENCE) -> Evidence:
    return Evidence(directory)
