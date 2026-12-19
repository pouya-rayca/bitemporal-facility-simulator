from facilityreplay.audit import audit, conflicts
from facilityreplay.model import analyze


def test_boundaries():
    slots = {
        key: {"resources": ["r"], "start": a, "end": b}
        for key, a, b in [("A", 1, 4), ("B", 4, 6), ("C", 3, 5)]
    }
    assert [(r["start"], r["end"]) for r in conflicts(slots)] == [(3, 4), (4, 5)]


def test_exhaustive_cutoffs():
    d = {
        "events": [
            [str(i), "amount", str(i % 3), i, 12 - i, 10 * i] for i in range(10)
        ],
        "queries": [[i, j] for i in range(13) for j in range(13)],
    }
    r = analyze(d)
    assert all(row["agrees"] for row in audit(d, r))
    r["snapshots"][0]["balance_cents"] = 99
    assert audit(d, r)[0]["balance_delta"] == 99
