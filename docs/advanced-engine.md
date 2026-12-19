# When can the entire team work together?

The [Go calendar engine](../engines/main.go) identifies every interval where a specified set of resources is jointly available. It runs directly against the event log. An agent can therefore be graded on whether a proposed reservation was possible at its knowledge cutoff.

```sh
go run ./engines -resources operator -start 20 -end 25 -duration 2 < examples/input.json
go test ./engines
```

With the [included log](../examples/input.json), effective tick 6 and knowledge tick 6 leave no valid start. At knowledge tick 7 the updated assignment frees the operator for the full five ticks. A two-tick job may start at 20, 21, 22 or 23. Repeat the command with `-resources operator,scope-a`. The outage still blocks the original instrument even after the operator moves.

## From revisions to feasible starts

```mermaid
flowchart TD
    E[Events] --> I[Group by kind and record key]
    I --> B[Binary search effective cutoff]
    B --> V[Scan back to a visible revision]
    V --> L[Accumulate integer amounts]
    V --> C[Clip slots to planning horizon]
    C --> S[Coalesce simultaneous endpoints]
    S --> T[Track active revisions per resource]
    T --> J[Count admissible integer starts]
```

For each logical key the index orders records by effective tick, then recording tick. A visible replacement supersedes the older record even when its payload is null. A slot occupying several required resources contributes one interval endpoint pair per resource. Reference counts preserve the identity of overlapping reservations. Processing every change at the same tick before examining availability implements half-open intervals.

For a free span of length L and duration D there are max(0, L − D + 1) feasible start ticks. The engine returns the first such window, the total number of possible starts and the blocking event IDs for each calendar segment. These starts can overlap. Their count is not the maximum number of jobs that fit.

## Scope of the index

Omitting `-resources` uses every resource name in the entire input as a fixed catalog. Specify the resource list explicitly when the evaluation task limits what an agent knows. The simulation treats the catalog as public and only filters the reservations by visibility. Use integral ticks and signed integer cents.

The index sorts the revisions once. A query may scan back through many invisible revisions and rebuild the endpoint sweep. Work scales with the visible events and reported blockers rather than the number of ticks spanned. The [tests](../engines/main_test.go) cover corrected payments, withdrawals, simultaneous endpoints and ambiguous versions.
