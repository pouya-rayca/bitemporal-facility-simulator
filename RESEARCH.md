# When should a correction change an agent’s grade?

[Project overview](README.md) · [Baseline report](examples/report.json) · [Method notes](docs/methods.md) · [Model tests](tests/test_model.py)

## Freeze the effective clock

An agent reports an instrument conflict and an outstanding balance of 20,000 cents. Both are defensible answers at knowledge tick 6. The [event history](examples/input.json) contains two later revisions that change what an auditor sees when looking back at the same effective tick.

| Effective tick | Knowledge through | Start of booking s1 | Balance in cents | Conflict count | Replay agrees |
|---:|---:|---:|---:|---:|---|
| 6 | 6 | 20 | 20,000 | 1 | Yes |
| 6 | 7 | 30 | 20,000 | 0 | Yes |
| 6 | 8 | 30 | 20,000 | 0 | Yes |
| 6 | 9 | 30 | 15,000 | 0 | Yes |

Revision r5 changes the booking at effective tick 6, but the system first records it at tick 7. Revision r6 corrects an earlier payment at effective tick 2 and enters the ledger at tick 9. The quiet interval at tick 8 is a useful control. Advancing a cutoff past no relevant event should leave both answers unchanged.

```mermaid
sequenceDiagram
    participant A as Agent
    participant L as Ledger
    participant G as Grader
    A->>L: Query effective 6 as known at 6
    L-->>A: Conflict and 20000 cents
    Note over L: Booking moves at recording tick 7
    Note over L: Payment corrected at recording tick 9
    G->>L: Replay effective 6 as known at 6
    L-->>G: Conflict and 20000 cents
```

## Reproduce the comparison

After [installing the project](README.md#run-the-study), run this block from the repository root. It works on copies of the synthetic fixture and leaves the original files unchanged.

```sh
python - <<'PYTHON'
import json
from copy import deepcopy
from pathlib import Path
from facilityreplay.model import analyze
from facilityreplay.audit import audit

data = json.loads(Path("examples/input.json").read_text())
for knowledge in (6, 7, 8, 9):
    d = deepcopy(data)
    d["queries"] = [[6, knowledge]]
    result = analyze(d)
    record = result["snapshots"][0]
    checks = audit(d, result)[0]
    print(knowledge, record["slot"]["s1"]["start"], record["balance_cents"],
          len(checks["conflicts"]), checks["agrees"])
PYTHON
```

## Turn this into a grading assertion

Persist the effective tick, recording cutoff, log revision and resource identifiers with the agent’s answer. Replay that view before reviewing any later correction. If the task explicitly asks for a retrospective balance, supply the later knowledge cutoff as part of the task.

Agreement between two replay implementations supports their internal consistency. It gives no evidence that the source log contains all real events. In the [synthetic stress test](examples/experiment.json), the replay paths agree at all 231 cutoffs while the naive balance is wrong at 69.

For availability questions, use the [calendar intersection engine](docs/advanced-engine.md). Moving s1 can free the operator while leaving scope-a under repair.

## Trace the calculation

[Model](facilityreplay/model.py) · [Audit](facilityreplay/audit.py) · [Audit tests](tests/test_audit.py) · [Controlled experiment](facilityreplay/experiment.py)

## Related experiment

[Optimal stopping with delayed ledger updates](stopping/README.md)

A [four-scenario decision tree](stopping/results.json) compares immediate decisions, optimal stopping and hindsight. With a waiting cost of one utility unit per tick, the best policy earns 2.6. A grader that reveals final records early would allow 4.8.
