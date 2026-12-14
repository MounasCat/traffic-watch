import { registeredDomain } from "./domain-rank.js";
import { tranco } from "./rank-history.js";
import { Problem, normalizeTarget, stableId } from "./public-url.js";
import campus from "./data/campus.json" with { type: "json" };

const day = 86400000;
export async function watch(db, input, now = Date.now()) {
  if (!/^[a-f0-9-]{36}$/.test(input?.id ?? ""))
    throw new Problem("关注标识无效。");
  const key = await stableId(input.id);
  if (input.remove === true) {
    await db
      .prepare("DELETE FROM rank_watch WHERE subscription = ?")
      .bind(key)
      .run();
    return { removed: true };
  }
  const domain = registeredDomain(normalizeTarget(input.url).hostname);
  const record = await db
    .prepare("SELECT domain FROM tranco_history WHERE domain = ?")
    .bind(domain)
    .first();
  if (!record && !Object.hasOwn(campus, domain))
    throw new Problem("暂时没有可持续更新的排名。");
  const expires = now + day * 30;
  await db
    .prepare(
      `INSERT INTO rank_watch(subscription,domain,expires) VALUES (?,?,?)
    ON CONFLICT(subscription) DO UPDATE SET expires=excluded.expires WHERE domain=excluded.domain`,
    )
    .bind(key, domain, expires)
    .run();
  return { domain, expires };
}

// The refresh route accepts no host input. Each due name is leased atomically.
export async function refresh(
  db,
  now = Date.now(),
  fetcher = (url, init) => fetch(url, init),
) {
  const defaults = Object.keys(campus);
  const query = `WITH targets(domain) AS (
     SELECT value FROM json_each(?) UNION SELECT domain FROM rank_watch WHERE expires > ?
  ) SELECT targets.domain FROM targets LEFT JOIN rank_jobs USING(domain)
  WHERE coalesce(next_refresh,0) <= ? ORDER BY coalesce(next_refresh,0), targets.domain LIMIT 10`;
  const { results } = await db
    .prepare(query)
    .bind(JSON.stringify(defaults), now, now)
    .all();
  const counts = { checked: 0, refreshed: 0, pending: 0 };
  for (const { domain } of results) {
    const lease = await db
      .prepare(
        `INSERT INTO rank_jobs(domain,next_refresh) VALUES (?,?)
      ON CONFLICT(domain) DO UPDATE SET next_refresh=excluded.next_refresh WHERE rank_jobs.next_refresh <= ?
      RETURNING domain`,
      )
      .bind(domain, now + 3600000, now)
      .first();
    if (!lease) continue;
    counts.checked++;
    const data = await tranco(new URL("https://" + domain), fetcher, {
      db,
      now,
    });
    if (["api", "cache"].includes(data.report?.listing?.origin)) {
      await db
        .prepare("UPDATE rank_jobs SET next_refresh=? WHERE domain=?")
        .bind(now + 20 * 3600000, domain)
        .run();
      counts.refreshed++;
    }
  }
  await db.batch([
    db.prepare("DELETE FROM rank_watch WHERE expires<=?").bind(now),
    db
      .prepare("DELETE FROM rank_jobs WHERE next_refresh<?")
      .bind(now - day * 30),
  ]);
  counts.pending = (
    await db.prepare(query).bind(JSON.stringify(defaults), now, now).all()
  ).results.length;
  return counts;
}
