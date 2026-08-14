#!/usr/bin/env python3
"""Generate docs/index.html from the evidence and the content files.

Nothing on the page is written by hand except the layout. The prose comes from `content/site.md`,
the chapter list and the sample chapter come from `content/chapters/`, and every number comes from
a claim resolved against the snapshot.

`--check` rebuilds and compares. A published page that no longer matches the data is a failure,
not a cosmetic drift, because the page is the thing people read.
"""

from __future__ import annotations

import html
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from playbook.claims import resolve_all  # noqa: E402
from playbook.evidence import load  # noqa: E402
from playbook.render import check_prose, load_chapters, substitute, to_html  # noqa: E402

SAMPLE = "02-the-log-is-the-product"
REPO = "https://github.com/JesseRWeigel/fleet-playbook"

STYLE = """
:root{color-scheme:light dark;--bg:#fbfaf8;--fg:#17181a;--muted:#5c616a;--line:#e3e4e7;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#121316;--fg:#e8e6e2;--muted:#9099a2;
  --line:#24272b;--card:#181a1d}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
  font:16px/1.65 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:52rem;margin:0 auto;padding:3rem 1.25rem 4rem}
h1{font-size:clamp(2rem,6vw,2.8rem);margin:0 0 .2rem;letter-spacing:-.03em}
h2{font-size:1.15rem;margin:2.6rem 0 .7rem;padding-bottom:.35rem;border-bottom:1px solid var(--line)}
h3{font-size:1rem;margin:1.8rem 0 .5rem}
p,li{color:var(--muted);max-width:40rem}
.lede{color:var(--fg);font-size:1.06rem}
table{width:100%;border-collapse:collapse;font-size:.84rem}
th,td{text-align:left;padding:.4rem .6rem;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600}
.scroll{overflow-x:auto}
pre{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:.9rem;
  overflow-x:auto;font-size:.82rem;line-height:1.5}
code{background:var(--card);border:1px solid var(--line);border-radius:3px;padding:.05rem .3rem;
  font-size:.86em}
pre code{border:0;padding:0;background:none}
.sample{border-left:3px solid var(--line);padding-left:1.1rem}
.claims td:first-child{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.8rem;
  white-space:nowrap}
footer{margin-top:3rem;color:var(--muted);font-size:.85rem}
"""


def claims_table(claims: dict) -> str:
    rows = "".join(
        f"<tr><td>{name}</td><td>{html.escape(' '.join(claim.value.split())[:120], quote=False)}</td>"
        f"<td>{html.escape(claim.source, quote=False)}</td>"
        f"<td>{html.escape(claim.method, quote=False)}</td></tr>"
        for name, claim in sorted(claims.items())
    )
    return ('<div class="scroll"><table class="claims"><thead><tr><th>claim</th><th>value</th>'
            f'<th>source</th><th>derivation</th></tr></thead><tbody>{rows}</tbody></table></div>')


def build_page() -> str:
    evidence = load()
    chapters = load_chapters(evidence)
    claims = resolve_all(evidence)

    with open(os.path.join(ROOT, "content", "site.md"), encoding="utf-8") as handle:
        raw = handle.read()
    check_prose(raw, "site.md")
    site, _ = substitute(raw, evidence, "site.md")

    listing = "".join(
        f"<tr><td>{html.escape(chapter.title, quote=False)}</td>"
        f"<td>{html.escape(chapter.summary[:190], quote=False)}</td></tr>"
        for chapter in chapters
    )
    sample = next((c for c in chapters if c.slug == SAMPLE), None)
    if sample is None:
        raise SystemExit(f"the sample chapter {SAMPLE} is not in content/chapters")

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>fleet-playbook</title>
<meta name="description" content="Operating notes for running a fleet of coding agents, computed
from one fleet's own run log.">
<style>{STYLE}</style></head><body><main>

<h1>fleet-playbook</h1>
<p class="lede">What running a fleet of coding agents taught, stated against the record it left
behind. Every number here is recomputed from that record at build time.</p>

{to_html(site)}

<h2>The chapters</h2>
<div class="scroll"><table><thead><tr><th>chapter</th><th>opens with</th></tr></thead>
<tbody>{listing}</tbody></table></div>

<h2>Sample chapter: {html.escape(sample.title)}</h2>
<div class="sample">{to_html(sample.body)}</div>

<h2>Every claim, and where it came from</h2>
<p>The bundle ships this table as a file, beside the evidence it was computed from.</p>
{claims_table(claims)}

<footer><a href="{REPO}">fleet-playbook</a> is MIT licensed. Page generated from the evidence
snapshot; the build fails if it drifts from the data.</footer>
</main></body></html>
"""


def main() -> int:
    path = os.path.join(ROOT, "docs", "index.html")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    page = build_page()
    previous = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if "--check" in sys.argv:
        if previous is None:
            print("  FAIL docs/index.html has never been built")
            return 1
        if previous != page:
            print("  FAIL docs/index.html is stale, rebuild it with scripts/build_docs.py")
            return 1
        print(f"  docs/index.html matches the evidence ({len(page) // 1024} KB)")
        return 0
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(page)
    print(f"wrote docs/index.html ({len(page) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
