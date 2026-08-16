# fleet-playbook

Operating notes for running a fleet of coding agents, computed from that fleet's own run log
rather than written from memory.

**[The findings, recomputed from the record →](https://jesserweigel.github.io/fleet-playbook/)**

Catalog task: `SAAS-027`. One of a public catalog of build ideas:
https://github.com/JesseRWeigel/722-things-to-build

```bash
python3 -m playbook claims          # every number, its source file, and how it was derived
python3 -m playbook build --out dist  # the downloadable bundle
python3 scripts/build_docs.py       # the sales page at docs/index.html
bash scripts/verify.sh              # the whole thing
```

Standard library only. No dependencies, no network access, no build step.

## What it is

Eight chapters on the log as the only record worth trusting, task rotation in waves, orchestrator
failure modes, cost control, when a local model beats a hosted one, a verify command that cannot
be faked, and what finishing a large backlog actually costs.

The product is the chapters plus the evidence they were computed from: the fleet's run log, its
state table, its results write-up, its throughput estimate, and the operating rules its agents
were given, each with a digest recorded at capture.

## Why the numbers cannot go stale

No chapter states a number. Chapters cite claims, claims are computed from the snapshot at build
time, and two rules keep it that way:

- A digit in prose outside a fenced block fails the build. Verify plants a chapter containing a
  hand-typed number and requires the refusal.
- A claim nothing cites fails the build, so a measurement cannot sit in the registry unused while
  the prose says something else.

The page is generated the same way and `scripts/build_docs.py --check` fails if it has drifted.

## Verifying

```bash
bash scripts/verify.sh
```

Twelve steps. `scripts/sabotage.py` breaks the build twenty two ways under the three-gate rule
with a null control first, scored as fourteen attacks, seven dormant guards under the inverted
gate two, and one that destroys the measurement outright.
`scripts/check_independent.py` imports nothing from the package, proved by walking its own import
graph with `ast` against four probe files, re-derives the headline numbers from the raw log with
regular expressions and its own date arithmetic, and compares them against both the published page
and a freshly built bundle.

## Status

Verified 2026-08-14, exit code 0.

```text
== 1. python, standard library only
   python 3.12.3, no third party packages
   PASS

== 2. unit tests
----------------------------------------------------------------------
Ran 69 tests in 0.179s

OK
   PASS

== 3. the measurement is deterministic
   FINGERPRINT c0f8fce3ac170500269e3ab6d695039701fc682c54d1f0dee821a374cd47f564
   PASS

== 4. sabotage suite, three gates and a null control
  caught       the dead claim check (dormant guard)

22 of 22 sabotages caught (14 attack, 1 fatal, 7 guard)
SABOTAGE SUITE PASSED
   PASS

== 5. independent recomputation, reading the raw log with no help from the package
  ok    255 runs over 139 projects, 91.8% passing, first attempt 92.8%
  ok    the published page agrees on all 14 recomputed values
  ok    the bundle claim table agrees on all 14 of them
  ok    the evidence in the bundle is byte for byte the evidence on disk
  ok    every evidence digest recomputes
  ok    control: a forged value is caught by the same comparison

INDEPENDENT CHECK PASSED
   PASS

== 6. privacy scan with a planted control
  read 42 of 42 tracked files, control credential detected
PRIVACY SCAN PASSED
   PASS

== 7. every claim is cited and every token resolves
  8 chapters, 70 claim citations, 59 of 59 claims cited
   PASS

== 8. the published page is not stale
  docs/index.html matches the evidence (17 KB)
   PASS

== 9. the bundle builds, twice, to the same bytes
   16 files, 8 chapters, archive ff27f5baed6f5aeb, 0 problem(s)
   PASS

== 10. a hand-typed number in a chapter is refused
   refused: FAIL 99-planted.md line 3 writes a number by hand: 'The log holds 255 runs, typed by hand.'. Add a c
   PASS

== 11. the README carries a real transcript
   status section, unfinished section, pasted transcript, 0 problem(s)
   PASS

== 12. verify did not modify the tree it was verifying
   42 tracked files unchanged
   PASS

VERIFY PASSED: fleet-playbook, 12 of 12 steps
```

## Unfinished

- **No storefront.** The task says sell it. There is no checkout, no license key, and no price,
  because payment needs an account this repository does not have.
- **One fleet.** Every number describes a single operator on a single workstation over three
  weeks. Nothing here is a cross-fleet result.
- **The run log records verify runs and nothing else.** No token counts, no per-task wall clock,
  and no record of agents that died before reaching a verify command, so the cost chapters lean on
  other projects' measurements rather than on the log.
- **The snapshot is manual.** `scripts/ingest.py` recaptures it from a fleet root, and nothing
  runs it on a schedule.
