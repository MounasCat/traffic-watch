import snapshot from "./data/dap.json" with { type: "json" };

export function dapReports(url) {
  const host = url.hostname;
  if (!Object.hasOwn(snapshot.hosts, host)) return [];
  const [visits, views, estimate, lower, upper] = snapshot.hosts[host];
  const common = {
    status: "ready",
    measuredHost: host,
    url: url.origin + "/",
    points: [],
    asOf: snapshot.end,
    periodStart: snapshot.start,
    sourceUrl: "https://analytics.usa.gov/data/",
  };
  const reports = [
    {
      ...common,
      metric: "visits",
      source: "美国 DAP",
      sourceKind: "public-analytics",
      facts: [
        { label: "30 天访问次数", value: visits, unit: "次" },
        { label: "30 天浏览量", value: views, unit: "PV" },
      ],
      note: `${host} · ${snapshot.start} 至 ${snapshot.end}。美国政府公开统计快照，按完整主机名匹配，覆盖参与 DAP 的页面。`,
    },
  ];
  if (estimate != null)
    reports.push({
      ...common,
      source: "跨域估算实验",
      metric: "visit-study",
      sourceKind: "experiment",
      facts: [
        { label: "模型估算", value: estimate, unit: "次" },
        { label: "实测访问次数", value: visits, unit: "次" },
        { label: "区间下限", value: lower, unit: "次" },
        { label: "区间上限", value: upper, unit: "次" },
      ],
      note: `${host} · ${snapshot.start} 至 ${snapshot.end}。用同期 PV、Chrome 热度和外链等估算 30 天访问次数。五折验证按根域名分组，测试 ${snapshot.samples} 个主机，90% 目标区间实测覆盖 ${(snapshot.model.coverage * 100).toFixed(1)}%。`,
    });
  return reports;
}

export function studyPage(template) {
  return template
    .replace("{{samples}}", snapshot.samples)
    .replace("{{groups}}", snapshot.groups)
    .replace("{{proxy}}", snapshot.proxy.medianFactor)
    .replace("{{factor}}", snapshot.model.medianFactor)
    .replace("{{coverage}}", (snapshot.model.coverage * 100).toFixed(2));
}

export const dapUrl = snapshot.source;
export const initialEnd = snapshot.end;
const day = 86400000;
const date = (ms) => new Date(ms).toISOString().slice(0, 10);
function bucket(host) {
  let hash = 0;
  for (const char of host) hash = (hash * 31 + char.charCodeAt(0)) | 0;
  return hash & 31;
}

export function parseDap(data, now) {
  const ranges = data.query?.dateRanges;
  const time = Date.parse(data.taken_at);
  if (
    data.name !== "top-100000-domains-30-days" ||
    ranges?.length !== 1 ||
    ranges[0].startDate !== "30daysAgo" ||
    ranges[0].endDate !== "yesterday" ||
    !Number.isFinite(time) ||
    time > now + 300000 ||
    !Array.isArray(data.data)
  )
    throw Error("format");
  const end = date(time - day);
  const blocks = Array.from({ length: 32 }, () => ({}));
  let matched = 0;
  for (const { hostname: host, visits, pageviews } of data.data) {
    if (typeof host !== "string" || !Object.hasOwn(snapshot.hosts, host))
      continue;
    if (![visits, pageviews].every((n) => /^[1-9]\d{0,12}$/.test(String(n))))
      continue;
    const block = blocks[bucket(host)];
    if (Object.hasOwn(block, host)) throw Error("duplicate");
    block[host] = [+visits, +pageviews, end];
    matched++;
  }
  if (matched < Object.keys(snapshot.hosts).length * 0.7)
    throw Error("coverage");
  return { blocks, end, matched };
}

export async function storeDap(db, data, now) {
  const { blocks, end, matched } = parseDap(data, now);
  const old = (
    await db.prepare("SELECT id, hosts, period FROM dap_blocks").all()
  ).results;
  const current = old[0]?.period ?? initialEnd;
  if (end < current) throw Error("older");
  if (end === current) return "unchanged";
  for (const row of old)
    blocks[row.id] = { ...JSON.parse(row.hosts), ...blocks[row.id] };
  // All shards are replaced in one transaction. Hosts missing this round
  // retain their own observation date, even when other hosts advance.
  // Keep the previous observation in the same transaction as the new one.
  // A retained value in a later export is never an additional observation.
  await db.batch([
    db
      .prepare(
        "INSERT OR IGNORE INTO dap_history(id,period,hosts) SELECT id,period,hosts FROM dap_blocks WHERE period < ?",
      )
      .bind(end),
    db
      .prepare("DELETE FROM dap_history WHERE period < date(?, '-89 days')")
      .bind(end),
    ...blocks.map((block, id) =>
      db
        .prepare(
          `INSERT INTO dap_blocks(id,period,hosts,matched) VALUES (?,?,?,?)
    ON CONFLICT(id) DO UPDATE SET period=excluded.period,hosts=excluded.hosts,
    matched=excluded.matched WHERE period < excluded.period`,
        )
        .bind(id, end, JSON.stringify(block), matched),
    ),
  ]);
  return "updated";
}

export async function dapReportsFor(db, url) {
  const reports = dapReports(url);
  if (!reports.length) return reports;
  const host = url.hostname;
  // Let SQLite project one exact hostname per period, not the entire shard.
  const path = '$."' + host + '"';
  const id = bucket(host);
  const { results } = await db
    .prepare(
      `SELECT period,json_extract(hosts,?) AS observation FROM dap_history WHERE id=?
     UNION ALL SELECT period,json_extract(hosts,?) FROM dap_blocks WHERE id=?
     ORDER BY period`,
    )
    .bind(path, id, path, id)
    .all();
  const latest = results.at(-1)?.period ?? initialEnd;
  const actual = reports[0];
  const values = new Map([[initialEnd, snapshot.hosts[host].slice(0, 2)]]);
  for (const row of results) {
    if (!row.observation) continue;
    const [visits, views, end] = JSON.parse(row.observation);
    if (end > initialEnd && end <= row.period) values.set(end, [visits, views]);
  }
  const last = [...values.keys()].sort().at(-1);
  const cutoff = date(Date.parse(latest) - 89 * day);
  actual.windows = [...values]
    .filter(([end]) => end >= cutoff || end === last)
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([end, [visits, views]]) => ({
      start: date(Date.parse(end) - 29 * day),
      end,
      visits,
      views,
    }));
  const current = actual.windows.at(-1);
  actual.asOf = current.end;
  actual.periodStart = current.start;
  actual.sourceUrl = dapUrl;
  actual.datasetEnd = latest;
  actual.facts[0].value = current.visits;
  actual.facts[1].value = current.views;
  actual.note =
    host +
    " · " +
    current.start +
    " 至 " +
    current.end +
    "。美国 DAP 公开统计，覆盖该主机参与统计的页面。" +
    (last < latest
      ? "最新报表截至 " + latest + "，未收录该主机，保留最近一期实测值。"
      : "");
  return reports;
}
