# Task rotation, waves, and coming back

Work here moved in waves: a batch of tasks dispatched to parallel agents, then a pass over what
the wave left behind. The run log shows the shape of that clearly, because a project that took one
pass and a project that took several are distinguishable in it.

{{projects_rerun}} of {{projects_total}} projects have more than one recorded run. The project with
the most is {{most_run_project}}. Runs cluster hard by day rather than spreading evenly, which is
what dispatching in waves looks like from the log: the heaviest day is {{busiest_day}}.

{{rerun_table}}

## First attempts mostly pass, and that is a warning

{{first_attempt_rate}} of projects passed on their earliest recorded run. Read alone, that number
flatters the fleet. Read next to the hardening pass, where an independent reviewer found
{{hardening_defects}} real defects across {{hardening_projects}} projects that had already passed
their own verify command, it says something different: a first attempt passing is evidence about
the verify command, not about the work.

The rotation that follows from this is a second pass whose job is to attack, not to extend.

## Returning to a stranded wave

{{wave_recovery_rows}} project notes in the state table describe work a wave left stranded and a
later pass finished: a package complete with no verify script, a README a run behind the code, a
missing import an interrupted agent never wrote. {{projects_recovered}} projects have a failing
first run and a passing last one.

Stranded work is the normal cost of dispatching in waves, and it is recoverable as long as two
things hold: the agent committed early, and the run log names what state the project was in when
its agent stopped.

## What to copy

- Dispatch a wave, then rotate back over the same wave before dispatching the next one.
- Treat a first-pass green as unverified. Budget a second agent whose task is to break it.
- Have the builder commit after each working piece. Agent death is routine, and an uncommitted tree is the only thing that gets lost.
- Keep a per-project run history rather than a current status. The history is what tells you a project was passing, then was not.
