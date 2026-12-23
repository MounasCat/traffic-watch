// Read only a compact, generated table. Missing locks never become a zero
// estimate. Omit the domain from methods that had not yet been registered.
import rows from "../data/small-benchmark.json" with { type: "json" };

export const methods = [
  "structure",
  "revised",
  "automatic",
  "latest",
  "replay",
];
export const thresholds = [15, 18, 20, 30, 50];
export const defaults = {
  method: "structure",
  tenths: 18,
  filing: false,
  paired: false,
};

export function options(search) {
  const p = new URLSearchParams(search);
  const method = p.get("method");
  const tenths = Number(p.get("limit"));
  return {
    method: methods.includes(method) ? method : defaults.method,
    tenths: thresholds.includes(tenths) ? tenths : defaults.tenths,
    filing: p.get("scope") === "icp",
    paired: p.get("paired") === "1",
  };
}

export function query({ method, tenths, filing, paired }) {
  const p = new URLSearchParams();
  if (method !== defaults.method) p.set("method", method);
  if (tenths !== defaults.tenths) p.set("limit", tenths);
  if (filing) p.set("scope", "icp");
  if (paired) p.set("paired", "1");
  return p.size ? "?" + p : "";
}

function quantile(values, p) {
  // Linear interpolation in log space matches the offline Python replay.
  const rank = (values.length - 1) * p;
  const lo = Math.floor(rank),
    hi = Math.ceil(rank);
  return values[lo] * (values[hi] / values[lo]) ** (rank - lo);
}

export function score({ method, tenths, filing, paired } = defaults) {
  if (!methods.includes(method) || !thresholds.includes(tenths))
    throw Error("Invalid benchmark selection");
  const chosen = rows.filter(
    (r) =>
      (!filing || r.filing) &&
      r[method] !== null &&
      (!paired || methods.every((m) => r[m] !== null)),
  );
  const points = chosen
    .map((r) => {
      const estimate = r[method];
      const larger = Math.max(estimate, r.actual),
        smaller = Math.min(estimate, r.actual);
      return {
        ...r,
        estimate,
        input:
          method === "replay"
            ? r.method
            : method === "latest"
              ? r.latestMethod
              : method === "automatic"
                ? r.automaticMethod
                : "home-structure",
        factor: larger / smaller,
        hit: 10 * larger < tenths * smaller,
      };
    })
    .sort((a, b) => b.factor - a.factor || a.host.localeCompare(b.host, "en"));
  const errors = points.map((r) => r.factor).reverse();
  return {
    points,
    count: points.length,
    hits: points.filter((r) => r.hit).length,
    median: points.length ? quantile(errors, 0.5) : null,
    worst: points[0]?.factor ?? null,
    prior: points.filter((r) => r.input !== "home-structure").length,
  };
}

export function csv(selection) {
  const { points } = score(selection);
  const columns = [
    "host",
    "period",
    "visible_icp",
    "method",
    "input",
    "estimate",
    "counter_pv",
    "error_factor",
    "strict_limit",
    "under_limit",
  ];
  const lines = points.map((row) => [
    row.host,
    "2026-11",
    row.filing,
    selection.method,
    row.input,
    row.estimate,
    row.actual,
    row.factor.toFixed(6),
    selection.tenths / 10,
    row.hit,
  ]);
  // Controlled columns contain only numbers, hostnames and enum values.
  return (
    [columns, ...lines].map((line) => line.join(",")).join("\r\n") + "\r\n"
  );
}
