# When a local model beats a hosted one

Three answers came out of this fleet, and only one of them is about price.

## Price, measured on one card and one workload

{{breakeven_finding}}

The comparison holds only for the model, the card, and the tariff it was measured on, and it moves
once the machine's idle hours are charged to the work rather than treated as free:

{{standby_finding}}

Both readings are defensible and they disagree, so the honest statement is that break-even is a
function of an accounting choice you have to make explicitly. A local model wins on price for bulk
generation at volume, on hardware that is already busy, against a mid tier hosted model. It loses
against the cheapest hosted tiers, which are priced below the electricity.

## Privacy, where hosted is not an option at any price

{{local_privacy_finding}}

This is the strongest case for local inference and it has nothing to do with cost. When the input
is a full log of someone's machine, a family medication list, or private correspondence, the
hosted option is not a cheaper or more expensive version of the same thing. It is a different
thing that ships the data off the box.

## Reproducibility, where local gives you the knobs

Running the model yourself is what makes determinism measurable at all, since you control loading,
caching, and sampling. This fleet measured what that buys and what it costs:

{{determinism_finding}}

Temperature zero was not reproducible either, and the mechanism turned out to be prefix cache
reuse rather than sampling. Neither result is available through an endpoint that will not tell you
when it evicted your prefix.

## What to copy

- Route bulk classification, labelling, and code generation at volume to a local model. Route planning and final review to the strongest model you have.
- Decide the standby accounting question before quoting any break-even figure.
- Treat privacy as a routing constraint rather than a preference, and write it into the rules file.
- If you need determinism, you need control of the runtime.
