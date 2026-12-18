# Experimental protocol

**Detect accidental lookahead across an entire cutoff grid**

Simulate a ledger with delayed postings and retrospective corrections. Compare correct snapshots with an intentionally faulty evaluator that filters only by effective time. Rebuild the correct state from shuffled events using a second implementation. The fraction of wrong balances describes this fixture only.

## Reproduction

```sh
python -m facilityreplay.experiment > reproduced.json
python -m pytest -q tests/test_experiment.py tests/test_audit.py
```

Run these commands from the repository root. The study constructs its own cases in [experiment.py](../facilityreplay/experiment.py). Editing the CLI example changes a separate run. Keep both inputs when reporting a discrepancy.

## Recorded observation

The two replays agreed at all 231 cutoff pairs. Ignoring recording time produced 69 incorrect balances.

[Inspect the recorded values](../examples/experiment.json). The numbers describe one scripted experiment. Signal strength, sampling scheme and input distribution constrain any extrapolation.

## A falsification exercise

Change the end of one booking to the exact start of another on the same instrument. The half-open intervals are adjacent and the conflict must disappear.

Keep the original file unchanged and write the altered data to `alternative.json`. Run the following comparison before inspecting any aggregate metric.

```sh
facility-replay examples/input.json > baseline.json
facility-replay alternative.json > alternative-report.json
diff -u baseline.json alternative-report.json
```

A nonzero diff exit status is expected when the output changes. Check which fields moved, whether the change propagated to the audit and whether it is consistent with the mechanism above.

## What to record in a replication

Include the exact Git revision, input, Python version, dependencies, random seed where applicable and both reports. Describe any excluded cases, changed denominators or unavailable metrics. Record a null result as carefully as a positive one.

Apply the visibility predicates before ranking revisions. Rank tombstones alongside other values and discard them only after selecting the winning revision. Reversing those operations can resurrect a cancelled reservation.
