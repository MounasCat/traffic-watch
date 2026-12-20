// Mirrors traffic_watch.adaptive. Forecast the sum on the next h complete days.
import model from "./data/horizons.json" with { type: "json" };
export const horizons = model.horizons;
const sum = (a) => a.reduce((x, y) => x + y, 0);
const mean = (a) => sum(a) / a.length;
const median = (a) => {
  const b = [...a].sort((x, y) => x - y);
  return (b[b.length / 2 - 1] + b[b.length / 2]) / 2;
};
const valid = (value) =>
  Number.isSafeInteger(value) && value >= 0 && value <= 1e12;
export function parseDays(input) {
  const parts = input.trim().split(/\r?\n/);
  if (
    parts.length > 3660 ||
    !parts.every((x) => /^\d+$/.test(x.trim()) && valid(Number(x)))
  )
    return null;
  return parts.map(Number);
}
function features(history, h) {
  const recent = history.slice(-28);
  const weekdays = Array.from({ length: 7 }, (_, i) =>
    median([0, 7, 14, 21].map((offset) => recent[i + offset])),
  );
  const typical = sum(Array.from({ length: h }, (_, i) => weekdays[i % 7]));
  const ratio = (1 + mean(recent.slice(-3))) / (1 + mean(weekdays.slice(-3)));
  const logs = recent.map(Math.log1p),
    center = mean(logs);
  const std = Math.sqrt(mean(logs.map((x) => (x - center) ** 2)));
  return {
    group: model.cuts.filter((v) => std >= v).length,
    logs: [
      sum(history.slice(-h)),
      typical,
      mean(recent.slice(-7)) * h,
      median(recent) * h,
      typical * Math.sqrt(Math.min(2, Math.max(0.5, ratio))),
    ].map(Math.log1p),
  };
}
function posterior(days, h, config) {
  const stats = config.prior.map((p) => p * model.strength);
  const span = Math.max(28, h);
  for (let t = span; t < days.length; t += h) {
    const { logs } = features(days.slice(t - span, t), h);
    const target = Math.log1p(sum(days.slice(t, t + h)));
    const errors = logs.map((p) => Math.abs(p - target));
    const wins = errors.map((e) => Number(e <= Math.min(...errors) + 1e-10));
    const count = sum(wins);
    wins.forEach((x, i) => {
      stats[i] += x / count;
    });
  }
  return stats.map((v) => v / (model.strength + (days.length - span) / h));
}
export function requiredDays(h, strategy) {
  if (![1, 7, 30].includes(h)) return null;
  const spec = horizons[h];
  if (!spec || !["auto", "stack", "bayes"].includes(strategy)) return null;
  return strategy === "bayes" ||
    (strategy === "auto" && spec.groups.some((g) => g.choice === "bayes"))
    ? spec.history
    : Math.max(28, h);
}
export function predict(days, h, strategy = "stack") {
  const n = requiredDays(h, strategy);
  if (!n || !Array.isArray(days) || days.length < n || !days.every(valid))
    return null;
  const history = days.slice(-n);
  const { group, logs } = features(history, h);
  const cfg = horizons[h].groups[group];
  const method = strategy === "auto" ? cfg.choice : strategy;
  let weights = cfg.weights;
  if (method === "bayes") weights = posterior(history, h, cfg);
  else if (method !== "stack")
    weights = model.experts.map((key) => Number(key === method));
  const point = sum(weights.map((v, i) => v * logs[i]));
  const radius = cfg.radii[strategy];
  return {
    group,
    method,
    weights,
    estimate: Math.expm1(point),
    lower: Math.max(0, Math.floor(Math.expm1(point - radius))),
    upper: Math.ceil(Math.expm1(point + radius)),
  };
}

const day = 86400000;
export function reportDays(report, now = Date.now()) {
  if (
    report.status !== "ready" ||
    report.metric !== "pageviews" ||
    report.bucket !== "day" ||
    !["wiki", "public-analytics"].includes(report.sourceKind) ||
    !Array.isArray(report.points) ||
    !URL.canParse(report.url) ||
    new URL(report.url).pathname !== "/"
  )
    return null;
  // Public dashboards may lag the UTC date by a time zone. Drop unclosed days.
  const margin =
    report.sourceTimezone && report.sourceTimezone !== "UTC" ? 12 * 3600000 : 0;
  const points = report.points
    .filter((p) => p.time + day + margin <= now)
    .slice(-30);
  if (
    points.length < 28 ||
    points.some(
      (p, i) =>
        !valid(p.views) ||
        p.time % day !== 0 ||
        p.time !== points[0].time + day * i,
    )
  )
    return null;
  const last = points.at(-1).time;
  return {
    end: new Date(last).toISOString().slice(0, 10),
    days: points.map((p) => p.views),
  };
}
