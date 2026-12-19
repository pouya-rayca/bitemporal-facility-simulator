# Reconstructing shared-facility schedules as an agent saw them

[![Tracked source bytes by language, including tests](docs/source-bytes.svg)](#implementation-map)

A correction posted on Friday can change the balance attributed to Monday. A reviewer replaying Monday’s task needs to know whether the agent could have seen it. The simulator carries both timestamps through every revision.

Replay a shared instrument ledger in SQLite with independent effective and recording times. The package runs as a Python command or as a local experiment service. The included study uses synthetic examples.

```mermaid
flowchart LR
    A["Raw revisions"]
    B["Two clock filters"]
    C["Latest visible version"]
    D["Resource sweep"]
    E["Independent ledger replay"]
    A --> B --> C --> D --> E
```

## Additional analysis

**[When can the entire team work together?](docs/advanced-engine.md)**

The [Go calendar engine](engines/main.go) identifies every interval where a specified set of resources is jointly available. It runs directly against the event log. An agent can therefore be graded on whether a proposed reservation was possible at its knowledge cutoff.

```sh
go run ./engines < examples/input.json
```

[Go implementation](engines/main.go) · [Test cases](engines/main_test.go) · [Example result](engines/result.json)

## Implementation map

The chart counts bytes in tracked source and test files by extension. It excludes data, documentation, lockfiles and workflow configuration. Rebuild it from the repository root with `python scripts/source_bytes.py` after staging new files. GitHub Linguist uses its own classification rules.

| Language | Module | Responsibility |
| --- | --- | --- |
| Python | [Model](facilityreplay/model.py) · [FastAPI](facilityreplay/service.py) | Research computation and experiment API |
| Go | [Batch client](cmd/batch/batch.go) | Concurrent submissions with ordered receipts |
| Rust | [Independent calculation](native/check.rs) | Recompute selected measurements from tabular observations |
| Java | [Comparison utility](native/Compare.java) | Validate keys and numerical tolerances |
| SQL | [SQLite schema](facilityreplay/schema.sql) | Transactional storage and windowed comparisons |
| Shell | [Verification script](scripts/check.sh) | Build and run the cross-language checks |

## Run the study

Use Python 3.11 or 3.12 from the repository root.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test,service]'
facility-replay examples/input.json
python -m facilityreplay.experiment
python -m pytest -q
```

The first command after installation reads [this input](examples/input.json) and writes a JSON report to standard output. The second runs the [controlled study](facilityreplay/experiment.py). Compare your output with the [reference report](examples/report.json) and [recorded experiment](examples/experiment.json). Minor floating-point differences can occur across numerical libraries.

## What to look for

The two replays agreed at all 231 cutoff pairs. Ignoring recording time produced 69 incorrect balances.

Apply the visibility predicates before ranking revisions. Rank tombstones alongside other values and discard them only after selecting the winning revision. Reversing those operations can resurrect a cancelled reservation.

## Read the implementation

| Question | Start here |
| --- | --- |
| Which assumptions drive the result? | [Derivation, worked example and failure modes](docs/methods.md) |
| What does the estimator actually compute? | [Core implementation](facilityreplay/model.py) and [audit](facilityreplay/audit.py) |
| Which checks are independent? | [Verification protocol](docs/verification.md) and [Rust computation](native/check.rs) |
| How are runs stored and compared? | [Architecture and transaction model](docs/architecture.md) |
| How do I replay a batch? | [Operator guide](docs/operations.md) |
| How do I challenge the assumptions? | [Tests](tests) and [experiment design](docs/experiment.md) |

## Scope and provenance

Use this simulator to test agent answers against historical snapshots. It is an in-memory reference for a single facility. Conflicting bookings are retained so the evaluator can diagnose them. The example uses synthetic data. Its results are a check on the implementation and carry no empirical performance claim.

This research prototype includes AI-assisted code and documentation. The model, audit, experiment and Rust calculation are specific to this project. The local run service, Go client and Java comparison utility follow a shared implementation across the portfolio so each repository can run independently.
