# Facility Replay

Replay a shared instrument ledger in SQLite with independent effective and recording times.

## Research question

What could an agent have known at a particular cutoff? Each event is a complete replacement for one logical record. A query supplies an effective time and a knowledge time. A SQLite window query filters both clocks before choosing the newest effective revision and breaking ties by recording time.

## Run an experiment

Use Python 3.11 or 3.12. The example runs locally without API keys or a network connection after installation.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
facility-replay examples/input.json
python -m pytest -q
```

[Input fixture](examples/input.json) · [Example output](examples/report.json) · [Implementation](facilityreplay/model.py)

## Data and interpretation

Each event lists an immutable ID, kind, logical key, effective tick, recording tick and payload. Integer ticks share a clock. A slot reserves all listed resources on a half-open interval. Signed integer amounts represent cents. Null withdraws a record. Reimporting an identical ID is safe. Ambiguous revisions fail the entire batch.

## Scope

Use this simulator to test agent answers against historical snapshots. It is an in-memory reference for a single facility. Conflicting bookings are retained so the evaluator can diagnose them. The example uses synthetic data. Its results are a check on the implementation and carry no empirical performance claim.

## Validation study

Audit scheduling conflicts and reconcile payments against an independent replay. Reconstruct the ledger in Python from visible revisions without issuing SQL. Sweep resource intervals in start order, expiring reservations at their end tick. The report lists each conflicting pair separately for each shared resource.

See the [analysis](facilityreplay/audit.py) and [regression cases](tests/test_audit.py). The command includes these results under `audit`.

## Reproduce the experiment

**Detect accidental lookahead across an entire cutoff grid**

Simulate a ledger with delayed postings and retrospective corrections. Compare correct snapshots with an intentionally faulty evaluator that filters only by effective time. Rebuild the correct state from shuffled events using a second implementation. The fraction of wrong balances describes this fixture only.

```sh
python -m facilityreplay.experiment
```

[Experiment code](facilityreplay/experiment.py) · [Recorded results](examples/experiment.json) · [Checks](tests/test_experiment.py)
