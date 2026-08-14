## What this is

Operating notes for running a fleet of coding agents, taken from one fleet's own record. The
fleet ran from {{log_first_day}} to {{log_last_day}} and left {{runs_total}} recorded verify runs
across {{projects_total}} projects behind it. Every figure on this page and in the bundle is
computed from those records at build time, and the build fails if a chapter states a number by
hand.

## What is in it

Chapters on the things that actually cost time: keeping a record agents cannot flatter,
rotating work in waves and coming back for what was stranded, the ways the orchestration itself
failed, routing work to the cheapest model that can do it, when a model on your own hardware beats
a hosted one, building a verify command that cannot be faked, and what finishing a backlog of this
size really costs.

The bundle also carries the evidence: the run log, the state table, the results write-up, the
throughput estimate, and the operating rules the agents were given, each with a digest recorded
when it was captured. Plus a claim table listing every number, the file it came from, and the
sentence describing how it was derived.

## Findings from the record

{{projects_regressed}} projects have a passing run followed later by a failing one, which is why a
pass recorded mid-session is not evidence about what shipped. An independent reviewer found
{{hardening_defects}} defects across {{hardening_projects}} projects that had already passed their
own verify command. And {{routing_free_rows}} of {{routing_rows}} rows in the routing table send
work to a model running on the operator's own machine, against a measured hosted spend of
{{api_ledger}}

## Getting it

The bundle is built from this repository and the snapshot committed inside it:

```bash
git clone https://github.com/JesseRWeigel/fleet-playbook
cd fleet-playbook
python3 -m playbook build --out dist
```

There is no checkout on this page and no hosted download. Payment needs an account this repository
does not have, so the product exists and the storefront does not.
