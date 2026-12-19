# Facility replay · What could the agent have known?

An operator reports a double booking and an unpaid balance of 20,000 cents. A reviewer opens the same day's ledger and sees a free operator and a balance of 15,000 cents. Both have read the record correctly. The reviewer has seen two revisions that arrived after the operator made the decision.

This repository reconstructs the evidence available to each person. It combines a two-clock SQLite ledger, a resource calendar and an optimal stopping experiment. Together they let an evaluator separate three questions. Was the answer supported when the agent gave it? Could the requested job fit on the schedule? Would waiting for a correction have justified the delay?

[Run the study](#run-the-study) · [Walk the ledger](#walk-the-ledger) · [Find a slot](#when-can-the-team-work-together) · [Price the delay](#when-should-the-agent-wait) · [Diagnose a discrepancy](#diagnose-a-discrepancy)

## A grading error you can reproduce

In a [seeded ledger experiment](examples/experiment.json), replacing every historical view with the final recorded history changed **69 of 231 balances**. The largest absolute difference was 18,800 cents. A separate replay of the correctly filtered history, with event order reversed, agreed at every cutoff.

The financial values are synthetic. The important measurement is how often a change in the grader's information changes the answer while the question about the past stays fixed.

```mermaid
sequenceDiagram
    participant A as Agent
    participant L as Facility ledger
    participant R as Reviewer
    A->>L: Effective 6, known through 6
    L-->>A: Conflict and 20000 cents
    Note over L: Tick 7 records a booking change
    Note over L: Tick 9 records an earlier payment correction
    R->>L: Effective 6, known through 9
    L-->>R: No conflict and 15000 cents
    R->>L: Replay the original knowledge cutoff
    L-->>R: Conflict and 20000 cents
```

An evaluation record needs both clocks. **Effective time** says which version applies to the question. **Recording time** says when that version entered the system. There is also a booking's start and end inside its payload. A reservation for ticks 20 through 25 can already appear in the ledger at tick 1. Treating the booking start as its publication time would hide useful information.

## Run the study

Use Python 3.11 or 3.12 from the repository root. The command-line replay works locally. The extras below also install the dependencies for the test suite and optional experiment service.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test,service]'
facility-replay examples/input.json
python -m facilityreplay.experiment
python -m pytest -q
```

Compare the first output with [the five-query report](examples/report.json). Each entry in `snapshots` contains the visible booking and amount maps plus their balance. The corresponding position in `audit` contains the original query, an agreement flag, a balance difference and a list of shared-resource conflicts. Those checks answer different questions. Two reconstructions can agree perfectly that the bookings conflict.

The second command regenerates the [cutoff experiment](facilityreplay/experiment.py). Seed 83 creates 24 original amount records and eight later adjustments. Each adjustment shares the effective tick of the amount it corrects. For recording cutoffs 0 through 20, the experiment evaluates every effective tick from zero through the recording cutoff, giving 1 + 2 + … + 21 = 231 queries. The deliberately leaky comparison sets every recording cutoff to 100. Its first divergence already occurs at the pair [0, 0].

## Walk the ledger

Open the [input](examples/input.json) beside this table. Each event is a six-element array consisting of an event ID, a kind, a logical key, an effective tick, a recording tick and a payload. The event ID identifies a particular revision. The pair of kind and key identifies the record being revised.

| Event | Effective | Recorded | Change |
|---|---:|---:|---|
| r1 | 1 | 1 | Book `scope-a` and the operator for [20, 25) under `s1` |
| r2 | 1 | 1 | Record a fee of 30,000 cents |
| r3 | 2 | 2 | Record a payment of −10,000 cents |
| r4 | 5 | 5 | Reserve `scope-a` for repair during [19, 28) |
| r5 | 6 | 7 | Move `s1` to `scope-b` and the operator during [30, 32) |
| r6 | 2 | 9 | Replace the payment with −15,000 cents |

The input also delivers r3 twice. The second delivery has the same ID and normalized contents, so it leaves the balance unchanged. Reusing an ID with different contents fails the transaction. Two distinct event IDs claiming the same logical key and both timestamps also fail. This keeps ambiguous revisions from acquiring a winner by accident of arrival order.

### Four views of a correction

At [6, 6], r5 already applies by effective time but cannot yet be seen. The original booking intersects the repair on `scope-a` for five ticks. At [6, 7] the operator's booking moves and the conflict disappears. At [6, 9] r6 replaces the earlier payment. The new balance is 30,000 − 15,000 = 15,000 cents. Adding both payment values would count one payment twice.

Move the effective clock back to 3 while leaving knowledge at 9. The corrected payment still applies, since its effective tick is 2. Neither the repair nor the booking change applies. This last query is especially useful for detecting code that globally sorts by recording time and picks the last row.

[Follow the sensitivity analysis](RESEARCH.md) to freeze one clock and vary the other. The extra cutoff at tick 8 provides a quiet interval in which the answers should remain unchanged.

## The order of operations matters

The [SQLite implementation](facilityreplay/model.py) first filters on both clocks. For each kind and logical key, it ranks the surviving rows by effective time descending, then recording time descending. It selects the winner before discarding null payloads.

```mermaid
flowchart TD
    E[Event batch] --> V{Valid batch?}
    V -->|No| R[Roll back batch]
    V -->|Yes| L[Append revisions]
    L --> F[Filter by both clocks]
    F --> K[Rank by key]
    K --> N{Null winner?}
    N -->|Yes| D[Omit record]
    N -->|No| M[Materialize visible values]
    M --> B[Sum signed cents]
    M --> C[Sweep resource conflicts]
```

A null payload withdraws a record. If the query drops nulls before ranking, a cancelled reservation can reappear. Try a cancellation whose effective date precedes its arrival. The following example changes only the knowledge cutoff.

```python
from facilityreplay.model import Store

ledger = Store()
ledger.ingest(
    [
        ["a", "amount", "fee", 1, 1, 30000],
        ["b", "amount", "fee", 3, 5, None],
    ]
)
assert ledger.snapshot(3, 4)["balance_cents"] == 30000
assert ledger.snapshot(3, 5)["balance_cents"] == 0
assert ledger.snapshot(2, 5)["balance_cents"] == 30000
ledger.db.close()
```

The [independent audit](facilityreplay/audit.py) scans events in Python and keeps the greatest visible timestamp pair for each key. It compares complete maps with the SQL result. A zero balance difference alone would miss two offsetting errors. The [methods note](docs/methods.md) and [model tests](tests/test_model.py) cover restatement, rollback and out-of-order ingestion.

## When can the team work together?

The [calendar engine](engines/main.go) answers a scheduling question that the balance cannot resolve. Supply a planning interval, a duration and the exact resources the job needs. Use Go 1.22 or later.

```sh
go run ./engines < examples/input.json
go run ./engines -resources operator -start 20 -end 25 -duration 2 < examples/input.json
go run ./engines -resources operator,scope-a -start 20 -end 25 -duration 2 < examples/input.json
go test ./engines
```

```mermaid
flowchart TD
    A[Visible bookings] --> B[Clip to horizon]
    C[Required resources] --> B
    B --> D[Group endpoints by tick]
    D --> E{Any blockers?}
    E -->|No| F[Count starts in free span]
    E -->|Yes| G[Report revision IDs]
```

With the operator alone, the query at [6, 6] has no valid start in [20, 25). At [6, 7] the entire interval becomes available. A two-tick job can start at 20, 21, 22 or 23. These four possibilities overlap. At most two such jobs can run sequentially inside the interval. Add `scope-a` to the requirement and the repair still blocks every start.

For a free span of length L and duration D, the count is max(0, L − D + 1). Half-open intervals allow an arriving booking to start exactly when another ends. Changes sharing a timestamp must be processed together before testing availability.

The [default calendar](engines/result.json) uses every resource name from the input as a public catalog. If discovering an instrument's existence is itself part of the task, set `-resources` explicitly. Otherwise even the catalog can reveal future information. See the [calendar design](docs/advanced-engine.md) and [endpoint tests](engines/main_test.go).

## When should the agent wait?

![Optimal value declines from 4.8 to zero as waiting becomes costly. Expected delays change from 2.2 ticks to one tick to zero.](figures/decision-delay.svg)

The [stopping experiment](stopping/README.md) fixes effective time at 6 and offers a choice between accepting a reservation, declining it or waiting for the next update. Four possible histories share the initial observation. Reassignment has probability 0.6. A payment correction has conditional probability 0.8 after reassignment and 0.2 otherwise.

```mermaid
flowchart TD
    A[Tick 6, busy] -->|0.4| B[Tick 7, busy]
    A -->|0.6| C[Tick 7, free]
    B --> D[Decline]
    C --> E{Wait for payment?}
    E -->|Stop now| F[Reserve with expected value 5.2]
    E -->|Wait two ticks| G[Inspect balance at tick 9]
    G -->|Corrected| H[Reserve for 10]
    G -->|Unchanged| I[Decline for zero]
```

Only the operator is required. An eligible reservation earns 10 utility units. An ineligible one loses 14. Declining gives zero. At tick 7 with the operator free, accepting immediately is worth 0.8 × 10 − 0.2 × 14 = 5.2. Waiting two ticks is worth 8 − 2c, where c is the cost per tick. The two options tie at c = 1.4.

At a cost of one, the best policy waits one tick, declines if the operator remains busy and otherwise waits two more ticks. Its value is −1 + 0.6 × (8 − 2) = **2.6**. A grader revealing the final records at the start would allow 0.48 × 10 = **4.8**. That gap is the advantage of hindsight in this setup.

Use Node.js 22 or later alongside the Python environment to regenerate the [policy tree](stopping/results.json).

```sh
python -m stopping.scenarios > observations.json
node stopping/study.mjs observations.json > decisions.json
node --test stopping/*.test.mjs
```

The [decision engine](stopping/policy.mjs) groups histories by all observations received so far. Collapsing groups solely because their latest observations agree can erase information the agent remembers. The study assumes known probabilities and passive observations. Changing a booking in response to an agent's decision would require a model of how that action changes later records.

### Check whether the policy sees too much

The [study implementation](stopping/) keeps complete worlds for scoring, while the decision rule receives only the observation history at each cutoff. The [enumeration test](stopping/policy.test.mjs) compares the computed optimum with all 27 combinations of early decisions. This is a useful check on the recursion even when the expected utility of a few representative paths looks right.

A second check freezes the data but changes the price of an observation. At zero cost, the agent can afford every informative update and reaches the hindsight value of 4.8. At a cost of two, waiting for the booking update remains worthwhile but another two ticks for payment would cost four units. Reserving immediately when the operator becomes available now wins. At a cost of four, even the first update costs more than its expected benefit, so the agent declines at the initial cutoff. The unit of cost is elapsed time, which is why the second gap weighs twice as much as the first.

## Diagnose a discrepancy

| Symptom | First check |
|---|---|
| A correction appears early | Inspect both cutoffs before the ranking operation |
| A cancelled slot reappears | Check whether null revisions survived through ranking |
| A booking appears twice | Compare event IDs, logical keys and exact normalized payloads |
| A free interval disappears at an endpoint | Inspect simultaneous starts and ends and the required resource list |
| A report agrees on cents but differs on ownership | Compare the full maps in the audit |

For a second numerical check, run `bash scripts/check.sh` with the tools in the [verification guide](docs/verification.md). The [Rust calculation](native/check.rs) recomputes balance summaries from [projected rows](facilityreplay/reference.py). The sum across snapshots is a diagnostic checksum. Summing the repeated snapshots as revenue would count the same fee several times. Both calculations share the projection, so use the independent event audit to investigate visibility defects.

For repeated experiments, follow the [service guide](docs/operations.md) and [transaction model](docs/architecture.md). A run ID fixes the series and input. Replaying a request returns its stored receipt. Changing a cutoff requires a new run ID. Keep the service's persistent experiment database separate from the in-memory ledger constructed for each calculation.

The [test suite](tests) and [experiment design](docs/experiment.md) describe the checks behind these examples. This is a single-facility research simulator. It intentionally retains conflicts for diagnosis. Its synthetic results establish behavior on the supplied cases and provide no estimate of real scheduling performance.

The code and documentation include AI assistance. The ledger, audit, experiment and Rust calculation are specific to this project. The run service, Go batch client and Java comparison utility share a design with other repositories in the portfolio.
