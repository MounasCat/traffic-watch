import { Problem, stableId } from "../public-url.js";
import { json } from "./http.js";

const minute = 60_000;
// Fixed UTC minutes. The UI needs two requests per lookup, and the HTTP
// scheduler may run 20 ranking batches and 40 data batches in one pass.
const limits = {
  quiz: { client: 20, total: 300 },
  query: { client: 60, total: 600 },
  manage: { client: 20, total: 120 },
  refresh: { client: 65, total: 120 },
};

export class BudgetExceeded extends Problem {
  constructor(seconds) {
    super(`请求过于频繁，请在 ${seconds} 秒后重试。`, 429);
    this.seconds = seconds;
  }

  response(envelope) {
    const error = envelope
      ? {
          ...envelope,
          error: {
            code: -32029,
            message: this.message,
            data: { retryAfter: this.seconds },
          },
        }
      : { error: this.message };
    const result = json(error, this.status);
    result.headers.set("Retry-After", String(this.seconds));
    return result;
  }
}

// Read both caps and debit both counters in one SQLite statement. A rejected
// client must not consume the shared allowance, even on concurrent Workers.
const reserve = `
  WITH caps(key, maximum) AS (VALUES (?, ?), (?, ?))
  INSERT INTO request_budget (bucket, expires_at, count)
  SELECT key, ?, ? FROM caps
  WHERE NOT EXISTS (
    SELECT 1 FROM caps JOIN request_budget ON bucket = key WHERE count + ? > maximum
  )
  ON CONFLICT(bucket) DO UPDATE SET count = count + excluded.count
  RETURNING bucket, count`;

export async function takeBudget(
  db,
  request,
  group,
  now = Date.now(),
  cost = 1,
) {
  const limit = limits[group];
  if (!Number.isSafeInteger(cost) || cost < 1 || cost > limit.client)
    throw new RangeError("Invalid reservation size");
  const expires = (Math.floor(now / minute) + 1) * minute;
  // Only the edge supplies this header. Never use a caller's forwarded chain.
  const client = request.headers.get("CF-Connecting-IP") || "anonymous";
  const shared = `api:${group}:${expires}`;
  const individual = shared + ":" + (await stableId(shared + ":" + client));
  const { results } = await db
    .prepare(reserve)
    .bind(shared, limit.total, individual, limit.client, expires, cost, cost)
    .all();
  if (!results.length)
    throw new BudgetExceeded(Math.ceil((expires - now) / 1000));
  if (results.some((row) => row.bucket === shared && row.count === cost)) {
    await db
      .prepare("DELETE FROM request_budget WHERE expires_at <= ?")
      .bind(now)
      .run();
  }
}
