# Reconstructing shared-facility schedules as an agent saw them

A correction posted on Friday can change the balance attributed to Monday. A reviewer replaying Monday’s task needs to know whether the agent could have seen it. The simulator carries both timestamps through every revision.

[Replicate the comparison](RESEARCH.md) · [Run locally](#run-the-study) · [Methods](docs/methods.md) · [Verification](docs/verification.md) · [Service guide](docs/operations.md)

## When should a correction change an agent’s grade?

At the same effective tick, one late update resolves a booking conflict and another changes the balance by **5,000 cents**. A grader can assign different verdicts to a fixed answer just by changing the knowledge cutoff. [See the sensitivity analysis →](RESEARCH.md)

## When is a delayed correction worth waiting for?

A [four-scenario decision tree](stopping/results.json) compares immediate decisions, optimal stopping and hindsight. With a waiting cost of one utility unit per tick, the best policy earns 2.6. A grader that reveals final records early would allow 4.8.

[Optimal stopping with delayed ledger updates](stopping/README.md) · [Study implementation](stopping/)

```mermaid
flowchart LR
    A["Raw revisions"]
    B["Two clock filters"]
    C["Latest visible version"]
    D["Resource sweep"]
    E["Independent ledger replay"]
    A --> B --> C --> D --> E
```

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

## [When can the entire team work together?](docs/advanced-engine.md)

The [Go calendar engine](engines/main.go) identifies every interval where a specified set of resources is jointly available. It runs directly against the event log. An agent can therefore be graded on whether a proposed reservation was possible at its knowledge cutoff.

```sh
go run ./engines < examples/input.json
```

[Go implementation](engines/main.go) · [Test cases](engines/main_test.go) · [Example result](engines/result.json)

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
