/**
 * Finite scenario optimal stopping. State partitions refine monotonically
 * because a decision maker remembers observations from previous cutoffs.
 */
function check({ clocks, worlds }, cost) {
  if (!Array.isArray(clocks) || !clocks.length || !clocks.every((t, i) =>
      Number.isSafeInteger(t) && (!i || t > clocks[i-1]))) throw new Error("Unordered cutoffs");
  if (!Number.isFinite(cost) || cost < 0) throw new RangeError("Invalid delay cost");
  if (!Array.isArray(worlds) || !worlds.length) throw new Error("No scenarios");
  const actions = Object.keys(worlds[0].utilities).sort();
  if (!actions.length || actions.includes("wait")) throw new Error("Invalid terminal actions");
  let mass = 0;
  for (const { probability, observations, utilities } of worlds) {
    if (!Number.isFinite(probability) || probability <= 0) throw new Error("Invalid probability");
    mass += probability;
    if (observations.length !== clocks.length || !observations.every(row =>
        Array.isArray(row) && row.length && row.every(Number.isFinite))) {
      throw new Error("Observations must be nonempty vectors, one per cutoff");
    }
    if (Object.keys(utilities).length !== actions.length ||
        !actions.every(a => Object.hasOwn(utilities, a) && Number.isFinite(utilities[a]))) {
      throw new Error("Inconsistent terminal utilities");
    }
  }
  if (Math.abs(mass - 1) > 1e-10) throw new Error("Probabilities must sum to one");
  return actions;
}

function partition(worlds, index) {
  const groups = new Map();
  for (const world of worlds) {
    const key = JSON.stringify(world.observations[index]);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(world);
  }
  return groups;
}

function weighted(worlds, outcome) {
  return worlds.reduce((sum, world) => sum + world.probability * outcome(world), 0);
}

export function optimize(problem, costPerTick) {
  const actions = check(problem, costPerTick);
  const { clocks, worlds } = problem;

  // Keep the entire alternative subtree so a reviewer can check rejected waits.
  function visit(members, index) {
    const mass = weighted(members, () => 1);
    const actionValues = actions.map(action => ({
      action, value: weighted(members, w => w.utilities[action]) / mass
    }));
    const stop = actionValues.reduce((a, b) => a.value >= b.value ? a : b);
    const children = [];
    let wait = null, decision = stop.action, value = stop.value;
    let delay = 0;
    if (index + 1 < clocks.length) {
      for (const sub of partition(members, index + 1).values()) {
        children.push(visit(sub, index + 1));
      }
      const elapsed = clocks[index + 1] - clocks[index];
      const mean = metric => children.reduce((s, child) =>
        s + child.mass / mass * child[metric], 0);
      wait = mean("value") - elapsed * costPerTick;
      if (wait > stop.value + 1e-12) {
        decision = "wait";
        value = wait;
        delay = elapsed + mean("delay");
      }
    }
    return {
      observation: members[0].observations[index],
      time: clocks[index], mass, actionValues, wait, decision, value, delay, children
    };
  }

  const roots = [...partition(worlds, 0).values()].map(group => visit(group, 0));
  const immediate = roots.reduce((s, root) =>
    s + root.mass * Math.max(...root.actionValues.map(x => x.value)), 0);
  const value = roots.reduce((s, root) => s + root.mass * root.value, 0);
  const delay = roots.reduce((s, root) => s + root.mass * root.delay, 0);
  const hindsight = weighted(worlds, w => Math.max(...Object.values(w.utilities)));
  return { costPerTick, immediate, value, delay, hindsight, leakageGap: hindsight - value, roots };
}

/** Replay against observations without exposing terminal payoffs to the policy. */
export function replay(policy, observations) {
  let options = policy.roots;
  for (const row of observations) {
    const found = options.find(n => JSON.stringify(n.observation) === JSON.stringify(row));
    if (!found) throw new Error("History outside the scenario support");
    if (found.decision !== "wait") return { time: found.time, decision: found.decision };
    options = found.children;
  }
  throw new Error("Insufficient observations");
}
