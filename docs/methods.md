# Reconstructing shared-facility schedules as an agent saw them

What could an agent have known at a particular cutoff? Each event is a complete replacement for one logical record. A query supplies an effective time and a knowledge time. A SQLite window query filters both clocks before choosing the newest effective revision and breaking ties by recording time.

## Mathematical model

$$
v^*(k;t,r)=\operatorname{argmax}_{v:\,k_v=k,\ t_v\leq t,\ r_v\leq r}(t_v,r_v)
$$

A fee of 30,000 cents and a payment of 10,000 leave 20,000 due. A revision recorded at tick 9 changes the payment to 15,000 with effective tick 2. At effective tick 6 and knowledge tick 7 the answer remains 20,000. Moving the knowledge tick to 9 changes it to 15,000. The correction replaces the payment once.

## Input contract

Each event lists an immutable ID, kind, logical key, effective tick, recording tick and payload. Integer ticks share a clock. A slot reserves all listed resources on a half-open interval. Signed integer amounts represent cents. Null withdraws a record. Reimporting an identical ID is safe. Ambiguous revisions fail the entire batch.

Read the [complete JSON fixture](../examples/input.json) alongside the [input handling code](../facilityreplay/model.py). Keep the fixture order when comparing the saved output. If a data transformation changes units, document the conversion before fitting or replaying the model.

## Why this validation design

Reconstruct the ledger in Python from visible revisions without issuing SQL. Sweep resource intervals in start order, expiring reservations at their end tick. The report lists each conflicting pair separately for each shared resource.

Apply the visibility predicates before ranking revisions. Rank tombstones alongside other values and discard them only after selecting the winning revision. Reversing those operations can resurrect a cancelled reservation.

## Cost and failure modes

The SQL store is rebuilt for each uploaded experiment. Its event ticks have no relationship to the service sequence used for pagination. Resource conflicts are output-sensitive. A dense set of overlapping slots may generate quadratically many pairs.

Use this simulator to test agent answers against historical snapshots. It is an in-memory reference for a single facility. Conflicting bookings are retained so the evaluator can diagnose them. The example uses synthetic data. Its results are a check on the implementation and carry no empirical performance claim.

[Study protocol](experiment.md) · [Cross-language verification](verification.md)
