"""Detect accidental lookahead across an entire cutoff grid."""

import json
import random

from .audit import audit
from .model import analyze


def experiment():
    rng = random.Random(83)
    events = []
    for i in range(24):
        time = rng.randrange(16)
        amount = rng.randrange(-100, 101) * 100
        events.append(
            [f"original-{i}", "amount", str(i), time, time + rng.randrange(4), amount]
        )
        if i % 3 == 0:
            events.append(
                [f"adjust-{i}", "amount", str(i), time, time + 5, amount // 2]
            )
    rng.shuffle(events)
    grid = [[t, r] for r in range(21) for t in range(r + 1)]
    data = {"events": events, "queries": grid}
    valid = analyze(data)
    leaked = analyze({"events": events, "queries": [[t, 100] for t, r in grid]})
    replay = audit(data | {"events": events[::-1]}, valid)
    deltas = [
        b["balance_cents"] - a["balance_cents"]
        for a, b in zip(valid["snapshots"], leaked["snapshots"])
    ]
    return {
        "cutoffs": len(grid),
        "replay_mismatches": sum(not r["agrees"] for r in replay),
        "incorrect_balances": sum(v != 0 for v in deltas),
        "worst_absolute_error_cents": max(map(abs, deltas)),
        "first_error": next(q for q, v in zip(grid, deltas) if v),
    }


if __name__ == "__main__":
    print(json.dumps(experiment(), sort_keys=True, allow_nan=False, indent=2))
