import pytest

from facilityreplay.model import Store

event = ["a", "amount", "x", 1, 2, 100]


def test_restatement():
    s = Store()
    s.ingest(
        [event, event, ["b", "amount", "x", 1, 4, 50], ["c", "amount", "x", 3, 3, None]]
    )
    assert [
        s.snapshot(*q)["balance_cents"] for q in [(1, 1), (1, 2), (1, 4), (3, 4)]
    ] == [0, 100, 50, 0]


@pytest.mark.parametrize(
    "bad", [event[:-1] + [99], ["b"] + event[1:], event[:-1] + [False]]
)
def test_atomic(bad):
    s = Store()
    with pytest.raises(ValueError):
        s.ingest([event, bad])
    assert s.snapshot(9, 9)["balance_cents"] == 0


def test_out_of_order():
    s = Store()
    s.ingest([["b", "amount", "x", 2, 3, 200], event])
    assert s.snapshot(3, 3)["balance_cents"] == 200
