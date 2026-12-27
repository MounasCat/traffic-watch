// This page reuses historical readings. No network, owner inputs or counters.
import snapshot from "../data/cold-calendar.json" with { type: "json" };

export const { months, sites } = snapshot;
export const days = months.map((m) => {
  const [year, month] = m.split("-").map(Number);
  return new Date(Date.UTC(year, month, 0)).getUTCDate();
});
export const defaultHost = "teek.seasir.top";
export const presets = ["primary", "activity", "best"];
export const findSite = (host) => sites.find((s) => s.host === host);

// Use the Python replay's integer round-to-nearest with ties to even.
export function scale(point, n) {
  const count = point * n;
  const base = Math.floor(count / 30);
  const remainder = count % 30;
  return base + Number(remainder > 15 || (remainder === 15 && base % 2 === 1));
}

export function hit(point, actual) {
  return 5 * Math.max(point, actual) < 9 * Math.min(point, actual);
}

export function limit(site) {
  // Every admissible point fits, even for a 28-day month. Leave room
  // beyond both model values so that outliers can also be inspected.
  return (
    100 *
    Math.ceil(
      Math.max(site.primary, site.activity, 2 * Math.max(...site.months)) / 100,
    )
  );
}

export function score(site, point) {
  if (!Number.isSafeInteger(point) || point < 1 || point > limit(site))
    throw new RangeError(
      "Expected a whole 30-day estimate within the chart range",
    );
  let hits = 0;
  let count = 0;
  const rows = site.months.map((actual, i) => {
    const estimate = scale(point, days[i]);
    const common = { month: months[i], days: days[i], actual, estimate };
    if (actual === null) return { ...common, hit: null, factor: null };
    count++;
    const ok = hit(estimate, actual);
    if (ok) hits++;
    return {
      ...common,
      hit: ok,
      factor: Math.max(estimate, actual) / Math.min(estimate, actual),
    };
  });
  return { rows, hits, count };
}

// The set of 30-day integer points that hit a given month is contiguous.
// The earliest point with maximum overlap must start one such interval.
// This explicitly uses the answers and is only offered as a hindsight exercise.
export function bestPoint(site) {
  let point = 1;
  let hits = -1;
  site.months.forEach((actual, i) => {
    if (actual === null) return;
    let lo = 1;
    let hi = limit(site);
    while (lo < hi) {
      const middle = Math.floor((lo + hi) / 2);
      if (9 * scale(middle, days[i]) > 5 * actual) hi = middle;
      else lo = middle + 1;
    }
    const next = score(site, lo).hits;
    if (next > hits || (next === hits && lo < point)) {
      hits = next;
      point = lo;
    }
  });
  return point;
}

export function selection(hash) {
  const params = new URLSearchParams(hash.slice(1));
  const site = findSite(params.get("site")) ?? findSite(defaultHost);
  const mode = params.get("model");
  return { site, mode: presets.includes(mode) ? mode : "primary" };
}

// A share is a public example, never a copy of the custom input or referral.
export function fragment(site, mode) {
  return (
    "#site=" +
    site.host +
    "&model=" +
    (presets.includes(mode) ? mode : "primary")
  );
}

export function csv(site, point) {
  const rows = score(site, point).rows;
  const header =
    "host,month,calendar_days,base_30d_pv,scaled_pv,reported_pv,error_factor,strict_under_1_8";
  return (
    [
      header,
      ...rows.map((r) =>
        [
          site.host,
          r.month,
          r.days,
          point,
          r.estimate,
          r.actual,
          r.factor?.toFixed(6),
          r.hit,
        ].join(","),
      ),
    ].join("\r\n") + "\r\n"
  );
}
