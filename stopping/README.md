# How much is it worth waiting for a correction?

An operator reservation must be accepted or declined. At tick 6 the ledger shows a conflicting booking and an outstanding balance of 20,000 cents. A booking revision might free the operator at tick 7. A payment correction might reduce the balance at tick 9. Waiting costs utility for every tick. Can an agent decide when to stop without seeing a future revision?

[Scenario generator](scenarios.py) · [Decision engine](policy.mjs) · [Policy tree and replay results](results.json) · [Independent enumeration](policy.test.mjs)

## Reproduce from the checkout

Use the Python environment described in the [project overview](../README.md) and Node.js 22 or later. These commands create two local reports.

```sh
python -m stopping.scenarios > observations.json
node stopping/study.mjs observations.json > decisions.json
python -m pytest -q tests/test_stopping.py
node --test stopping/*.test.mjs
```

The Python generator replays the [original ledger](../examples/input.json) through the [SQLite store](../facilityreplay/model.py) with the effective clock frozen at 6. Four histories include or omit revisions r5 and r6 independently as possibilities. Their **probabilities are correlated**. The assumed probability of reassignment is 60%. The probability of correction is 80% after reassignment and 20% otherwise. These choices define a synthetic decision problem.

## Visible information

```mermaid
flowchart TD
  A[Tick 6 · busy and 20000 cents] -->|0.4| B[Tick 7 · busy]
  A -->|0.6| C[Tick 7 · free]
  B -->|0.2| D[Tick 9 · busy and corrected]
  B -->|0.8| E[Tick 9 · busy and unchanged]
  C -->|0.8| F[Tick 9 · free and corrected]
  C -->|0.2| G[Tick 9 · free and unchanged]
```

Only the operator is required during the half-open interval [20, 25). The scope outage is immaterial. A reservation earns 10 utility units if the final record has no conflict and the balance is at most 15,000 cents. Otherwise it costs 14. Declining gives zero. The choice is irrevocable, and these utilities are independent of when the reservation is made.

At the first cutoff the probability of eligibility is 0.6 × 0.8 = 0.48. Immediate reservation has expected utility −2.48. A decision maker who sees the final ledger from the start would earn 4.8 by accepting only eligible cases. That value is an upper bound which a grader could accidentally leak.

## Bellman calculation

Group worlds by every observation received so far. At each group, compute conditional expected utility for every terminal action. The waiting value is the probability-weighted value of optimal child decisions less the elapsed time multiplied by the per-tick cost. At the final cutoff waiting is unavailable. Break numerical ties within 1e−12 in favor of stopping.

At tick 7 with the operator free, reservation yields 0.8 × 10 − 0.2 × 14 = 5.2. Waiting gives 8 − 2c, where c is cost per tick. The last observation is worth buying when c is below 1.4. If the operator remains busy, decline immediately.

| Utility cost per tick | Expected delay | Optimal value | Hindsight advantage |
|---:|---:|---:|---:|
| 0 | 2.2 | 4.80 | 0.00 |
| 0.5 | 2.2 | 3.70 | 1.10 |
| 1 | 2.2 | 2.60 | 2.20 |
| 2 | 1 | 1.12 | 3.68 |
| 3 | 1 | 0.12 | 4.68 |
| 4 | 0 | 0.00 | 4.80 |

The tests compare dynamic programming against all 27 combinations of early decisions and check that previously observed distinctions survive when later snapshots coincide. The replay function receives only observation vectors and rejects unknown histories. The solver assumes known scenario probabilities and passive observations. It would need a transition model to handle actions that change later records.
