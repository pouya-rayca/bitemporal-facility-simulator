import { readFileSync } from "node:fs";
import { optimize, replay } from "./policy.mjs";

const problem = JSON.parse(readFileSync(process.argv[2] ?? new URL("worlds.json", import.meta.url), "utf8"));
const results = [0, 0.5, 1, 2, 3, 4].map(cost => {
  const optimum = optimize(problem, cost);
  const decisions = problem.worlds.map(w => replay(optimum, w.observations));
  const replayValue = decisions.reduce((sum, { time, decision }, i) => {
    const world = problem.worlds[i];
    return sum + world.probability * (world.utilities[decision] - cost * (time - problem.clocks[0]));
  }, 0);
  if (Math.abs(replayValue - optimum.value) > 1e-10) throw new Error("Policy mismatch");
  const { roots, ...metrics } = optimum;
  return { ...metrics, decisions };
});
console.log(JSON.stringify({ results, example: optimize(problem, 1) }, null, 2));
