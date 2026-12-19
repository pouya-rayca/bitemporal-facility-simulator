// Command engines finds common availability windows under bitemporal revisions.
package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"math"
	"os"
	"reflect"
	"slices"
	"strings"
)

type Slot struct {
	Start     *int64   `json:"start"`
	End       *int64   `json:"end"`
	Resources []string `json:"resources"`
}
type Key struct{ Kind, Name string }
type Revision struct {
	ID              string
	Key             Key
	Valid, Recorded *int64
	Amount          *int64
	Slot            *Slot
}

func (r *Revision) UnmarshalJSON(data []byte) error {
	var values []json.RawMessage
	if err := json.Unmarshal(data, &values); err != nil {
		return err
	}
	if len(values) != 6 {
		return errors.New("need six event fields")
	}
	for i, v := range []any{&r.ID, &r.Key.Kind, &r.Key.Name, &r.Valid, &r.Recorded} {
		if err := json.Unmarshal(values[i], v); err != nil {
			return err
		}
	}
	if r.ID == "" || r.Key.Name == "" || r.Valid == nil || r.Recorded == nil {
		return errors.New("invalid event header")
	}
	switch r.Key.Kind {
	case "amount":
		return json.Unmarshal(values[5], &r.Amount)
	case "slot":
		if err := json.Unmarshal(values[5], &r.Slot); err != nil {
			return err
		}
		if r.Slot == nil {
			return nil
		}
		s := r.Slot
		if s.Start == nil || s.End == nil || *s.Start >= *s.End || len(s.Resources) == 0 {
			return errors.New("invalid slot")
		}
		slices.Sort(s.Resources)
		for i, name := range s.Resources {
			if name == "" || i > 0 && name == s.Resources[i-1] {
				return errors.New("empty or duplicate resource")
			}
		}
		return nil
	default:
		return errors.New("unknown event kind")
	}
}

type Input struct {
	Events  []Revision
	Queries [][]int64
}
type Version struct {
	Key             Key
	Valid, Recorded int64
}
type Index struct {
	Revisions map[Key][]Revision
	Keys      []Key
	Resources []string
}

func index(events []Revision) (Index, error) {
	seen := map[string]Revision{}
	versions := map[Version]string{}
	names := map[string]bool{}
	db := Index{Revisions: map[Key][]Revision{}}
	for _, r := range events {
		if prior, ok := seen[r.ID]; ok {
			if !reflect.DeepEqual(prior, r) {
				return Index{}, fmt.Errorf("conflicting duplicate %q", r.ID)
			}
			continue
		}
		seen[r.ID] = r
		v := Version{r.Key, *r.Valid, *r.Recorded}
		if prior, ok := versions[v]; ok {
			return Index{}, fmt.Errorf("ambiguous revisions %s and %s", prior, r.ID)
		}
		versions[v] = r.ID
		if _, ok := db.Revisions[r.Key]; !ok {
			db.Keys = append(db.Keys, r.Key)
		}
		db.Revisions[r.Key] = append(db.Revisions[r.Key], r)
		if r.Slot != nil {
			for _, resource := range r.Slot.Resources {
				names[resource] = true
			}
		}
	}
	for name := range names {
		db.Resources = append(db.Resources, name)
	}
	slices.Sort(db.Resources)
	for _, key := range db.Keys {
		slices.SortFunc(db.Revisions[key], func(a, b Revision) int {
			if *a.Valid < *b.Valid {
				return -1
			}
			if *a.Valid > *b.Valid {
				return 1
			}
			if *a.Recorded == *b.Recorded {
				return 0
			}
			if *a.Recorded < *b.Recorded {
				return -1
			}
			return 1
		})
	}
	return db, nil
}

// Find the last effective revision among those recorded at or before known.
func asOf(rows []Revision, effective, known int64) (Revision, bool) {
	lo, hi := 0, len(rows)
	for lo < hi {
		mid := lo + (hi-lo)/2
		if *rows[mid].Valid <= effective {
			lo = mid + 1
		} else {
			hi = mid
		}
	}
	for i := lo - 1; i >= 0; i-- {
		if *rows[i].Recorded <= known {
			return rows[i], true
		}
	}
	return Revision{}, false
}

type Window struct {
	Start int64 `json:"start"`
	End   int64 `json:"end"`
}
type Segment struct {
	Window
	Blocked []string `json:"unavailable_resources"`
	Events  []string `json:"blocking_revisions"`
}
type Availability struct {
	Query          []int64   `json:"cutoff"`
	Cents          int64     `json:"balance_cents"`
	Calendar       []Segment `json:"calendar"`
	Earliest       *Window   `json:"earliest_joint_slot"`
	FeasibleStarts int64     `json:"feasible_start_count"`
}
type Horizon struct {
	Start, End, Duration int64
	Names                []string
}
type Edge struct {
	Resource, ID string
	Delta        int
}

func activeKeys(m map[string]int) []string {
	a := []string{}
	for k, v := range m {
		if v > 0 {
			a = append(a, k)
		}
	}
	slices.Sort(a)
	return a
}
func schedule(db Index, q []int64, h Horizon) (Availability, error) {
	if len(q) != 2 {
		return Availability{}, errors.New("expected effective and knowledge cutoffs")
	}
	if h.End <= h.Start || h.Duration <= 0 || h.Start < 0 && h.End > math.MaxInt64+h.Start {
		return Availability{}, errors.New("invalid horizon or duration")
	}
	target := map[string]bool{}
	for _, name := range h.Names {
		if name == "" || target[name] || !slices.Contains(db.Resources, name) {
			return Availability{}, fmt.Errorf("duplicate or unknown resource %q", name)
		}
		target[name] = true
	}
	r := Availability{Query: q}
	changes := map[int64][]Edge{h.Start: nil, h.End: nil}
	for _, key := range db.Keys {
		row, ok := asOf(db.Revisions[key], q[0], q[1])
		if !ok {
			continue
		}
		if row.Amount != nil {
			value := *row.Amount
			if value > 0 && r.Cents > math.MaxInt64-value || value < 0 && r.Cents < math.MinInt64-value {
				return Availability{}, errors.New("ledger overflow")
			}
			r.Cents += value
		}
		if row.Slot == nil {
			continue
		}
		start, end := max(h.Start, *row.Slot.Start), min(h.End, *row.Slot.End)
		if start >= end {
			continue
		}
		for _, name := range row.Slot.Resources {
			if !target[name] {
				continue
			}
			changes[start] = append(changes[start], Edge{name, row.ID, 1})
			changes[end] = append(changes[end], Edge{name, row.ID, -1})
		}
	}
	points := make([]int64, 0, len(changes))
	for p := range changes {
		points = append(points, p)
	}
	slices.Sort(points)
	busy, events := map[string]int{}, map[string]int{}
	for i, t := range points[:len(points)-1] {
		// Process all starts and ends at t before scoring [t,next).
		for _, e := range changes[t] {
			busy[e.Resource] += e.Delta
			events[e.ID] += e.Delta
		}
		next := points[i+1]
		blocked := activeKeys(busy)
		r.Calendar = append(r.Calendar, Segment{Window{t, next}, blocked, activeKeys(events)})
		if len(blocked) == 0 && next-t >= h.Duration {
			if r.Earliest == nil {
				r.Earliest = &Window{t, t + h.Duration}
			}
			r.FeasibleStarts += next - t - h.Duration + 1
		}
	}
	return r, nil
}
func run() error {
	var h Horizon
	names := flag.String("resources", "", "comma-separated required resources (default all catalog resources)")
	flag.Int64Var(&h.Start, "start", 0, "inclusive start tick")
	flag.Int64Var(&h.End, "end", 48, "exclusive end tick")
	flag.Int64Var(&h.Duration, "duration", 2, "number of consecutive free ticks")
	flag.Parse()
	var data Input
	if err := json.NewDecoder(os.Stdin).Decode(&data); err != nil {
		return err
	}
	db, err := index(data.Events)
	if err != nil {
		return err
	}
	h.Names = db.Resources
	if *names != "" {
		h.Names = strings.Split(*names, ",")
	}
	output := []Availability{}
	for _, q := range data.Queries {
		r, err := schedule(db, q, h)
		if err != nil {
			return err
		}
		output = append(output, r)
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	return enc.Encode(output)
}
func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
