import campus from "./data/campus.json" with { type: "json" };
import { ranksFor, registeredDomain } from "./domain-rank.js";
import { requestJson } from "./public-analytics.js";

const hour = 3_600_000;
const retention = 7 * 24 * hour;
const archiveRetention = 90 * 24 * hour;

function validatedRows(rows) {
  const byDate = new Map();
  for (const row of Array.isArray(rows) ? rows : []) {
    const { date, rank } = row ?? {};
    if (
      typeof date !== "string" ||
      !/^\d{4}-\d{2}-\d{2}$/.test(date) ||
      !Number.isFinite(Date.parse(date)) ||
      new Date(date).toISOString().slice(0, 10) !== date ||
      !Number.isInteger(rank) ||
      rank < 1 ||
      rank > 1_000_000
    )
      continue;
    byDate.set(date, { date, rank });
  }
  return [...byDate.values()]
    .sort((a, b) => b.date.localeCompare(a.date))
    .slice(0, 90);
}

async function lastHistory(db, host, now) {
  if (!db) return null;
  try {
    const cached = await db
      .prepare(
        "SELECT fetched_at, entries FROM tranco_history WHERE domain = ? AND fetched_at > ?",
      )
      .bind(host, now - archiveRetention)
      .first();
    if (!cached) return null;
    const rows = validatedRows(JSON.parse(cached.entries));
    if (rows.length) return { rows, fetchedAt: cached.fetched_at };
  } catch {
    console.warn("Tranco cache read unavailable");
  }
  return null;
}

async function remember(db, host, rows, now) {
  if (!db) return;
  try {
    await db.batch([
      db
        .prepare(
          `INSERT INTO tranco_history (domain, fetched_at, latest_date, entries) VALUES (?, ?, ?, ?)
        ON CONFLICT(domain) DO UPDATE SET fetched_at = excluded.fetched_at,
          latest_date = excluded.latest_date, entries = excluded.entries
        WHERE excluded.latest_date >= tranco_history.latest_date
          AND excluded.fetched_at > tranco_history.fetched_at`,
        )
        .bind(host, now, rows[0].date, JSON.stringify(rows)),
      db
        .prepare(
          "DELETE FROM tranco_history WHERE domain IN (SELECT domain FROM tranco_history WHERE fetched_at <= ? LIMIT 50)",
        )
        .bind(now - archiveRetention),
    ]);
  } catch {
    console.warn("Tranco cache write unavailable");
  }
}

export async function tranco(url, fetcher, { db, now = Date.now() } = {}) {
  const fallback = ranksFor(url);
  const host = fallback?.measuredHost ?? registeredDomain(url.hostname);
  const sourceUrl = `https://tranco-list.eu/api/ranks/domain/${host}`;
  const cached = await lastHistory(db, host, now);
  const report = (rows, origin) => {
    const { rank, date } = rows[0];
    return {
      status: "ready",
      report: {
        status: "ready",
        source: "Tranco",
        sourceKind: "ranking",
        metric: "rank",
        url: url.href,
        measuredHost: host,
        points: [],
        sourceUrl,
        listing: { rank, date, coverage: 1_000_000, history: rows, origin },
      },
    };
  };
  const minDate = fallback?.listing.date ?? "";
  const usable =
    cached &&
    now - cached.fetchedAt < retention &&
    cached.rows[0].date >= minDate;
  if (usable && now - cached.fetchedAt < 6 * hour)
    return report(cached.rows, "cache");
  const result = await requestJson(fetcher, new URL(sourceUrl));
  const rows =
    result.data?.domain === host ? validatedRows(result.data.ranks) : [];
  if (
    rows.length &&
    rows[0].date >= minDate &&
    (!usable || rows[0].date >= cached.rows[0].date)
  ) {
    const combined = validatedRows([...(cached?.rows ?? []), ...rows]);
    const cutoff = Date.parse(rows[0].date) - 89 * 86400000;
    const history = combined.filter((row) => Date.parse(row.date) >= cutoff);
    await remember(db, host, history, now);
    return report(history, "api");
  }
  if (usable && (result.status === "unavailable" || rows.length))
    return report(cached.rows, "stale");
  if (campus[host]?.[0]?.date >= minDate)
    return report(campus[host], "snapshot");
  if (fallback) return { status: "ready", report: fallback };
  return result.status === "unavailable"
    ? result
    : { status: "out-of-coverage" };
}
