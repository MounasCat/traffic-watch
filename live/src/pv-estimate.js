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
    !model.revision ||
    signals.revision !== model.revision ||
    signals.month !== model.month ||
    cohort.month !== model.month ||
    cohort.end !== model.end ||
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
  // Only the public signals and an offline score cross the Worker boundary.
  // Refuse old feature layouts and extrapolation even for an in-range rank.
  const [subnets, chromeWeight, originCount, weightSum, logPV] = row;
  const values = [rank, subnets, chromeWeight, originCount, weightSum];
  if (
    row.length !== 5 ||
    !Number.isFinite(logPV) ||
    !values.every(
      (v, i) =>
        Number.isFinite(v) &&
        v >= model.featureMin[i] &&
        v <= model.featureMax[i],
    )
  )
    return null;
  const { radius } = model.ensemble;
  return {
    kind: "model",
    ...period,
    root,
    rank,
    subnets,
    chromeWeight,
    originCount,
    months: model.months,
    method: "Huber + ExtraTrees",
    estimate: Math.round(Math.exp(logPV)),
    lower: Math.floor(Math.exp(logPV - radius)),
    upper: Math.ceil(Math.exp(logPV + radius)),
  };
}
