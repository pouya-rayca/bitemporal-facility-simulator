package main

import (
	"encoding/json"
	"os"
	"reflect"
	"slices"
	"testing"
)

func parse(t *testing.T, raw []byte) Index {
	t.Helper()
	var d Input
	if err := json.Unmarshal(raw, &d); err != nil {
		t.Fatal(err)
	}
	db, err := index(d.Events)
	if err != nil {
		t.Fatal(err)
	}
	return db
}
func TestFixture(t *testing.T) {
	raw, err := os.ReadFile("../examples/input.json")
	if err != nil {
		t.Fatal(err)
	}
	db := parse(t, raw)
	for _, x := range []struct{ known, starts, cents int64 }{{6, 0, 20000}, {7, 4, 20000}, {9, 4, 15000}} {
		r, err := schedule(db, []int64{6, x.known}, Horizon{20, 25, 2, []string{"operator"}})
		if err != nil || r.FeasibleStarts != x.starts || r.Cents != x.cents {
			t.Fatal(r, err)
		}
	}
}
func TestTombstone(t *testing.T) {
	db := parse(t, []byte(`{"events":[["c","slot","s",3,4,null],["o","slot","s",1,1,{"start":2,"end":8,"resources":["a"]}]]}`))
	r, err := schedule(db, []int64{4, 5}, Horizon{0, 10, 1, []string{"a"}})
	if err != nil || r.FeasibleStarts != 10 {
		t.Fatal(r, err)
	}
}
func TestHalfOpen(t *testing.T) {
	db := parse(t, []byte(`{"events":[["x","slot","a",1,1,{"start":1,"end":4,"resources":["a","b"]}],["y","slot","b",1,1,{"start":4,"end":6,"resources":["b"]}]]}`))
	r, err := schedule(db, []int64{1, 1}, Horizon{0, 9, 2, db.Resources})
	if err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(r.Earliest, &Window{6, 8}) || r.FeasibleStarts != 2 || !slices.Equal(r.Calendar[2].Events, []string{"y"}) {
		t.Fatal(r)
	}
}
func TestConflict(t *testing.T) {
	var d Input
	err := json.Unmarshal([]byte(`{"events":[["a","amount","x",1,1,1],["b","amount","x",1,1,2]]}`), &d)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := index(d.Events); err == nil {
		t.Fatal("ambiguous revision")
	}
}
