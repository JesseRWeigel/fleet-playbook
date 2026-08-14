# Cost control

The routing table is the whole cost policy. It is short, it lives in the file every agent reads
first, and it names a model per kind of work rather than leaving the choice to the agent.

{{routing_table}}

{{routing_free_rows}} of {{routing_rows}} rows send work to a model running on the operator's own
machine. The rule that generates that split is worth more than the table: use the cheapest model
that can do the job, and put bulk work where the marginal cost of a token is electricity.

## The hosted key with a hard cap

One row uses a hosted free tier, and the operating rules state its lifetime cap in the same
sentence as the model name: {{openrouter_cap}}. A budget an agent can read is a budget an agent
can respect. A budget in a billing dashboard is not.

## Measure your own spend before optimising it

The fleet built a ledger over its own agent traffic rather than estimating it.

{{api_ledger}}

That is the number that decides whether local inference is worth the trouble. Reconciling it
against the provider's own figures is the first thing to do, since a per-request estimate built
from token counts and a price list drifts from the invoice in both directions.

## Verification is cheap in compute and expensive in agents

Every recorded verify run in this fleet, summed, is {{verify_hours}} of wall clock, with a median
of {{verify_median}} and a ninetieth percentile of {{verify_p90}}. Only {{verify_over_minute}} of
{{runs_total}} runs take longer than a minute, and the slowest is {{verify_slowest}}.

So the compute cost of running verification constantly is nothing. The cost is the second agent
that reads the diff, and that is a model bill, not a CPU bill. Budget it there.

## What to copy

- Put routing in the file agents read first, keyed by kind of work.
- State the cap next to the key. An agent cannot respect a limit it cannot see.
- Meter your own traffic and reconcile it against the invoice before choosing where to run anything.
- Keep verify fast enough to run on every change. At these times, cost is never the reason to skip it.
