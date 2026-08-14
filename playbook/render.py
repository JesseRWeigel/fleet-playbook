"""Resolve claim tokens in a chapter, and render the result.

Two rules do the work here.

A token names a claim: `{{run_pass_rate}}` becomes the value computed from the snapshot. An
unknown name is a build failure, since a token that silently renders as itself would ship a
chapter with `{{...}}` printed in it.

A chapter may not spell a number out. Any digit in prose, outside a fenced block, is a build
failure, because a hand-typed figure is exactly the thing that goes stale while the record moves
underneath it. Numbers arrive through claims or they do not arrive.
"""

from __future__ import annotations

import html
import os
import re
from dataclasses import dataclass, field

from playbook.claims import Claim, resolve
from playbook.evidence import Evidence

TOKEN = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")
FENCE = re.compile(r"^\s*```")
DIGIT = re.compile(r"\d")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAPTERS = os.path.join(ROOT, "content", "chapters")


class RenderError(RuntimeError):
    pass


@dataclass
class Chapter:
    path: str
    slug: str
    title: str
    body: str
    used: set[str] = field(default_factory=set)

    @property
    def summary(self) -> str:
        for block in self.body.split("\n\n"):
            stripped = block.strip()
            if stripped and not stripped.startswith(("#", "|", "-", ">", "```")):
                return " ".join(stripped.split())
        return ""


def check_prose(text: str, where: str) -> None:
    """No hand-typed numbers outside fenced blocks."""
    fenced = False
    for number, line in enumerate(text.splitlines(), start=1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        without_tokens = TOKEN.sub("", line)
        if DIGIT.search(without_tokens):
            raise RenderError(
                f"{where} line {number} writes a number by hand: {line.strip()!r}. "
                f"Add a claim in playbook/claims.py and cite it instead."
            )


def substitute(text: str, evidence: Evidence, where: str) -> tuple[str, set[str]]:
    used: set[str] = set()

    def swap(match: re.Match) -> str:
        name = match.group(1)
        try:
            claim: Claim = resolve(evidence, name)
        except Exception as error:
            raise RenderError(f"{where}: {error}") from error
        used.add(name)
        return claim.value

    return TOKEN.sub(swap, text), used


def load_chapters(evidence: Evidence, directory: str = CHAPTERS) -> list[Chapter]:
    if not os.path.isdir(directory):
        raise RenderError(f"no chapter directory at {directory}")
    chapters: list[Chapter] = []
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(directory, name)
        with open(path, encoding="utf-8") as handle:
            raw = handle.read()
        check_prose(raw, name)
        body, used = substitute(raw, evidence, name)
        lines = body.splitlines()
        if not lines or not lines[0].startswith("# "):
            raise RenderError(f"{name} does not open with a level one heading")
        chapters.append(Chapter(path=path, slug=name[:-3], title=lines[0][2:].strip(),
                                body="\n".join(lines[1:]).strip("\n"), used=used))
    if not chapters:
        raise RenderError(f"no chapters in {directory}, so the playbook would be empty")
    return chapters


def unused_claims(evidence: Evidence, chapters: list[Chapter], extra: set[str]) -> list[str]:
    """Claims nothing cites. A claim no chapter uses is a measurement nobody asked for."""
    from playbook.claims import names

    cited = set(extra)
    for chapter in chapters:
        cited |= chapter.used
    return sorted(set(names()) - cited)


def reflow(markdown: str, width: int = 92) -> str:
    """Rewrap prose paragraphs. Substituting a value leaves the source's line breaks behind."""
    out: list[str] = []
    fenced = False
    paragraph: list[str] = []

    def flush() -> None:
        if not paragraph:
            return
        words = " ".join(paragraph).split()
        line: list[str] = []
        for word in words:
            if line and sum(len(w) for w in line) + len(line) + len(word) > width:
                out.append(" ".join(line))
                line = []
            line.append(word)
        if line:
            out.append(" ".join(line))
        paragraph.clear()

    for line in markdown.splitlines():
        if FENCE.match(line):
            flush()
            fenced = not fenced
            out.append(line)
            continue
        if fenced or not line.strip() or line.lstrip()[0] in "|-#>*":
            flush()
            out.append(line)
            continue
        paragraph.append(line.strip())
    flush()
    return "\n".join(out)


# ----------------------------------------------------------------- markdown subset

def inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = re.sub(r"`([^`]+)`", lambda m: f"<code>{m.group(1)}</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", lambda m: f"<strong>{m.group(1)}</strong>", out)
    out = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
                 lambda m: f'<a href="{html.escape(m.group(2), quote=True)}">{m.group(1)}</a>', out)
    return out


def to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    out: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if FENCE.match(line):
            block = []
            index += 1
            while index < len(lines) and not FENCE.match(lines[index]):
                block.append(html.escape(lines[index], quote=False))
                index += 1
            out.append("<pre><code>" + "\n".join(block) + "</code></pre>")
            index += 1
            continue
        if line.startswith("#"):
            depth = len(line) - len(line.lstrip("#"))
            out.append(f"<h{depth}>{inline(line[depth:].strip())}</h{depth}>")
            index += 1
            continue
        if line.lstrip().startswith("|"):
            block = []
            while index < len(lines) and lines[index].lstrip().startswith("|"):
                block.append(lines[index].strip())
                index += 1
            out.append(table_html(block))
            continue
        if line.lstrip().startswith("- "):
            items = []
            while index < len(lines) and lines[index].lstrip().startswith("- "):
                items.append(f"<li>{inline(lines[index].lstrip()[2:])}</li>")
                index += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        if not line.strip():
            index += 1
            continue
        paragraph = []
        while index < len(lines) and lines[index].strip() and not lines[index].startswith("#") \
                and not lines[index].lstrip().startswith(("|", "- ")) and not FENCE.match(lines[index]):
            paragraph.append(lines[index].strip())
            index += 1
        out.append(f"<p>{inline(' '.join(paragraph))}</p>")
    return "\n".join(out)


def table_html(block: list[str]) -> str:
    def cells(row: str) -> list[str]:
        return [cell.strip() for cell in row.strip("|").split("|")]

    if len(block) < 2:
        raise RenderError("a table needs a header and an alignment row")
    header = "".join(f"<th>{inline(cell)}</th>" for cell in cells(block[0]))
    body = "".join(
        "<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in cells(row)) + "</tr>"
        for row in block[2:] if row.strip("| ")
    )
    return f'<div class="scroll"><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div>'
