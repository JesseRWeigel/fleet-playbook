"""Command line: inspect the claims, build the bundle, or check the content rules."""

from __future__ import annotations

import argparse
import os
import sys

from playbook import bundle
from playbook.claims import names, resolve_all
from playbook.evidence import EvidenceError, load
from playbook.render import RenderError, load_chapters, unused_claims


def cmd_claims(args: argparse.Namespace) -> int:
    evidence = load()
    for name, claim in sorted(resolve_all(evidence).items()):
        value = " ".join(claim.value.split())
        if len(value) > 96:
            value = value[:93] + "..."
        print(f"{name:28} {value}   [{claim.source}]")
    print(f"\n{len(names())} claims from {len(evidence.manifest['files'])} evidence files")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    evidence = load()
    chapters = load_chapters(evidence)
    site_used = site_claims(evidence)
    unused = unused_claims(evidence, chapters, site_used)
    total = sum(len(chapter.used) for chapter in chapters)
    print(f"  {len(chapters)} chapters, {total} claim citations, "
          f"{len(names()) - len(unused)} of {len(names())} claims cited")
    if unused:
        for name in unused:
            print(f"  FAIL nothing cites the claim {name}")
        return 1
    return 0


def site_claims(evidence) -> set:
    """Claims cited by the published page, which is content too."""
    from playbook.render import substitute, check_prose

    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "content", "site.md")
    with open(path, encoding="utf-8") as handle:
        raw = handle.read()
    check_prose(raw, "site.md")
    return substitute(raw, evidence, "site.md")[1]


def cmd_build(args: argparse.Namespace) -> int:
    evidence = load()
    archive, items = bundle.write(evidence, args.out)
    size = os.path.getsize(archive)
    print(f"  {len(items)} files, {size:,} bytes, sha256 {bundle.archive_digest(archive)[:16]}")
    print(f"  wrote {os.path.relpath(archive)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="playbook")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("claims", help="print every claim and where it came from")
    sub.add_parser("check", help="content rules: tokens resolve, every claim is cited")
    build = sub.add_parser("build", help="write the downloadable bundle")
    build.add_argument("--out", default="dist")
    args = parser.parse_args(argv)

    handlers = {"claims": cmd_claims, "check": cmd_check, "build": cmd_build}
    try:
        return handlers[args.command](args)
    except (EvidenceError, RenderError) as error:
        print(f"FAIL {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
