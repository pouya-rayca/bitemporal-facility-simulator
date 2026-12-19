"""Reconstruct the ledger in Python from visible revisions without issuing SQL. Sweep resource intervals in start order, expiring reservations at their end tick. The report lists each conflicting pair separately for each shared resource."""

from collections import defaultdict


def reference(events, t, r):
    chosen = {}
    for _, kind, key, v, seen, payload in events:
        if v > t or seen > r:
            continue
        name = kind, key
        if name not in chosen or (v, seen) > chosen[name][:2]:
            chosen[name] = (v, seen, payload)
    state = {"amount": {}, "slot": {}}
    for (kind, key), (_, _, payload) in chosen.items():
        if payload is not None:
            state[kind][key] = payload
    state["balance_cents"] = sum(state["amount"].values())
    return state


def conflicts(slots):
    resources = defaultdict(list)
    for name, slot in slots.items():
        for resource in slot["resources"]:
            resources[resource].append((slot["start"], slot["end"], name))
    for resource in sorted(resources):
        active = {}
        for start, end, name in sorted(resources[resource]):
            active = {k: v for k, v in active.items() if v > start}
            for prior, stop in active.items():
                yield {
                    "resource": resource,
                    "records": [prior, name],
                    "start": start,
                    "end": min(end, stop),
                }
            active[name] = end


def audit(data, result):
    checks = []
    for query, observed in zip(data["queries"], result["snapshots"], strict=True):
        expected = reference(data["events"], *query)
        checks.append(
            {
                "query": query,
                "agrees": observed == expected,
                "conflicts": list(conflicts(expected["slot"])),
                "balance_delta": observed["balance_cents"] - expected["balance_cents"],
            }
        )
    return checks
