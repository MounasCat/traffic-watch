// Domain-level, retrospective signals. Never accept a URL path as a domain measurement.
import snapshot from "./data/reach-index.json" with { type: "json" };
import history from "./data/reach-history.json" with { type: "json" };
import small from "./data/sitemap-examples.json" with { type: "json" };
import sparse from "./data/sparse-month.json" with { type: "json" };
import monthly from "./data/monthly-model.json" with { type: "json" };
import single from "./data/cn-single-market.json" with { type: "json" };
import model from "./data/regional-model.json" with { type: "json" };
import signals from "./data/regional.json" with { type: "json" };
import campus from "./data/campus-tiers.json" with { type: "json" };
import legacy from "./data/reach-model.json" with { type: "json" };

const { rows } = snapshot;
export const sparseHosts = Object.keys(sparse.hosts).concat(Object.keys(small));
const schools = Object.keys(rows)
  .filter((name) => name.endsWith(".edu.cn"))
  .sort((a, b) => rows[a][1] - rows[b][1]);
const exclude = new Set(model.known);
const sum = (a) => a.reduce((s, x) => s + x, 0);
function median(values) {
  const v = values.toSorted((a, b) => a - b);
  return (v[Math.floor((v.length - 1) / 2)] + v[Math.floor(v.length / 2)]) / 2;
}
function features(domain, key, group) {
  const row = rows[domain];
  const [tranco, harmonic, pageRank, hosts] = row;
  const weights = row.slice(4, 10);
  const base = [
    Math.log(tranco ?? 2000000),
    Math.log(harmonic),
    Math.log(pageRank),
    Math.log(hosts),
  ];
  if (key !== "regional")
    base.push(
      Math.log(row[9]),
      Math.log(row[10]),
      Math.log1p(sum(weights) / 6),
      Math.log(1e6 / row[11]),
      Math.log1p(row[9]) - Math.log1p(sum(weights.slice(0, 5)) / 5),
      weights.filter(Boolean).length,
    );
  const region = signals.rows[domain];
  for (const i of group.columns ?? []) {
    const v = region?.[i] ?? 0;
    base.push(Math.log1p(i === 8 ? 1e6 / (v || 2e6) : v));
  }
  return base;
}

function standardized(raw, rule) {
  return raw.map((x, j) => (x - rule.center[j]) / rule.scale[j]);
}
function linear(z, rule) {
  return z.reduce((s, v, j) => s + v * rule.coef[j + 1], rule.coef[0]);
}
function neighbors(pool, group, rule, x) {
  const z = standardized(x, rule);
  const trend = linear(z, rule);
  const ordered = pool
    .map((i) => {
      const diff = group.raw[i].map(
        (v, j) => ((v - x[j]) / rule.scale[j]) * group.weights[j],
      );
      return { i, d2: sum(diff.map((v) => v * v)) };
    })
    .sort((a, b) => a.d2 - b.d2);
  const best = ordered.slice(0, model.k);
  const radius = best.at(-1).d2 * (1 + 2e-12);
  const residuals = ordered
    .filter((r) => r.d2 <= radius)
    .map(
      ({ i }) =>
        Math.log(group.pv[i]) - linear(standardized(group.raw[i], rule), rule),
    );
  return { point: trend + median(residuals) * 0.5, best };
}
const cache = new Map();
function groupFor(key, original) {
  const id = original ? "legacy-" + key : key;
  if (!cache.has(id)) {
    const group =
      key === "month" ? monthly : (original ? legacy : model).models[key];
    cache.set(id, {
      weights: legacy.weights,
      ...group,
      raw: group.names.map((h) => features(h, key, group)),
    });
  }
  return cache.get(id);
}
function compare(domain, key, original = false) {
  const group = groupFor(key, original);
  const x = features(domain, key, group);
  if (group.precision) {
    const z = standardized(x, group);
    const leverage = sum(
      group.precision.map((row, i) => z[i] * sum(row.map((v, j) => v * z[j]))),
    );
    if (leverage > group.limit) return null;
  }
  const { best } = neighbors(
    group.names.map((_, i) => i),
    group,
    group,
    x,
  );
  if (Math.sqrt(best.at(-1).d2) > group.density) return null;
  const points = [],
    lo = [],
    hi = [];
  for (const rule of group.folds) {
    const { point } = neighbors(rule.train, group, rule, x);
    points.push(point);
    for (const error of rule.errors) {
      lo.push(point - error);
      hi.push(point + error);
    }
  }
  const j = Math.floor((lo.length + 1) * 0.1) - 1;
  const low = Math.floor(Math.exp(lo.sort((a, b) => a - b)[j]));
  const high = Math.ceil(Math.exp(hi.sort((a, b) => b - a)[j]));
  const estimate = Math.round(Math.exp(median(points)));
  if (
    ![low, high, estimate].every(Number.isSafeInteger) ||
    low > estimate ||
    high < estimate
  )
    return null;
  return {
    key: key === "month" ? "fr" : key,
    ...(key === "month" ? { monthly: true } : {}),
    original,
    ...(key === "regional" ? {} : { estimate }),
    wide: high > 100 * low,
    low,
    high,
    peers: best.slice(0, 3).map(({ i }) => ({
      name: group.names[i],
      pv: group.pv[i],
      url: group.sources[i],
    })),
  };
}
export function domainReach(url) {
  if (
    !["http:", "https:"].includes(url.protocol) ||
    url.pathname !== "/" ||
    url.search ||
    url.port ||
    url.username ||
    url.password
  )
    return null;
  const domain = Object.hasOwn(rows, url.hostname)
    ? url.hostname
    : url.hostname.replace(/^www\./, "");
  if (!Object.hasOwn(rows, domain)) {
    if (Object.hasOwn(small, url.hostname))
      return { domain: url.hostname, sitemap: small[url.hostname] };
    if (!Object.hasOwn(sparse.hosts, url.hostname)) return null;
    const bucket = sparse.hosts[url.hostname];
    return {
      domain: url.hostname,
      bucket,
      sample: sparse.peers.filter((r) => r.tier === bucket),
    };
  }
  const v = rows[domain];
  const [rank, harmonic, pageRank, hosts] = v;
  const common = {
    domain,
    rank,
    harmonic,
    pageRank,
    hosts,
    weights: v.slice(4, 10),
    origins: v[10],
    tier: v[11],
  };
  const regional = signals.rows[domain];
  if (regional) {
    const [
      ,
      ,
      homeWeight,
      markets,
      ,
      ,
      ,
      dnsHosts,
      dnsHomeRank,
      cnOrigins,
      cnHomeTier,
    ] = regional;
    common.regional = {
      markets,
      total: signals.markets.length,
      homeWeight,
      dnsHosts,
      dnsHomeRank,
      cnOrigins,
      cnHomeTier,
    };
  }
  if (!v[9] && Object.hasOwn(history, domain)) {
    const [month, count, tier, host] = history[domain];
    common.lastMatch = { month, count, tier, host };
  }
  if (domain.endsWith(".edu.cn")) {
    const i = schools.indexOf(domain);
    common.university = {
      homeTiers: campus[domain] ?? [],
      position: i + 1,
      size: schools.length,
      neighbors: schools
        .slice(Math.max(0, i - 2), i + 3)
        .filter((h) => h !== domain)
        .map((h) => [h, rows[h][1]]),
    };
  }
  if (exclude.has(domain) || domain.endsWith(".gov.cn")) return common;
  // Campus networks often have many popular services but no visible homepage.
  if (common.university && !regional?.[10]) return common;
  if (!v[9] || !v[10] || !v[11]) {
    // Require an actual home origin in the regional panel. Only expose bounds.
    const stable =
      regional?.[3] === 1 && regional[10] && Object.hasOwn(single, domain);
    if (regional?.[2] && (regional[3] >= 2 || stable)) {
      const interval = compare(domain, "regional");
      if (interval) {
        if (stable) interval.cnMonths = single[domain].filter(Boolean).length;
        common.scenarios = [interval];
      }
    }
    return common;
  }
  common.scenarios = ["fr", "us"]
    .map(
      (k) =>
        (k === "fr" ? compare(domain, "month") : null) ??
        compare(domain, k) ??
        compare(domain, k, true),
    )
    .filter(Boolean);
  return common;
}
