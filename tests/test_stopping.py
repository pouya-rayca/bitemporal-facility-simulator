import json
from pathlib import Path

import pytest

from stopping.scenarios import history, occupied, scenarios


def test_scenario_provenance():
    worlds = scenarios()
    assert worlds == json.loads(Path("stopping/worlds.json").read_text())
    assert all(w["observations"][0] == [1, 20000] for w in worlds["worlds"])
    assert sum(w["probability"] for w in worlds["worlds"]) == pytest.approx(1)


def test_half_open_interval():
    view = {"slot": {"x": {"resources": ["a"], "start": 10, "end": 15}}}
    assert not occupied(view, {"a"}, 15, 20)
    assert not occupied(view, {"a"}, 5, 10)
    assert not occupied(view, {"b"}, 10, 15)
    assert occupied(view, {"a"}, 14, 16)


def test_history_has_memory_of_deleted_bookings():
    slot = {"resources": ["a"], "start": 10, "end": 15}
    events = [["i", "slot", "x", 1, 2, slot], ["j", "slot", "x", 1, 3, None]]
    before, after = history(events, effective=1, clocks=[2, 3])
    assert before["slot"] == {"x": slot}
    assert after["slot"] == {}
    with pytest.raises(ValueError):
        history(events, effective=1, clocks=[3, 2])
