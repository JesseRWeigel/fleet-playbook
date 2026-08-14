# A verify command that cannot be faked

The default failure of an agent fleet is a verify command that passes on a broken implementation.
Everything below exists because that happened here, repeatedly, and each rule is the residue of a
specific incident.

The contract every agent in this fleet reads:

{{done_definition}}

{{verify_script_rate}} of projects converged on a single script at a known path, which is what
makes a fleet-wide check possible at all.

## A step that cannot run is a failure

{{skip_rule}}

A skipped check and a passing check are indistinguishable in a log a week later. If a dependency
is missing, exit nonzero and make the message name the install command.

## Break it on purpose, under three gates

A suite that has never been shown failing has not been shown to do anything. A sabotage counts
only if it applies to the source, changes a measured fingerprint, and only then is caught by the
tests. Guard code inverts the middle gate: disabling a check that nothing currently trips changes
no output, so the requirement becomes output unchanged and the suite failing anyway.

The middle gate is the one that fails quietly:

{{null_control_rule}}

## Split the builder from the verifier

{{verifier_rule}}

In this fleet that split found {{hardening_defects}} defects across {{hardening_projects}}
projects that had already passed their own verify command and been marked done.

## What to copy

- Digest every tracked file before and after a verify run. A verify that edits the tree can pass on a later run for reasons an earlier run created.
- Have verify read its own README and assert the Status section matches a real run.
- Ignore fenced code blocks when scanning prose. The pasted transcript will otherwise match your own scaffold markers.
- Plant a control credential in the privacy scan. A scanner that reads nothing is silent in exactly the way a clean tree is.
- Recompute one headline number by a route that shares no code with the thing that produced it.
