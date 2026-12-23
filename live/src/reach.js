// Domain-level, retrospective signals. Never accept a URL path as a domain measurement.
import { foldInterval } from "./fold-interval.js";
import snapshot from "./data/reach-index.json" with { type: "json" };
import history from "./data/reach-history.json" with { type: "json" };
import prior from "./data/prior-month.json" with { type: "json" };
import transfer from "./data/cn-transfer.json" with { type: "json" };
import followup from "./data/cn-followup.json" with { type: "json" };
import verified from "./data/cn-verified.json" with { type: "json" };
import homeSites from "./data/small-sites.json" with { type: "json" };
import small from "./data/sitemap-examples.json" with { type: "json" };
import sparse from "./data/sparse-month.json" with { type: "json" };
import monthly from "./data/market-model.json" with { type: "json" };
import single from "./data/cn-single-market.json" with { type: "json" };
import model from "./data/regional-model.json" with { type: "json" };
import dap from "./data/dap-calibration.json" with { type: "json" };
import signals from "./data/regional.json" with { type: "json" };
import campus from "./data/campus-tiers.json" with { type: "json" };
import legacy from "./data/reach-model.json" with { type: "json" };

const { rows } = snapshot;
const measured = new Set(
  [...verified.rows, ...followup.rows, ...transfer.rows]
    .filter((r) => r.period === "2026-11")
    .map((r) => r.host),
);
export const sparseHosts = Object.keys(sparse.hosts).concat(
  Object.keys(small).filter((h) => !measured.has(h)),
  Object.keys(homeSites),
);
const schools = Object.keys(rows)
  .filter((name) => name.endsWith(".edu.cn"))
  .sort((a, b) => rows[a][1] - rows[b][1]);
const exclude = new Set(model.known);
const sum = (a) => a.reduce((s, x) => s + x, 0);
function median(values) {
  const v = values.toSorted((a, b) => a - b);
  return (v[Math.floor((v.length - 1) / 2)] + v[Math.floor(v.length / 2)]) / 2;
}
// Input layout is recorded in reach-index.json and regional.json. Convert
// raw counts to log features in the same order used by the Python fit.
const dnsRankColumn = signals.fields.indexOf("dnsHomeRank");
const homeColumn = signals.fields.indexOf("homeWeight");
const homePeakColumn = signals.fields.indexOf("homePeak");
function features(domain, key, group) {
  const row = rows[domain];
  const [tranco, harmonic, pageRank, hosts] = row;
  const weights = row.slice(4, 10);
  const latest = weights.at(-1);
  const [origins, bestTier] = row.slice(10);
  const base = [
    Math.log(tranco ?? 2000000),
    Math.log(harmonic),
    Math.log(pageRank),
    Math.log(hosts),
  ];
  if (key !== "regional")
    base.push(
      Math.log(latest),
      Math.log(origins),
      Math.log1p(sum(weights) / 6),
      Math.log(1e6 / bestTier),
      Math.log1p(latest) - Math.log1p(sum(weights.slice(0, 5)) / 5),
      weights.filter(Boolean).length,
    );
  const region = signals.rows[domain];
  for (const i of group.columns ?? []) {
    const v = region?.[i] ?? 0;
    base.push(Math.log1p(i === dnsRankColumn ? 1e6 / (v || 2e6) : v));
  }
  return base;
}

function standardized(raw, rule) {
  return raw.map((x, j) => (x - rule.center[j]) / rule.scale[j]);
}
function linear(z, rule) {
  return z.reduce((s, v, j) => s + v * rule.coef[j + 1], rule.coef[0]);
}
// Same bounded contrasts as traffic_watch.market.MarketModel.design. The coefficient
// vectors already incorporate the training fold's centering and scaling.
function design(x, region) {
  // Indices refer to the assembled feature vector (lean.Feature), not
  // either raw snapshot. "Home" counts the root and www, excluding siblings.
  const heat = x[4],
    origins = x[5];
  const home = x[10],
    globalHome = x[11];
  const localOrigins = x[14],
    localHeat = x[15];
  const strong = x[16],
    peak = x[17];
  // Exclude only the market with the largest *home* weight. The most
  // popular market across all subdomains can be a different one.
  const rest = region ? region[homeColumn] - region[homePeakColumn] : 0;
  const gaps = [
    localHeat - home,
    peak - home,
    peak - globalHome,
    localOrigins - localHeat,
    globalHome - heat,
    peak - localHeat,
    origins - localOrigins,
    localOrigins - strong,
    (localOrigins - strong) * peak,
    (peak - localHeat) * peak,
    (globalHome - heat) * heat,
    (home - localHeat) * localHeat,
    heat - home,
    heat - peak,
    Math.log1p(rest) - home,
  ];
  return monthly.core
    .map((i) => x[i])
    .concat(gaps.map((v) => Math.min(3, Math.max(-3, v))));
}

// Keep a stable top K. For residual corrections retain *all* boundary ties.
function neighbors(group, rule, x) {
  const k = group.k ?? model.k;
  const best = [];
  const distances = rule.residuals ? new Float64Array(group.raw.length) : null;
  for (const i of rule.train) {
    const raw = group.raw[i];
    let d2 = 0;
    for (let j = 0; j < x.length; j++) {
      const v = ((raw[j] - x[j]) / rule.scale[j]) * group.weights[j];
      d2 += v * v;
    }
    if (distances) distances[i] = d2;
    if (best.length === k && d2 >= best[k - 1].d2) continue;
    let pos = best.length;
    while (pos > 0 && best[pos - 1].d2 > d2) pos--;
    best.splice(pos, 0, { i, d2 });
    if (best.length > k) best.pop();
  }
  if (!distances) return best;
  const radius = best[k - 1].d2 * (1 + 2e-12);
  const errors = [];
  for (const i of rule.train)
    if (distances[i] <= radius) errors.push(rule.residuals[i]);
  return linear(standardized(x, rule), rule) + median(errors) * 0.5;
}
const cache = new Map();
function groupFor(key, original = false) {
  const id = original ? "legacy-" + key : key;
  if (!cache.has(id)) {
    const group =
      key === "month" ? monthly : (original ? legacy : model).models[key];
    const raw = group.names.map((h) => features(h, key, group));
    const folds = group.core
      ? group.folds
      : group.folds.map((rule) => {
          const residuals = new Float64Array(raw.length);
          for (const i of rule.train)
            residuals[i] =
              Math.log(group.pv[i]) - linear(standardized(raw[i], rule), rule);
          return { ...rule, residuals };
        });
    const calibration = key === "us" && !original ? dap : null;
    const interval = foldInterval(
      folds.map((rule, i) => calibration?.folds[i] ?? { scores: rule.errors }),
    );
    cache.set(id, {
      interval,
      calibration,
      weights: legacy.weights,
      ...group,
      raw,
      folds,
      train: raw.map((_, i) => i),
    });
  }
  return cache.get(id);
}
function supported(group, x) {
  const best = neighbors(group, group, x);
  return Math.sqrt(best.at(-1).d2) <= group.density ? best : null;
}
function compare(domain, key, original = false) {
  const group = groupFor(key, original);
  const x = features(domain, key, group);
  const best = supported(group, x);
  if (!best) return null;
  let atypical = false;
  if (group.precision) {
    const z = standardized(x, group);
    const leverage = sum(
      group.precision.map((row, i) => z[i] * sum(row.map((v, j) => v * z[j]))),
    );
    // For unusual signal mixes require independent support from the same
    // regional model that would have handled this site before the update.
    atypical = leverage > group.limit;
    if (atypical) {
      const fallback = groupFor("fr");
      if (!supported(fallback, x.slice(0, fallback.scale.length))) return null;
    }
  }
  // Only the compact model uses the full fit for its point estimate.
  // All models use each fold's own residuals to construct the CV+ interval.
  const compactFeatures = group.core ? design(x, signals.rows[domain]) : null;
  const points = [];
  // Only the 14-signal US fit uses the calibrated overlay. A global
  // fallback keeps its original coefficients and symmetric residuals.
  const { calibration } = group;
  const anchor = calibration
    ? 0.5 * (x[4] + Math.log(Math.min(calibration.dnsCap, Math.expm1(x[13]))))
    : 0;
  for (const [i, rule] of group.folds.entries()) {
    const adjustment = calibration?.folds[i];
    let point = compactFeatures
      ? linear(compactFeatures, rule)
      : neighbors(group, rule, x);
    if (adjustment) {
      // Same log-scale blend and signed CV+ scores as dap_calibration.py.
      const corrected = anchor + linear(standardized(x, rule), adjustment);
      point = 0.5 * (point + corrected);
    }
    points.push(point);
  }
  const logEstimate = compactFeatures
    ? linear(compactFeatures, group)
    : median(points);
  const [lower, upper] = group.interval(points);
  const low = Math.floor(
    Math.exp(compactFeatures ? Math.min(logEstimate, lower) : lower),
  );
  const high = Math.ceil(
    Math.exp(compactFeatures ? Math.max(logEstimate, upper) : upper),
  );
  const estimate = Math.round(Math.exp(logEstimate));
  if (
    ![low, high, estimate].every(Number.isSafeInteger) ||
    low > estimate ||
    high < estimate
  )
    return null;
  return {
    key: key === "month" ? "fr" : key,
    ...(key === "month" ? { monthly: true, atypical } : {}),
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
  if (Object.hasOwn(prior, url.hostname))
    return { domain: url.hostname, prior: prior[url.hostname] };
  const domain = Object.hasOwn(rows, url.hostname)
    ? url.hostname
    : url.hostname.replace(/^www\./, "");
  if (!Object.hasOwn(rows, domain)) {
    if (!measured.has(url.hostname) && Object.hasOwn(homeSites, url.hostname)) {
      const { estimate, ...row } = homeSites[url.hostname];
      // A broad reference interval should not disclose a hidden point through
      // the general traffic response, shared cards or MCP transcripts.
      return {
        domain: url.hostname,
        smallSite: {
          ...row,
          estimate: row.high > 100 * row.low ? null : estimate,
          url: "https://" + url.hostname + "/",
        },
      };
    }
    if (!measured.has(url.hostname) && Object.hasOwn(small, url.hostname))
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
