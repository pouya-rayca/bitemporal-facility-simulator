"""Transactional bitemporal record store."""

import json
import sqlite3

SCHEMA = """
CREATE TABLE event (
 eid TEXT PRIMARY KEY, kind TEXT, name TEXT, valid INTEGER,
 recorded INTEGER, payload TEXT,
 UNIQUE(kind,name,valid,recorded)
);
CREATE INDEX cutoff ON event(kind,name,valid DESC,recorded DESC);
"""
SNAPSHOT = """
WITH ranked AS (
 SELECT *,row_number() OVER (
  PARTITION BY kind,name ORDER BY valid DESC,recorded DESC
 ) AS position
 FROM event WHERE valid <= ? AND recorded <= ?
)
SELECT kind,name,payload FROM ranked
WHERE position=1 AND payload!='null' ORDER BY kind,name
"""


def normalize(event):
    eid, kind, key, t, r, p = event
    if not all(isinstance(s, str) and s for s in (eid, key)) or kind not in (
        "amount",
        "slot",
    ):
        raise ValueError("invalid event header")
    if type(t) != int or type(r) != int:
        raise ValueError("clocks must be integers")
    if p is not None:
        if kind == "amount" and type(p) != int:
            raise ValueError("amount must be integer cents")
        if kind == "slot":
            resources = p["resources"]
            if (
                not isinstance(resources, list)
                or not resources
                or not all(isinstance(i, str) and i for i in resources)
                or len(resources) != len(set(resources))
            ):
                raise ValueError("bad resources")
            if (
                type(p["start"]) != int
                or type(p["end"]) != int
                or p["end"] <= p["start"]
            ):
                raise ValueError("bad interval")
    return eid, kind, key, t, r, json.dumps(p, sort_keys=True, allow_nan=False)


class Store:
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(SCHEMA)

    def ingest(self, events):
        with self.db:
            for item in events:
                row = normalize(item)
                prior = self.db.execute(
                    "SELECT * FROM event WHERE eid=?", (row[0],)
                ).fetchone()
                if prior == row:
                    continue
                if prior:
                    raise ValueError("conflicting event ID")
                try:
                    self.db.execute("INSERT INTO event VALUES (?,?,?,?,?,?)", row)
                except sqlite3.IntegrityError as e:
                    raise ValueError("ambiguous revision") from e

    def snapshot(self, effective, known):
        if type(effective) != int or type(known) != int:
            raise ValueError("invalid cutoff")
        snapshot = {"slot": {}, "amount": {}}
        for kind, key, raw in self.db.execute(SNAPSHOT, (effective, known)):
            snapshot[kind][key] = json.loads(raw)
        snapshot["balance_cents"] = sum(snapshot["amount"].values())
        return snapshot


def analyze(data):
    store = Store()
    try:
        store.ingest(data["events"])
        return dict(snapshots=[store.snapshot(*q) for q in data["queries"]])
    finally:
        store.db.close()
