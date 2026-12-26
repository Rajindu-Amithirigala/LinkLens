// Runs the exported XGBoost trees. XGBoost works in 32-bit floats, so values are
// rounded the same way with Math.fround.
import model from "./model.json" with { type: "json" };
import { extractFeatures } from "./features.ts";

const f32 = Math.fround;
const baseMargin = f32(Math.log(model.baseScore / (1 - model.baseScore)));

export const threshold = model.threshold;

export interface UrlScore {
  score: number;
  flagged: boolean;
  features: Record<string, number>;
}

/** The model's raw output for a set of features. Higher is more suspicious. */
export function marginFor(features: Record<string, number>): number {
  const values = model.features.map((name) => f32(features[name]));
  let margin = baseMargin;
  for (const tree of model.trees) {
    let node = 0;
    while (tree.left[node] !== -1) {
      const goLeft = values[tree.feature[node]] < f32(tree.value[node]);
      node = goLeft ? tree.left[node] : tree.right[node];
    }
    margin = f32(margin + f32(tree.value[node]));
  }
  return margin;
}

export function scoreUrl(url: string): UrlScore {
  const features = extractFeatures(url);
  const margin = marginFor(features);
  const score = 1 / (1 + Math.exp(-margin));
  return { score, flagged: score > threshold, features };
}
