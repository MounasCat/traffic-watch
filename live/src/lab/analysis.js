// The public service only needs hostnames. Rows and observed counts are owned
// by this module and the browser UI, never by the HTTP transport.
import { comparisons } from "../batch-snapshot.js";
import { publicHost, parseViews, compareViews } from "../challenge-score.js";

export const maxHosts = 20;
export const maxFileBytes = 65536;

function reject(code, line) {
  throw Object.assign(new Error(code), { code, line });
}
function validDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const d = new Date(value + "T00:00:00Z");
  return Number.isFinite(d.valueOf()) && d.toISOString().slice(0, 10) === value;
}

// One logical row per line. Quotes allow Excel-style CSV, including "1,200".
// Multiline fields are intentionally rejected. A malformed count cannot turn
// into a new hostname on the next line.
function fields(line, n) {
  const list = [];
  let column = 0;
  while (column <= line.length) {
    const rest = line.slice(column);
    const match = /^[ \t]*(?:"((?:[^"]|"")*)"[ \t]*|([^",]*))(?:,|$)/.exec(
      rest,
    );
    if (!match) reject("format", n);
    list.push((match[1] ?? match[2]).replaceAll('""', '"').trim());
    column += match[0].length;
    if (!match[0].endsWith(",")) break;
    if (list.length >= 4) reject("format", n);
  }
  return list;
}

export function parseAudit(text) {
  if (
    typeof text !== "string" ||
    new TextEncoder().encode(text).length > maxFileBytes
  )
    reject("size");
  const rows = [],
    seen = new Set();
  let width;
  for (const [i, line] of text
    .replace(/^\ufeff/, "")
    .split(/\r\n?|\n/)
    .entries()) {
    if (!line.trim()) continue;
    const n = i + 1;
    if (rows.length === maxHosts) reject("limit", n);
    const row = fields(line, n);
    if (width === undefined) {
      width = row.length;
      const header = row.map((v) => v.toLowerCase()).join(",");
      if (
        (width === 1 && header === "host") ||
        (width === 4 && header === "host,start,end,pv")
      )
        continue;
    }
    if (row.length !== width || ![1, 4].includes(width)) reject("format", n);
    let host;
    try {
      host = publicHost(row[0]);
    } catch {
      reject("host", n);
    }
    if (seen.has(host)) reject("duplicate", n);
    seen.add(host);
    if (width === 1) {
      rows.push({ host });
      continue;
    }
    const [, start, end, value] = row;
    if (!validDate(start) || !validDate(end) || end < start) reject("dates", n);
    let actual;
    try {
      actual = parseViews(value);
    } catch {
      reject("pv", n);
    }
    rows.push({ host, start, end, actual });
  }
  if (!rows.length) reject("empty");
  return rows;
}

const number = (value) => Number.isSafeInteger(value) && value >= 0;
function periodValid(period) {
  if (!validDate(period?.start) || !validDate(period?.end)) return false;
  const { kind, start, end } = period;
  if (kind === "rolling-30d")
    return Date.parse(end) - Date.parse(start) === 29 * 86400000;
  if (kind !== "calendar-month" || !start.endsWith("-01")) return false;
  const last = new Date(start);
  last.setUTCMonth(last.getUTCMonth() + 1, 0);
  return last.toISOString().slice(0, 10) === end;
}

// Fail closed on a cached, out-of-order or incompatible response. Do not score
// a count against another site's estimate even if the list length matches.
function checkItem(item, host) {
  if (
    !item ||
    item.url !== "https://" + host + "/" ||
    item.metric !== "pageviews" ||
    typeof item.domain !== "string" ||
    !item.domain ||
    !Array.isArray(item.estimates)
  )
    reject("response");
  const { observation, estimates, status } = item;
  // Only reach estimates can fold www into the indexed bare domain.
  // A measured lookup retains its requested host even for a publisher alias.
  const bare = host.replace(/^www\./, "");
  if (item.domain !== host && (status === "measured" || item.domain !== bare))
    reject("response");
  if (status === "measured") {
    if (
      !observation ||
      !number(observation.value) ||
      !periodValid(observation.period) ||
      typeof observation.source !== "string" ||
      !Array.isArray(observation.hosts) ||
      !observation.hosts.length ||
      !observation.hosts.every((h) => typeof h === "string") ||
      !(
        observation.hosts.includes(host) ||
        (observation.source === "ACPM" &&
          observation.hosts.length === 1 &&
          observation.hosts[0] === bare)
      ) ||
      estimates.length
    )
      reject("response");
    return;
  }
  const hasEstimates = estimates.length > 0;
  if (
    observation !== null ||
    (status !== "estimated" && status !== "unavailable") ||
    (status === "estimated") !== hasEstimates
  )
    reject("response");
  const identities = new Set();
  for (const e of estimates) {
    if (
      !e ||
      !periodValid(e.period) ||
      typeof e.basis !== "string" ||
      typeof e.model !== "string" ||
      !Array.isArray(e.flags) ||
      !e.flags.every((flag) =>
        [
          "wide-interval",
          "interval-only",
          "no-sitemap",
          "atypical",
          "includes-subdomains",
        ].includes(flag),
      ) ||
      !number(e.low) ||
      !number(e.high) ||
      e.high < e.low ||
      (e.value !== null &&
        (!number(e.value) || e.value < e.low || e.value > e.high))
    )
      reject("response");
    const key = groupKey(e);
    if (identities.has(key)) reject("response");
    identities.add(key);
  }
}

function groupKey(e) {
  const { kind, start, end } = e.period;
  return JSON.stringify([kind, start, end, e.basis, e.model]);
}
function record(row, item, scenario) {
  const e = scenario ?? item.observation;
  const out = {
    host: row.host,
    scope: item.observation?.hosts.join(" ") ?? item.domain,
    status: item.status,
    actual: row.actual,
    actualStart: row.start,
    actualEnd: row.end,
    period: e?.period,
    basis: e?.source ?? e?.basis,
    model: scenario?.model,
    flags: scenario?.flags ?? [],
    source: e?.sourceUrl,
    reason: item.reason,
    value: e?.value ?? null,
    low: scenario?.low,
    high: scenario?.high,
    factor: null,
    hit: null,
    inside: null,
    direction: null,
  };
  const verdict = (result) => ({ ...out, result });
  if (!scenario) return verdict(item.status);
  // Never infer a missing midpoint or turn a warning into a public point.
  if (
    out.flags.includes("interval-only") ||
    out.flags.includes("wide-interval")
  )
    out.value = null;
  if (row.actual === undefined)
    return verdict(out.value === null ? "range" : "estimated");
  if (row.start !== e.period.start || row.end !== e.period.end)
    return verdict("period");
  if (item.domain !== row.host || out.flags.includes("includes-subdomains"))
    return verdict("scope");
  const result = compareViews(out, row.actual, {
    high: "high",
    low: "low",
    equal: "equal",
  });
  return {
    ...out,
    ...result,
    result:
      out.value === null ? "range" : result.factor === null ? "zero" : "scored",
  };
}

export function analyze(rows, items) {
  if (!Array.isArray(items) || items.length !== rows.length) reject("response");
  const records = [],
    groups = new Map();
  const counts = {
    sites: rows.length,
    measured: 0,
    estimated: 0,
    unavailable: 0,
  };
  for (const [i, row] of rows.entries()) {
    const item = items[i];
    checkItem(item, row.host);
    counts[item.status]++;
    if (!item.estimates.length) records.push(record(row, item, null));
    for (const e of item.estimates) {
      const reading = record(row, item, e);
      records.push(reading);
      if (reading.inside === null) continue;
      const key = groupKey(e);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(reading);
    }
  }
  return {
    counts,
    records,
    comparisons: comparisons(items).map((group) => ({
      ...group,
      entries: group.entries.map(({ index, value }) => ({
        host: rows[index].host,
        value,
        scope: items[index].observation?.hosts[0] ?? items[index].domain,
      })),
    })),
    groups: [...groups.values()].map(summarize),
  };
}

function summarize(rows) {
  const { basis, model, period } = rows[0];
  const values = rows
    .map((r) => r.factor)
    .filter(Number.isFinite)
    .sort((a, b) => a - b);
  const n = values.length;
  return {
    basis,
    model,
    period,
    matched: rows.length,
    points: n,
    covered: rows.filter((r) => r.inside).length,
    hits: rows.filter((r) => r.hit).length,
    median: n ? (values[(n - 1) >> 1] + values[n >> 1]) / 2 : null,
    p90: n ? values[Math.ceil(n * 0.9) - 1] : null,
  };
}

// Export explicitly and locally. Keep both period columns, including for a
// rejected comparison, so a mismatch can be diagnosed from the file alone.
export function auditCSV(records) {
  return [
    [
      "host",
      "scope",
      "status",
      "basis",
      "model",
      "period",
      "start",
      "end",
      "pv",
      "low",
      "high",
      "flags",
      "reason",
      "actual_start",
      "actual_end",
      "actual_pv",
      "result",
      "factor",
      "direction",
      "strict_under_1.8",
      "in_interval",
      "source",
    ],
    ...records.map((r) => [
      r.host,
      r.scope,
      r.status,
      r.basis,
      r.model,
      r.period?.kind,
      r.period?.start,
      r.period?.end,
      r.value,
      r.low,
      r.high,
      r.flags.join(" "),
      r.reason,
      r.actualStart,
      r.actualEnd,
      r.actual,
      r.result,
      r.factor,
      r.direction,
      r.hit,
      r.inside,
      r.source,
    ]),
  ];
}
