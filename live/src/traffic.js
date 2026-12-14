import { Problem, normalizeTarget, stableId } from "./public-url.js";

const HOUR = 3600000;
const DAY = 24 * HOUR;
const wikiApi = "https://wikimedia.org/api/rest_v1/metrics/pageviews";
const printHour = (ms) =>
  new Date(ms).toISOString().slice(0, 13).replace(/[-T]/g, "");
const printDate = (ms) => printHour(ms).slice(0, 8);
const bucketOf = (ms) => Math.floor(ms / HOUR) * HOUR;

export function trafficTarget(input) {
  if (typeof input !== "string") throw new Problem("请输入要查询的公开网址。");
  // Marketing parameters, anchors and credentials never enter stored analytics data.
  return normalizeTarget(input.trim().split(/[?#]/u, 1)[0]);
}

export function wikimediaRequest(url, now = Date.now()) {
  const match =
    /^([a-z][a-z0-9-]*)(?:\.m)?\.(wikipedia|wiktionary|wikibooks|wikiquote|wikisource|wikiversity|wikinews|wikivoyage)\.org$/i.exec(
      url.hostname,
    ) ??
    /^(commons|meta|species)\.(wikimedia)\.org$/i.exec(url.hostname) ??
    (/^(wikidata|mediawiki)\.org$/i.test(url.hostname)
      ? [null, "www", url.hostname.split(".")[0]]
      : /^www\.(wikidata|mediawiki)\.org$/i.test(url.hostname)
        ? [null, "www", url.hostname.split(".")[1]]
        : null);
  if (
    !match ||
    match[1] === "m" ||
    (match[1] === "www" && !["wikidata", "mediawiki"].includes(match[2]))
  )
    return null;
  const project = `${match[1]}.${match[2]}`;
  const start = Math.floor(now / DAY) * DAY;
  const article = /^\/wiki\/(.+)$/.exec(url.pathname)?.[1];
  if (article) {
    let title;
    try {
      title = encodeURIComponent(
        decodeURIComponent(article).replaceAll(" ", "_"),
      );
    } catch {
      throw new Problem("维基页面的网址编码有误。");
    }
    return {
      endpoint: `${wikiApi}/per-article/${project}/all-access/user/${title}/daily/${printDate(start - 30 * DAY)}/${printDate(start - DAY)}`,
      bucket: "day",
      url: `${url.origin}/wiki/${article}`,
    };
  }
  return {
    endpoint: `${wikiApi}/aggregate/${project}/all-access/user/hourly/${printHour(start - 15 * DAY)}/${printHour(start - HOUR)}`,
    bucket: "hour",
    url: `${url.origin}/`,
  };
}

export function wikiPoints(items) {
  if (!Array.isArray(items)) return [];
  const valid = new Map();
  for (const { timestamp, views } of items) {
    if (!/^\d{10}$/u.test(timestamp) || !Number.isInteger(views) || views < 0)
      continue;
    const time = Date.parse(
      `${timestamp.slice(0, 4)}-${timestamp.slice(4, 6)}-${timestamp.slice(6, 8)}T${timestamp.slice(8, 10)}:00:00Z`,
    );
    if (Number.isFinite(time)) valid.set(time, { time, views });
  }
  return [...valid.values()].sort((a, b) => a.time - b.time);
}

function median(values) {
  const sorted = values.toSorted((a, b) => a - b);
  const hi = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[hi] : (sorted[hi - 1] + sorted[hi]) / 2;
}

export function summarize(points, bucket, now = Date.now()) {
  const completed = points.filter(
    ({ time }) => bucket === "day" || time < bucketOf(now),
  );
  const last = completed.at(-1) ?? null;
  let anomaly = null;
  if (last) {
    const history = completed
      .slice(0, -1)
      .filter(({ time }) =>
        bucket === "day"
          ? new Date(time).getUTCDay() === new Date(last.time).getUTCDay()
          : new Date(time).getUTCHours() === new Date(last.time).getUTCHours(),
      )
      .map(({ views }) => views);
    if (history.length >= (bucket === "day" ? 3 : 6)) {
      const center = median(history);
      const mad = median(history.map((v) => Math.abs(v - center)));
      const spread = Math.max(5, center * 0.1, 3 * 1.4826 * mad);
      const lower = Math.max(0, Math.floor(center - spread));
      const upper = Math.ceil(center + spread);
      anomaly = {
        center,
        lower,
        upper,
        historical: history.length,
        direction:
          last.views > upper ? "up" : last.views < lower ? "down" : "normal",
      };
    }
  }
  const nearest = points.at(-1) ?? null;
  const recent =
    nearest &&
    points
      .filter(({ time }) => time > nearest.time - DAY)
      .reduce((sum, { views }) => sum + views, 0);
  return {
    last,
    nearest,
    recent,
    total: points.reduce((sum, { views }) => sum + views, 0),
    anomaly,
  };
}

export async function wikiTraffic(request) {
  let response;
  try {
    response = await fetch(request.endpoint, {
      headers: {
        "User-Agent": "TrafficWatchPortfolio/4.0 (public analytics dashboard)",
      },
      signal: AbortSignal.timeout(8000),
      cf: { cacheEverything: true, cacheTtl: 300 },
    });
  } catch {
    throw new Problem("Wikimedia 统计接口暂时不可用，请稍后重试。", 503);
  }
  if (response.status === 404)
    return {
      status: "missing",
      source: "Wikimedia",
      url: request.url,
      bucket: request.bucket,
      points: [],
    };
  if (!response.ok)
    throw new Problem("Wikimedia 统计接口暂时不可用，请稍后重试。", 503);
  const points = wikiPoints((await response.json()).items);
  return {
    status: points.length ? "ready" : "missing",
    source: "Wikimedia Pageviews",
    sourceKind: "wiki",
    url: request.url,
    bucket: request.bucket,
    points,
    summary: summarize(points, request.bucket),
  };
}

export async function firstPartyReport(db, url, self, now = Date.now()) {
  const { hostname: host, origin } = url;
  const base = { url: `${origin}/`, host, bucket: "hour", points: [] };
  const own = host === self;
  if (!own) {
    const site = await db
      .prepare("SELECT verified_at FROM traffic_sites WHERE host = ?")
      .bind(host)
      .first();
    if (!site?.verified_at) return { ...base, status: "unconnected" };
  }
  const end = bucketOf(now);
  const rows = await db
    .prepare(
      "SELECT hour, views FROM traffic_hourly WHERE host = ? AND hour >= ? ORDER BY hour",
    )
    .bind(host, end - 15 * DAY)
    .all();
  const source = own ? "本看板 · 服务端页面请求" : "站点授权 · 页面浏览事件";
  const sorted = rows.results;
  if (!sorted.length)
    return { ...base, status: "waiting", source, sourceKind: "first-party" };
  const hours = new Map(sorted.map(({ hour, views }) => [hour, views]));
  const points = [];
  for (let time = sorted[0].hour; time <= end; time += HOUR)
    points.push({ time, views: hours.get(time) ?? 0 });
  return {
    ...base,
    status: "ready",
    source,
    sourceKind: "first-party",
    points,
    summary: summarize(points, "hour", now),
  };
}

const newId = () => crypto.randomUUID().replaceAll("-", "");

export async function startSetup(db, url, client, self, now = Date.now()) {
  if (url.hostname === self || wikimediaRequest(url, now))
    throw new Problem("这个站点已有流量来源。");
  const current = await db
    .prepare("SELECT * FROM traffic_sites WHERE host = ?")
    .bind(url.hostname)
    .first();
  if (current) return current;
  const day = Math.floor(now / DAY);
  const key = `tracking-setup:${await stableId(`${day}:${client}`)}`;
  const granted = await db
    .prepare(
      `INSERT INTO request_budget (bucket, expires_at, count) VALUES (?, ?, 1)
    ON CONFLICT(bucket) DO UPDATE SET count = count + 1 WHERE count < 8 RETURNING count`,
    )
    .bind(key, (day + 1) * DAY)
    .first();
  if (!granted) throw new Problem("今天已达到站点接入请求上限。", 429);
  await db
    .prepare("DELETE FROM request_budget WHERE expires_at < ?")
    .bind(now)
    .run();
  await db
    .prepare(
      "INSERT OR IGNORE INTO traffic_sites (host, collector_id, proof) VALUES (?, ?, ?)",
    )
    .bind(url.hostname, newId(), newId())
    .run();
  return db
    .prepare("SELECT * FROM traffic_sites WHERE host = ?")
    .bind(url.hostname)
    .first();
}

export async function verifySite(db, url, resolve = fetch, now = Date.now()) {
  const site = await db
    .prepare("SELECT * FROM traffic_sites WHERE host = ?")
    .bind(url.hostname)
    .first();
  if (!site) throw new Problem("请先生成该站点的接入配置。", 404);
  if (site.verified_at) return site;
  const name = `_traffic-watch.${site.host}`;
  const dns = new URL("https://dns.google/resolve");
  dns.searchParams.set("name", name);
  dns.searchParams.set("type", "TXT");
  let data;
  try {
    const response = await resolve(dns, { signal: AbortSignal.timeout(5000) });
    if (!response.ok) throw new Error("DNS upstream");
    data = await response.json();
  } catch {
    throw new Problem("DNS 查询暂时不可用，请稍后重试。", 503);
  }
  const valid = data.Answer?.some(
    (answer) =>
      answer.type === 16 &&
      answer.name?.toLowerCase().replace(/\.$/, "") === name &&
      answer.data?.replaceAll('"', "") === `traffic-watch=${site.proof}`,
  );
  if (!valid)
    throw new Problem(
      "尚未找到匹配的 TXT 记录，请检查域名配置并等待 DNS 生效。",
      409,
    );
  await db
    .prepare(
      "UPDATE traffic_sites SET verified_at = ? WHERE host = ? AND verified_at IS NULL",
    )
    .bind(now, site.host)
    .run();
  return { ...site, verified_at: now };
}

export async function countPage(db, host, now = Date.now()) {
  await db
    .prepare(
      `INSERT INTO traffic_hourly (host, hour, views) VALUES (?, ?, 1)
    ON CONFLICT(host, hour) DO UPDATE SET views = views + 1`,
    )
    .bind(host, bucketOf(now))
    .run();
}

export async function collect(db, collector, origin, now = Date.now()) {
  if (!/^[a-f0-9]{32}$/.test(collector ?? "")) return false;
  let url;
  try {
    url = new URL(origin ?? "");
  } catch {
    return false;
  }
  if (url.protocol !== "https:" || url.origin !== origin) return false;
  const site = await db
    .prepare(
      "SELECT host FROM traffic_sites WHERE collector_id = ? AND verified_at IS NOT NULL",
    )
    .bind(collector)
    .first();
  if (site?.host !== url.hostname || url.port) return false;
  await countPage(db, site.host, now);
  return true;
}

export function setupResponse(site, monitorOrigin) {
  return {
    host: site.host,
    verified: Boolean(site.verified_at),
    record: `_traffic-watch.${site.host}`,
    value: `traffic-watch=${site.proof}`,
    snippet: `<script defer src="${monitorOrigin}/tracker.js" data-traffic-site="${site.collector_id}"></script>`,
  };
}
