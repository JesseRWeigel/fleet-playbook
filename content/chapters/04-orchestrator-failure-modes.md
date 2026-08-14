# Orchestrator failure modes

These are the ways the orchestration itself failed, as opposed to the ways individual projects
did. Each one is recorded in the fleet's own correction notes, {{state_corrections}} of them, and
each one changed how the fleet was run afterwards. The operating rules file carries
{{traps_recorded}} further entries of the same kind, each written the day it cost somebody an
afternoon.

## Agents die in groups

{{agent_death_finding}}

They shared a provider account, so they shared a limit, and the limit arrived for all of them at
once. Most of the work was recoverable because it sat in working trees the host could still reach
and the verify commands could be run from outside the agent. The rule that follows is to commit
after each working piece rather than at the end, and to treat a whole wave dying as a routine
event with a recovery path rather than an incident.

## A pass recorded mid-session is not a pass

{{mid_session_pass_finding}}

The external log caught it, and this is the failure that log exists for. Re-running the verify
command from the host found a real defect in a project that had already reported green.

## A channel that cannot reach the network fails silently at the last step

{{sandbox_finding}}

The work completed, the local commit existed, and the step that would have made it visible was
the one that could not run. Sandboxed channels need their unreachable steps named in the
dispatcher prompt and moved to the host, otherwise every task in that channel finishes at a point
short of done and nobody notices which point.

{{runs_without_repo}} of {{runs_total}} runs carry no repository url at all, which is the same
gap seen from the log side.

## Blocking is a first-class outcome

The fleet's rule is that an agent short of a credential, a paid service, or a decision only the
operator can make writes a blocked note and stops. {{state_blocked_rows}} tasks sit there:

{{blocked_table}}

The alternative, an agent building a degraded substitute and calling it complete, is worse than an
empty row, because the substitute passes review and the missing capability is discovered later by
whoever depends on it.

## What to copy

- Assume the whole wave can die at once. Commit early, and keep recovery a host-side operation.
- Re-verify at session end, from outside the agent.
- Name each channel's unreachable steps up front, and move them to the host.
- Make blocked a legitimate terminal state with a named unblocker, and read those rows before dispatching more work.
