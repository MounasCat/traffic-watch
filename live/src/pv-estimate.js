import cohort from "./data/pv-cohort.json" with { type: "json" };
import signals from "./data/pv-signals.json" with { type: "json" };
import model from "./data/pv-model.json" with { type: "json" };
import { snapshot } from "./data/tranco.js";
import { findRank, registeredDomain } from "./domain-rank.js";

export function domainPageviews(host) {
  const root = registeredDomain(host);
  const rank = findRank(root);
  if (
    !rank ||
    snapshot.listId !== signals.listId ||
    signals.listId !== model.listId ||
    cohort.listId !== model.listId ||
    Object.hasOwn(cohort.rows, root) ||
    rank < model.min[0] ||
    rank > model.max[0]
  )
    return null;
  const period = { start: model.start, end: model.end, listId: model.listId };
  const row = signals.rows[rank];
  if (!row) {
    // No CrUX or Majestic match. Show the empirical middle half, not a prediction.
    const peers = Object.values(cohort.rows)
      .filter(([r]) => r >= rank / 2 && r <= rank * 2)
      .sort(
        (a, b) =>
          Math.abs(Math.log(a[0] / rank)) - Math.abs(Math.log(b[0] / rank)),
      )
      .slice(0, 25)
      .map((r) => r[4])
      .sort((a, b) => a - b);
    if (peers.length < 12) return null;
    const percentile = (p) => peers[Math.round((peers.length - 1) * p)];
    return {
      kind: "peers",
      ...period,
      root,
      rank,
      count: peers.length,
      lower: percentile(0.25),
      upper: percentile(0.75),
    };
  }
  const values = [rank, ...row];
  if (!values.every((v, i) => v >= model.min[i] && v <= model.max[i]))
    return null;
  const { weights, radius } = model.public;
  const logPV = values.reduce(
    (s, v, i) => s + Math.log1p(v) * weights[i + 1],
    weights[0],
  );
  return {
    kind: "model",
    ...period,
    root,
    rank,
    subnets: row[0],
    chromeWeight: row[1],
    estimate: Math.round(Math.exp(logPV)),
    lower: Math.floor(Math.exp(logPV - radius)),
    upper: Math.ceil(Math.exp(logPV + radius)),
  };
}
