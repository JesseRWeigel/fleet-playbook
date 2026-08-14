# Throughput, and what "finish all 1000" actually costs

Written 2026-07-25, at the point where the catalog was complete and the first nine projects
were in flight. This exists so the scope of the remaining work is stated in numbers rather
than in optimism.

## The measured unit

A single non-trivial project (`S` or `M` effort) occupies one agent for roughly 30 to 90
minutes of wall clock. That covers reading the brief, scaffolding, building, defining and
running a verify command, fixing what breaks, writing an honest README, committing, and
pushing. Larger `L` and `XL` tasks run several hours and some genuinely cannot be finished by
one agent in one pass.

The catalog's effort distribution, from `catalog/tasks.json`:

| Effort | Count | Rough agent-hours each |
|---|---:|---|
| S | 293 | 0.5 to 1.5 |
| M | 408 | 1.5 to 4 |
| L | 198 | 4 to 16 |
| XL | 101 | 16+ |

Taking conservative midpoints, the catalog represents somewhere between **3,000 and 5,000
agent-hours**.

## The constraint

Concurrency is capped at 8 agents by core count on a 12-core box, and in practice by GPU
contention for anything touching local models. Two channels exist, Claude and codex, and codex
adds throughput without consuming Claude slots, so call it 10 effective parallel workers on a
good day.

At 10 workers and an average of 3 agent-hours per task:

```
1000 tasks x 3 hours = 3000 agent-hours
3000 / 10 workers    = 300 hours of wall clock
                     = 12.5 days of continuous, unattended, error-free operation
```

That estimate is optimistic in three ways. It assumes no task fails and needs a second pass,
which is false. It assumes no task is blocked on a credential, when 219 of the 1000 carry a
`Needs` line that is not `nothing`. And it ignores verification, which roughly doubles the cost
per task if done properly, because the verifier is a second agent doing real work.

Realistic figure with verification and a 30% rework rate: **roughly 25 to 40 days** of
continuous fleet operation.

## What this means

Finishing all 1000 in a single session is not possible, and any report claiming otherwise
would be false. The honest framing is:

1. The **catalog** is complete and is a finished deliverable in its own right.
2. The **execution engine** is complete: scaffolding, model routing, disk safety, collision-aware
   queueing, external run logging, adversarial verification, and a second execution channel.
3. **Execution is a continuous process**, not a session. The engine exists so it can be resumed
   at any time by anyone, including a fresh agent with no memory of this session.

## How to resume

```bash
cd ~/Projects/thousand
python3 tools/report.py                      # verified status, from exit codes
python3 tools/taskqueue.py status                # what is left
python3 tools/taskqueue.py next -n 6 --no-gpu    # pick a non-contending wave
python3 tools/taskqueue.py briefs TASK-ID ...    # full specs for dispatch
```

Then dispatch builders with `BUILDER_BRIEF.md`, verify with `VERIFIER_BRIEF.md`, and push
throughput through the second channel with:

```bash
python3 tools/codex_dispatch.py wave --tasks A-001,B-002 --slugs slug-a,slug-b --max 2
```

## Which 1000 are worth finishing

Most of them are not, and the scores exist to say which. A reasonable stopping rule:

- Build everything with priority above 20 and `Needs: nothing`. That is 56 tasks and captures
  most of the value per hour.
- Build the 146 tasks scoring `$:4` or `$:5` if revenue is the goal.
- Build from the 320 `CV:5` tasks if the job search is the goal, since a strong portfolio is a handful
  of excellent repositories rather than hundreds of thin ones.
- Treat the rest as a reference library. A catalog of 1000 good ideas has standalone value as
  something to draw from, and shipping all of it was never the point of writing it down.
