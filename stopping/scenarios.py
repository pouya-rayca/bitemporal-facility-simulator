"""Translate alternate recording histories to an agent's observable state."""

import json
from itertools import pairwise, product
from pathlib import Path

from facilityreplay.model import Store


def history(events, *, effective, clocks):
    if not clocks or any(a >= b for a, b in pairwise(clocks)):
        raise ValueError("Recording cutoffs must increase")
    store = Store()
    try:
        store.ingest(events)
        return [store.snapshot(effective, clock) for clock in clocks]
    finally:
        store.db.close()


def occupied(snapshot, resources, start, end):
    return any(
        item["start"] < end
        and start < item["end"]
        and not resources.isdisjoint(item["resources"])
        for item in snapshot["slot"].values()
    )


def scenarios():
    """Correlate a booking update and a payment correction in four possible worlds."""
    path = Path(__file__).resolve().parents[1] / "examples/input.json"
    baseline = json.loads(path.read_text())["events"]
    clocks = [6, 7, 9]
    worlds = []
    for moved, corrected in product([False, True], repeat=2):
        excluded = set()
        if not moved:
            excluded.add("r5")
        if not corrected:
            excluded.add("r6")
        events = [row for row in baseline if row[0] not in excluded]
        snapshots = history(events, effective=6, clocks=clocks)
        observations = [
            [
                int(occupied(view, {"operator"}, 20, 25)),
                view["balance_cents"],
            ]
            for view in snapshots
        ]
        busy, balance = observations[-1]
        # Only the operator is needed. The scope outage is irrelevant.
        allowed = not busy and balance <= 15000
        # The correction is more likely after an operator reassignment.
        probability = (0.6 if moved else 0.4) * (
            (0.8 if moved else 0.2) if corrected else (0.2 if moved else 0.8)
        )
        worlds.append(
            {
                "probability": probability,
                "observations": observations,
                "utilities": {"reserve": 10 if allowed else -14, "decline": 0},
            }
        )
    return {"clocks": clocks, "worlds": worlds}


if __name__ == "__main__":
    print(json.dumps(scenarios(), indent=2))
