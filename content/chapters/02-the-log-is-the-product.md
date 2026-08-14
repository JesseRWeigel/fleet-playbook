# The external run log is the only record worth trusting

An agent reporting on its own work is reporting on its own intentions. The fix that carried this
fleet was small: a tool that takes the verify command, executes it itself, and appends the real
exit code, the wall clock, and the tail of the output to an append-only log. Agents never write to
that log directly.

The record it produced: {{runs_total}} runs over {{active_days}} active days inside a
{{span_days}} day span, {{runs_passed}} passing and {{runs_failed}} failing, a run pass rate of
{{run_pass_rate}}.

## What it caught that self-reports did not

{{projects_regressed}} projects have a passing run followed later by a failing one. That is the
whole argument for the log. A mid-session pass is a fact about a tree that no longer exists,
because the agent kept working after it, and in this fleet at least one of those agents then died
partway through a refactor. Re-running at the end of a session found a real defect in a project
already marked done.

{{projects_ending_failed}} project ends on a failing run and is shipped that way on purpose:
{{project_ending_failed_names}}. A record that cannot express "finished and still failing" is a
record that pushes people to relax an assertion instead.

## The human table drifts, and that is fine

The same fleet kept a hand-maintained state table. It lists {{state_verified_rows}} verified
projects while the log holds {{projects_total}}, and {{state_missing_projects}} projects with a
recorded run never made it into the table at all. The results write-up, written earlier, still
says {{results_verified_claim}}.

None of those documents is wrong to exist. They are summaries written at a moment, by an agent
with a context window, under concurrent appends from other agents. Give them a stated status of
convenience, name the log as authoritative in the same paragraph, and stop trying to keep them
correct.

## What to copy

- Log from the executor, never from the agent. The tool runs the command and records the exit code.
- Key the log on the project slug and keep every run. The sequence is where the useful signal is.
- Put the log outside the project repository. A repository can be rewritten by the agent working in it.
- Re-verify at the end of a session. A pass recorded mid-session is not evidence about what shipped.
