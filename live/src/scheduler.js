import { refresh } from "./watch.js";
import { refreshSources } from "./updates.js";

const minute = 60000;
const day = 1440 * minute;
const tenInBeijing = 120 * minute;
export const dailySlot = (now) =>
  Math.floor((now - tenInBeijing) / day) * day + tenInBeijing;

export async function activity(db, native) {
  const { results } = await db
    .prepare(
      "SELECT channel,started,finished,run_after,result FROM update_activity",
    )
    .all();
  const last = Object.fromEntries(
    results.map((row) => [
      row.channel,
      {
        started: row.started,
        finished: row.finished,
        ...(row.channel === "clock" ? { runAfter: row.run_after } : {}),
        summary: row.result ? JSON.parse(row.result) : null,
      },
    ]),
  );
  return {
    mode: native ? "native" : "http",
    lastNative: last.clock ?? null,
    lastHttp: { ranks: last.ranks ?? null, sources: last.sources ?? null },
  };
}

// Only completed, non-empty batches count. Reading status and visiting the site
// cannot advance either deadline. Store aggregate counts only.
export async function recordBatch(db, channel, started, result) {
  if (!result.checked) return;
  const { checked, refreshed, failed, added, review, pending } = result;
  await db
    .prepare(
      `INSERT INTO update_activity(channel,started,finished,result)
    VALUES(?,?,?,?) ON CONFLICT(channel) DO UPDATE SET
    started=excluded.started,finished=excluded.finished,result=excluded.result
    WHERE excluded.started >= update_activity.started`,
    )
    .bind(
      channel,
      started,
      Date.now(),
      JSON.stringify({ checked, refreshed, failed, added, review, pending }),
    )
    .run();
}

// A process restart, overlapping Cron events, or a backlog cannot start
// another owner until the lease expires. No public endpoint calls this path.
export async function runClock(
  db,
  { clock = Date.now, ranks = refresh, sources = refreshSources } = {},
) {
  const start = clock();
  const slot = dailySlot(start);
  const lease = start + 10 * minute;
  const claimed = await db
    .prepare(
      `INSERT INTO update_activity(channel,started,run_after)
    VALUES('clock',?,?) ON CONFLICT(channel) DO UPDATE SET
      retries=CASE WHEN started<? THEN 0 ELSE retries END,
      retry_at=CASE WHEN started<? THEN NULL ELSE retry_at END,
      started=excluded.started, finished=NULL, run_after=excluded.run_after, result=NULL
    WHERE run_after<=excluded.started RETURNING retries,retry_at`,
    )
    .bind(start, lease, slot, slot)
    .first();
  if (!claimed) return null;

  // A single tick is bounded. Spill large queues over subsequent ticks; jobs
  // keep their own D1 due dates and leases even if a tick is interrupted.
  const summary = {};
  let more = false,
    retry = false,
    partial = false;
  for (const [kind, process, limit] of [
    ["sources", sources, 4],
    ["ranks", ranks, 2],
  ]) {
    const total = (summary[kind] = { checked: 0 });
    try {
      for (let i = 0; i < limit; i++) {
        const result = await process(db, clock());
        for (const k of ["checked", "refreshed", "failed", "added", "review"])
          if (Number.isInteger(result[k]))
            total[k] = (total[k] ?? 0) + result[k];
        total.pending = result.pending;
        if (
          result.inFlight ||
          !result.pending ||
          !result.checked ||
          clock() - start > 150000
        ) {
          if (result.inFlight) more = true;
          break;
        }
      }
      if (total.pending) more = true;
      if (total.failed || total.review) partial = true;
      if (kind === "ranks" && total.refreshed < total.checked) retry = true;
    } catch {
      total.error = true;
      retry = true;
    }
  }
  const end = clock();
  // Draining a large annual queue must not consume an outstanding hourly
  // ranking retry while the individual domains are still cooling down.
  const retryDue = claimed.retry_at !== null && claimed.retry_at <= start;
  const attempts = claimed.retries + Number(retryDue);
  let retryAt = retryDue ? null : claimed.retry_at;
  if (retry && attempts < 2) retryAt ??= end + 60 * minute;
  const next = Math.min(
    slot + day,
    more ? end + minute : Infinity,
    retryAt ?? Infinity,
  );
  summary.state = more
    ? "pending"
    : retryAt
      ? "retry"
      : retry || partial
        ? "partial"
        : "complete";
  await db
    .prepare(
      `UPDATE update_activity SET finished=?,run_after=?,retries=?,retry_at=?,result=?
    WHERE channel='clock' AND started=? AND run_after=?`,
    )
    .bind(end, next, attempts, retryAt, JSON.stringify(summary), start, lease)
    .run();
  return summary;
}

export async function scheduled(controller, env) {
  if (env.UPDATE_MODE !== "native")
    throw new Error("Native clock not configured");
  const result = await runClock(env.DB);
  if (result)
    console.log("Scheduled update", controller.cron, JSON.stringify(result));
}
