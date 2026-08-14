# What finishing actually costs

The fleet's own scope estimate, and what the run log says about it after several weeks.

{{effort_table}}

Multiplying each tier by the low end of its own range gives {{agent_hours_floor}}. Multiplying by
the high end, holding the open-ended tier at its floor, gives {{agent_hours_ceiling}}. At the
concurrency cap of {{concurrency_cap}} agents, run around the clock with nothing failing, the
floor alone is {{floor_days_at_cap}} of continuous operation.

That figure is optimistic in three ways that are all visible in the record. It assumes no task
needs a second pass, and {{projects_rerun}} of {{projects_total}} projects took one. It assumes
nothing blocks, and {{state_blocked_rows}} tasks are blocked on a credential or a permission. It
ignores verification, which is a second agent doing real work on every task.

## Where the fleet actually got to

{{projects_total}} of {{catalog_total}} catalog tasks have a recorded run, which is
{{catalog_done_rate}}, over {{active_days}} active days.

The useful conclusion is not that the estimate was wrong. It is that a backlog of this size is a
reference library with an execution engine attached, and the engine's value is that it can be
resumed by an agent with no memory of the session that built it.

## What to copy

- Estimate in agent-hours per effort tier, then multiply. The arithmetic is the deliverable, and it will tell you the plan is impossible before you spend a month proving it.
- Count verification as a second full pass, because it is one.
- Track completion against the backlog rather than against the last wave. Both numbers are in the log already.
- Decide a stopping rule up front. Most items in a large backlog are worth having written down and not worth building.
