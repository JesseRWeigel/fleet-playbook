# What this is

Operating notes for running a fleet of coding agents, taken from one fleet's own record rather
than from advice. Everything in here is derived from files that fleet wrote while it was running:
an external run log written by the tool that executed each verify command, a hand-maintained state
table, a results write-up, a throughput estimate, and the operating rules the agents were given.

The snapshot behind this edition was captured on {{snapshot_captured}} and covers
{{runs_total}} recorded verify runs across {{projects_total}} projects, from {{log_first_day}} to
{{log_last_day}}.

## How to check a number

Every figure in these chapters is computed at build time from the snapshot that ships beside them.
No number is typed into the prose. The build refuses a chapter that contains a digit outside a
fenced block, and it refuses a claim name it cannot resolve, so a stale figure is a failing build
rather than a sentence somebody has to notice.

The evidence table at the end of the bundle lists every claim, its value, the file it came from,
and the sentence describing how it was derived. Recompute any of it:

```bash
python3 -m playbook claims
python3 -m playbook build --out dist
bash scripts/verify.sh
```

## What it does not cover

One fleet, one operator, one workstation. The run log records what a verify command did, and it
carries no token counts, no per-task wall clock, and no record of the agents that died before they
reached a verify command at all. Where a chapter reaches past what the record can support, it says
so in the sentence rather than in a footnote.
