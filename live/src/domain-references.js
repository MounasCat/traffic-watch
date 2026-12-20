import { dailyCounter } from "./counter-report.js";
import { localScope } from "./domestic.js";
import { domainPageviews } from "./pv-estimate.js";
import { getDomain } from "tldts";
import lists from "./data/reference-lists.json" with { type: "json" };
import { tranco } from "./rank-history.js";
import { registeredDomain } from "./domain-rank.js";
import { requestJson } from "./public-analytics.js";

const day = 86400;
const missing = { status: "missing" };
const outside = { status: "out-of-coverage" };
const fact = (label, value, unit = "") => ({ label, value, unit });
const publicJson = (fetcher, url, ttl = 3600) =>
  requestJson(fetcher, new URL(url), {
    cf: { cacheEverything: true, cacheTtl: ttl },
  });
const details = (
  source,
  url,
  measuredHost,
  metric,
  sourceUrl,
  facts,
  note,
  asOf,
) => ({
  status: "ready",
  report: {
    status: "ready",
    source,
    url: url.href,
    measuredHost,
    metric,
    sourceUrl,
    facts,
    note,
    points: [],
    asOf,
    sourceKind: "reference",
  },
});

// Inflate just one of 256 small blocks. Keep the full tables out of the client.
async function lookupBlock(list, key) {
  let index = 0;
  for (const char of key) index = (index * 31 + char.charCodeAt(0)) % 256;
  const encoded = list.blocks[index];
  if (!encoded) return null;
  const bytes = Uint8Array.from(atob(encoded), (char) => char.charCodeAt(0));
  const stream = new Response(bytes).body.pipeThrough(
    new DecompressionStream("gzip"),
  );
  const line = (await new Response(stream).text())
    .split("\n")
    .find((row) => row.startsWith(key + "\t"));
  return line ? line.split("\t").slice(1).map(Number) : null;
}

async function majestic(url) {
  const domain = registeredDomain(url.hostname);
  for (const host of new Set([url.hostname, domain])) {
    const row = await lookupBlock(lists.majestic, host);
    if (!row) continue;
    const [rank, tld, subnets, ips] = row;
    return details(
      "Majestic Million",
      url,
      host,
      "backlinks",
      `https://majestic.com/reports/majestic-million?domain=${host}`,
      [
        fact("全球外链排名", rank, "名"),
        fact("同顶级域名排名", tld, "名"),
        fact("引用子网", subnets, "个"),
        fact("引用 IP", ips, "个"),
      ],
      `${host} · 按链接到该域名的独立子网数排名。本站收录榜单前 10 万名。数据由 Majestic 提供（CC BY 3.0）。`,
      lists.majestic.date,
    );
  }
  return outside;
}

async function chromeRank(url) {
  // Protocol, hostname and port are all part of a CrUX origin.
  const row = await lookupBlock(lists.crux, url.origin);
  if (!row) return outside;
  return details(
    "CrUX 月度榜单",
    url,
    url.origin,
    "origin-rank",
    "https://github.com/zakird/crux-top-lists/tree/main/data/global",
    [
      fact("全球排名分组", `前 ${row[0].toLocaleString("zh-CN")}`),
      fact("统计月份", lists.crux.date),
    ],
    `${url.origin} · 根据符合 CrUX 采样条件的 Chrome 页面加载量分组。本站收录前 10 万分组，组内无精确名次。`,
    lists.crux.date,
  );
}

async function archive(url, fetcher) {
  const endpoint = new URL("https://archive.org/wayback/available");
  endpoint.searchParams.set("url", url.origin + url.pathname);
  const get = async (address) => {
    const result = await publicJson(fetcher, address, day);
    if (result.status !== "ready") return result;
    const item = result.data?.archived_snapshots?.closest;
    if (
      !item?.available ||
      item.status !== "200" ||
      !/^\d{14}$/.test(item.timestamp)
    )
      return missing;
    const link = new URL(item.url);
    if (
      link.hostname !== "web.archive.org" ||
      !["http:", "https:"].includes(link.protocol)
    )
      return missing;
    link.protocol = "https:";
    return {
      status: "ready",
      link: link.href,
      date: item.timestamp.replace(/^(\d{4})(\d{2})(\d{2}).*$/, "$1-$2-$3"),
    };
  };
  const earlyEndpoint = new URL(endpoint);
  earlyEndpoint.searchParams.set("timestamp", "19960101");
  const [latest, early] = await Promise.all([
    get(endpoint),
    get(earlyEndpoint),
  ]);
  const facts = [];
  if (latest.date) facts.push(fact("近期可见快照", latest.date));
  if (early.date) facts.push(fact("早期可见快照", early.date));
  if (!facts.length)
    return [latest, early].find((r) => r.status === "unavailable") ?? missing;
  return details(
    "Internet Archive",
    url,
    url.href,
    "archive",
    latest.link ?? early.link,
    facts,
    `${url.origin}${url.pathname} · Wayback Machine 对该网址返回的可打开快照；早期查询以 1996 年为起点，存档日期不代表建站日期。`,
  );
}

async function wikiLinks(url, fetcher) {
  const host = registeredDomain(url.hostname);
  const query = async (lang) => {
    const endpoint = new URL(`https://${lang}.wikipedia.org/w/api.php`);
    endpoint.search = new URLSearchParams({
      action: "query",
      list: "exturlusage",
      format: "json",
      euquery: "*." + host,
      euprotocol: "https",
      eunamespace: "0",
      eulimit: "50",
    });
    const result = await publicJson(fetcher, endpoint);
    if (result.status !== "ready") return result;
    const rows = result.data?.query?.exturlusage;
    if (!Array.isArray(rows)) return { status: "unavailable" };
    const pages = new Set();
    for (const row of rows) {
      if (!Number.isInteger(row.pageid) || typeof row.url !== "string")
        continue;
      let linked;
      try {
        linked = new URL(row.url).hostname;
      } catch {
        continue;
      }
      if (linked === host || linked?.endsWith("." + host))
        pages.add(row.pageid);
    }
    return {
      status: "ready",
      count: pages.size,
      continued: Boolean(result.data.continue),
      sample: rows.length,
    };
  };
  const [zh, en] = await Promise.all([query("zh"), query("en")]);
  const facts = [];
  for (const [name, result] of [
    ["中文", zh],
    ["英文", en],
  ]) {
    if (result.status === "ready")
      facts.push(
        fact(
          name + "条目样本",
          result.count,
          "篇" + (result.continued ? "（有后续记录）" : ""),
        ),
      );
  }
  if (!zh.count && !en.count)
    return [zh, en].find((r) => r.status === "unavailable") ?? missing;
  return details(
    "Wikipedia 外链索引",
    url,
    host,
    "references",
    `https://zh.wikipedia.org/wiki/Special:LinkSearch/https://*.${host}`,
    facts,
    `${host} 及子域 · 中文和英文维基百科各取首批最多 50 条 HTTPS 外链，按条目去重。` +
      (facts.length < 2 ? " 另一语言版本暂未返回结果。" : ""),
  );
}

async function registration(url, fetcher) {
  const host = getDomain(url.hostname);
  if (!host || registeredDomain(url.hostname) !== host) return missing;
  const bootstrap = await publicJson(
    fetcher,
    "https://data.iana.org/rdap/dns.json",
    day,
  );
  if (bootstrap.status !== "ready") return bootstrap;
  const tld = host.split(".").at(-1);
  const service = bootstrap.data?.services?.find(([suffixes]) =>
    suffixes.includes(tld),
  );
  const base = service?.[1]?.find((s) => s.startsWith("https://"));
  if (!base) return outside;
  const endpoint = new URL(
    "domain/" + host,
    base.endsWith("/") ? base : base + "/",
  );
  const result = await publicJson(fetcher, endpoint, day);
  if (result.status !== "ready") return result;
  if (result.data?.ldhName?.toLowerCase() !== host) return missing;
  const facts = [];
  for (const [action, label] of [
    ["registration", "注册日期"],
    ["last changed", "登记更新"],
    ["expiration", "登记到期"],
  ]) {
    const event = result.data.events?.find(
      (e) =>
        e.eventAction === action && /^\d{4}-\d{2}-\d{2}T/.test(e.eventDate),
    );
    if (event) facts.push(fact(label, event.eventDate.slice(0, 10)));
  }
  return facts.length
    ? details(
        "注册局 RDAP",
        url,
        host,
        "registration",
        endpoint.href,
        facts,
        `${host} · 通过 IANA 目录查询域名注册局。日期属于域名登记记录。`,
      )
    : missing;
}

const providers = [
  ["Majestic Million", majestic],
  ["CrUX 月度榜单", chromeRank],
  ["Internet Archive", archive],
  ["Wikipedia 外链索引", wikiLinks],
  ["注册局 RDAP", registration],
  ["Tranco", tranco],
];

export async function domainReferences(url, fetcher, options) {
  return Promise.all(
    providers.map(async ([source, load]) => {
      try {
        const result = await load(url, fetcher, options);
        if (
          result.report?.metric === "rank" &&
          !localScope(url) &&
          !dailyCounter(url) &&
          url.pathname === "/" &&
          !url.search
        ) {
          const pv = domainPageviews(url.hostname);
          if (pv) result.report.pvReference = pv;
        }
        return { source, ...result };
      } catch {
        return { source, status: "unavailable" };
      }
    }),
  );
}
