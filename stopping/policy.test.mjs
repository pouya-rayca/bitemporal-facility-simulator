import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { optimize, replay } from "./policy.mjs";

const problem = JSON.parse(readFileSync(new URL("worlds.json", import.meta.url), "utf8"));
const close = (x, y) => assert.ok(Math.abs(x - y) < 1e-10, x + " vs " + y);

test("Bellman solution matches exhaustive enumeration of all policy choices", () => {
  // At the last observation the feasible action is known. Enumerate the
  // common root decision and one decision for each possible booking update.
  const options = ["reserve", "decline", "wait"];
  for (const cost of [0, 0.1, 1, 1.4, 1.5, 2, 3, 3.12, 4]) {
    const values = [];
    for (const first of options) for (const free of options) for (const busy of options) {
      let value = 0;
      for (const {probability, observations, utilities} of problem.worlds) {
        const second = observations[1][0] === 1 ? busy : free;
        const payoff = first !== "wait" ? utilities[first] :
          second !== "wait" ? utilities[second] - cost :
            Math.max(utilities.reserve, utilities.decline) - cost * 3;
        value += probability * payoff;
      }
      values.push(value);
    }
    close(optimize(problem, cost).value, Math.max(...values));
  }
});

test("no access to future correction until tick nine", () => {
  const optimum = optimize(problem, 1);
  close(optimum.value, 2.6);
  close(optimum.delay, 2.2);
  assert.throws(() => replay(optimum, [[1, 20000], [0, 20000]]), /Insufficient/);
  assert.deepEqual(replay(optimum, [[1, 20000],[1, 20000]]), {time:7,decision:"decline"});
  assert.throws(() => replay(optimum, [[0, 15000]]), /outside/);
});

test("unobserved distinctions cannot inform the policy", () => {
  const copy = structuredClone(problem);
  for (const w of copy.worlds) w.observations = [[0], [0], [0]];
  const plan = optimize(copy, 0);
  close(plan.value, 0);
  close(plan.hindsight, 4.8);
  assert.equal(plan.roots[0].decision, "decline");
});

test("perfect recall survives merging calendar snapshots", () => {
  const copy = structuredClone(problem);
  for (const w of copy.worlds) {
    w.observations = [[w.utilities.reserve], [0], [0]];
  }
  const plan = optimize(copy, 0);
  close(plan.value, plan.hindsight);
  assert.equal(plan.roots.length, 2);
  for (const group of plan.roots) close(group.children[0].value, group.value);
});

test("optimal delay decreases with cost and hindsight bounds value", () => {
  let previous = Infinity;
  for (let k = 0; k < 100; k++) {
    const plan = optimize(problem, k / 20);
    assert.ok(plan.value >= plan.immediate - 1e-10);
    assert.ok(plan.value <= plan.hindsight + 1e-10);
    assert.ok(plan.delay <= previous);
    previous = plan.delay;
  }
});

test("invalid models fail before optimization", () => {
  for (const cost of [-1, NaN, Infinity]) assert.throws(() => optimize(problem, cost));
  for (const patch of [{probability: 1}, {observations: []}, {utilities: {wait: 0}}]) {
    const copy = structuredClone(problem);
    Object.assign(copy.worlds[1], patch);
    assert.throws(() => optimize(copy, 0));
  }
  assert.throws(() => optimize({...problem, clocks:[6,6,9]}, 1));
});
