import { requestJson } from "./public-analytics.js";
import { registeredDomain } from "./domain-rank.js";
import { summarize } from "./traffic.js";

const DAY = 86_400_000;
const publicCache = (seconds) => ({
  cf: { cacheEverything: true, cacheTtl: seconds },
});
const safeName = /^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,115}$/;
const monthDate = (time) => new Date(time).toISOString().slice(0, 10);
const fact = (label, value, unit = "") =>
  (typeof value === "number" && Number.isFinite(value) && value >= 0) ||
  (typeof value === "string" && value.trim().length > 0 && value.length <= 100)
    ? { label, value, unit }
    : null;

function ready(source, url, data, metric, sourceUrl, now, options) {
  const points = options.points ?? [];
  const facts = (options.facts ?? []).filter(Boolean);
  if (!points.length && !facts.length) return { status: "missing" };
  const summary = points.length ? summarize(points, "day", now) : null;
  if (summary && metric !== "pageviews") summary.anomaly = null;
  return {
    status: "ready",
    report: {
      status: "ready",
      source,
      sourceUrl,
      metric,
      url: url.href,
      sourceKind: options.sourceKind ?? "platform",
      measuredHost: data ?? url.hostname,
      points,
      facts,
      bucket: points.length ? "day" : null,
      summary,
      sourceTimezone: options.timezone,
      note: options.note,
      asOf: options.asOf,
    },
  };
}

function pointsFrom(rows, dateName, valueName) {
  const rowsByDate = new Map();
  for (const row of Array.isArray(rows) ? rows : []) {
    const stamp = row?.[dateName],
      value = row?.[valueName];
    const time = /^\d{4}-\d{2}-\d{2}$/.test(stamp)
      ? Date.parse(stamp + "T00:00:00Z")
      : NaN;
    if (Number.isFinite(time) && Number.isFinite(value) && value >= 0)
      rowsByDate.set(time, { time, views: value });
  }
  return [...rowsByDate.values()].sort((a, b) => a.time - b.time).slice(-30);
}

const ignoredRepoOwners = new Set([
  "topics",
  "orgs",
  "users",
  "search",
  "marketplace",
  "explore",
  "trending",
  "collections",
  "features",
  "settings",
  "dashboard",
  "about",
  "sponsors",
]);
function repo(url, domain) {
  const [owner, repository] = url.pathname.split("/").filter(Boolean);
  if (
    url.hostname !== domain ||
    !safeName.test(owner ?? "") ||
    !safeName.test(repository ?? "") ||
    ignoredRepoOwners.has(owner.toLowerCase())
  )
    return null;
  return [owner, repository.replace(/\.git$/, "")];
}

function npmName(url) {
  if (!["npmjs.com", "www.npmjs.com"].includes(url.hostname)) return null;
  const [, route, first, second] = url.pathname.split("/");
  if (route !== "package") return null;
  if (safeName.test(first ?? "")) return first;
  if (
    first?.startsWith("@") &&
    safeName.test(first.slice(1)) &&
    safeName.test(second ?? "")
  )
    return `${first}/${second}`;
  return null;
}

function pythonName(url) {
  const [, group, name] = url.pathname.split("/");
  return ["pypi.org", "www.pypi.org"].includes(url.hostname) &&
    group === "project" &&
    safeName.test(name ?? "")
    ? name
    : null;
}

function stackQuestion(url) {
  const id =
    /^\/questions\/(\d+)(?:\/|$)/.exec(url.pathname)?.[1] ??
    /^\/q\/(\d+)(?:\/|$)/.exec(url.pathname)?.[1];
  const sites = {
    "stackoverflow.com": "stackoverflow",
    "superuser.com": "superuser",
    "serverfault.com": "serverfault",
    "askubuntu.com": "askubuntu",
    "mathoverflow.net": "mathoverflow",
  };
  const site =
    sites[url.hostname] ??
    /^([a-z0-9][a-z0-9.-]*)\.stackexchange\.com$/.exec(url.hostname)?.[1];
  return id && site ? { id, site } : null;
}

function hfModel(url) {
  const parts = url.pathname.split("/").filter(Boolean);
  if (
    url.hostname !== "huggingface.co" ||
    parts.length < 2 ||
    !parts.slice(0, 2).every((item) => safeName.test(item)) ||
    [
      "datasets",
      "spaces",
      "docs",
      "models",
      "collections",
      "organizations",
      "api",
      "join",
      "settings",
      "search",
    ].includes(parts[0])
  )
    return null;
  return parts.slice(0, 2).map(encodeURIComponent).join("/");
}

function goatHost(url) {
  if (url.hostname === "stats.arp242.net")
    return { host: "stats.arp242.net", measured: "arp242.net" };
  if (/^[a-z0-9][a-z0-9-]*\.goatcounter\.com$/.test(url.hostname))
    return { host: url.hostname, measured: url.hostname };
  return null;
}

const DESCRIPTORS = [
  {
    source: "Matomo",
    browser: false,
    match: ({ hostname }) =>
      ["demo.matomo.cloud", "divezone.net", "www.divezone.net"].includes(
        hostname,
      ) && "divezone.net",
    async load({ url, now, fetcher }, site) {
      const api = new URL(
        "https://demo.matomo.cloud/index.php?module=API&method=VisitsSummary.get&idSite=1&period=day&date=last30&format=JSON",
      );
      return mapResponse(fetcher, api, publicCache(1200), (data) => {
        const rows = Object.entries(data ?? {})
          .map(([date, counts]) => ({ date, visits: counts?.nb_visits }))
          .filter(({ date }) => date < monthDate(now));
        return ready(
          "Matomo",
          url,
          site,
          "visits",
          "https://demo.matomo.cloud/",
          now,
          {
            points: pointsFrom(rows, "date", "visits"),
            timezone: "Europe/Paris",
            note: "Matomo 官方公开演示 · 按日访问次数",
          },
        );
      });
    },
  },
  {
    source: "GoatCounter",
    browser: true,
    match: goatHost,
    async load({ url, now, fetcher }, location) {
      const endpoint = new URL(`https://${location.host}/counter/TOTAL.json`);
      return mapResponse(fetcher, endpoint, publicCache(600), (data) =>
        ready(
          "GoatCounter",
          url,
          location.measured,
          "public-counter",
          endpoint.href,
          now,
          {
            facts: [fact("累计公开计数", numericCount(data?.count), "次")],
            note: "公开计数器的累计数值，口径和周期由该实例配置。",
          },
        ),
      );
    },
  },
  {
    source: "Stack Exchange",
    browser: true,
    match: stackQuestion,
    async load({ url, now, fetcher }, { id, site }) {
      const endpoint = new URL(
        `https://api.stackexchange.com/2.3/questions/${id}`,
      );
      endpoint.searchParams.set("site", site);
      return mapResponse(fetcher, endpoint, publicCache(1200), (data) => {
        const q = data?.items?.[0];
        return ready(
          "Stack Exchange",
          url,
          url.hostname,
          "question-views",
          url.href,
          now,
          {
            facts: [
              fact("问题累计浏览", q?.view_count, "次"),
              fact("回答", q?.answer_count, "条"),
              fact("得分", q?.score),
            ],
            note: "公开问题层级的累计数据。",
          },
        );
      });
    },
  },
  {
    source: "npm",
    browser: true,
    match: npmName,
    async load({ url, now, fetcher }, name) {
      const endpoint = new URL(
        `https://api.npmjs.org/downloads/range/last-month/${name.split("/").map(encodeURIComponent).join("/")}`,
      );
      return mapResponse(fetcher, endpoint, publicCache(7200), (data) =>
        ready("npm", url, name, "downloads", url.href, now, {
          points: pointsFrom(data?.downloads, "day", "downloads"),
          note: "软件包下载次数。",
        }),
      );
    },
  },
  {
    source: "PyPI Stats",
    browser: false,
    match: pythonName,
    async load({ url, now, fetcher }, name) {
      const endpoint = new URL(
        `https://pypistats.org/api/packages/${name.toLowerCase().replace(/[_.]+/g, "-")}/overall?mirrors=false`,
      );
      return mapResponse(fetcher, endpoint, publicCache(7200), (data) =>
        ready(
          "PyPI Stats",
          url,
          name,
          "downloads",
          "https://pypistats.org/packages/" + encodeURIComponent(name),
          now,
          {
            points: pointsFrom(
              data?.data?.filter((row) => row.category === "without_mirrors"),
              "date",
              "downloads",
            ),
            note: "软件包下载次数，排除镜像。",
          },
        ),
      );
    },
  },
  {
    source: "GitHub",
    browser: true,
    match: (url) => repo(url, "github.com"),
    async load(ctx, project) {
      return repoDetails(ctx, project, true);
    },
  },
  {
    source: "Gitee",
    browser: false,
    match: (url) => repo(url, "gitee.com"),
    async load(ctx, project) {
      return repoDetails(ctx, project, false);
    },
  },
  {
    source: "Hugging Face",
    browser: true,
    match: hfModel,
    async load({ url, now, fetcher }, model) {
      const endpoint = new URL(`https://huggingface.co/api/models/${model}`);
      return mapResponse(fetcher, endpoint, publicCache(1800), (data) =>
        ready("Hugging Face", url, data?.id ?? model, "model", url.href, now, {
          facts: [
            fact("近月模型下载", data?.downloads, "次"),
            fact("点赞", data?.likes, "个"),
          ],
          note: "模型下载和收藏由 Hugging Face 统计。",
        }),
      );
    },
  },
  {
    source: "百度统计",
    match: (url, config) =>
      config.baiduHost === url.hostname && config.baiduSiteId,
    async load({ url, now, fetcher, config }, id) {
      if (!config.baiduToken || !/^\d+$/.test(id))
        return { status: "disabled" };
      const api = new URL(
        "https://openapi.baidu.com/rest/2.0/tongji/report/getData",
      );
      api.search = new URLSearchParams({
        access_token: config.baiduToken,
        site_id: id,
        method: "trend/time/a",
        start_date: monthDate(now + 8 * 3600000 - 30 * DAY).replaceAll("-", ""),
        end_date: monthDate(now + 8 * 3600000 - DAY).replaceAll("-", ""),
        metrics: "pv_count,visitor_count",
        max_results: "0",
        gran: "day",
      }).toString();
      return mapResponse(fetcher, api, {}, (data) => {
        if (data?.error_code) return { status: "unavailable" };
        const rows = (data?.result?.items?.[0] ?? []).map((dimension, i) => ({
          date:
            typeof dimension?.[0] === "string"
              ? dimension[0].replaceAll("/", "-")
              : null,
          views: data.result.items[1]?.[i]?.[0],
        }));
        return ready(
          "百度统计",
          url,
          url.hostname,
          "pageviews",
          "https://tongji.baidu.com/api/manual/Chapter1/getData.html",
          now,
          {
            points: pointsFrom(rows, "date", "views"),
            timezone: "北京时间",
            sourceKind: "authorized-source",
            facts: [
              fact(
                "最新完整日访客",
                data?.result?.items?.[1]?.at(-1)?.[1],
                "人",
              ),
            ],
            note: "站主授权公开的站点报表。",
          },
        );
      });
    },
  },
  {
    source: "Cloudflare Radar",
    match: (url, config) => config.radarToken && registeredDomain(url.hostname),
    async load({ url, now, fetcher, config }, domain) {
      const api = new URL(
        `https://api.cloudflare.com/client/v4/radar/ranking/domain/${domain}`,
      );
      api.searchParams.set("includeTopLocations", "true");
      return mapResponse(
        fetcher,
        api,
        {
          headers: {
            Accept: "application/json",
            Authorization: `Bearer ${config.radarToken}`,
          },
        },
        (data) => {
          const details = data?.result?.details_0;
          const rawBucket = Number(details?.bucket);
          const groups = (details?.top_locations ?? [])
            .slice(0, 4)
            .map(({ locationName, rank }) =>
              fact(`${locationName}排名`, rank, "名"),
            );
          return ready(
            "Cloudflare Radar",
            url,
            domain,
            "popularity",
            `https://radar.cloudflare.com/domains/domain/${domain}`,
            now,
            {
              facts: [
                fact("全球排名", details?.rank, "名"),
                Number.isFinite(rawBucket) && rawBucket > 0
                  ? fact(
                      "全球排名分组",
                      `前 ${rawBucket.toLocaleString("zh-CN")}`,
                    )
                  : null,
                ...groups,
              ],
              asOf: data?.result?.meta?.dateRange?.[0]?.endTime?.slice(0, 10),
              note: "基于 Cloudflare DNS 流量的域名流行度。",
            },
          );
        },
      );
    },
  },
  {
    source: "Chrome UX Report",
    match: (url, config) => config.cruxKey && url.origin,
    async load({ url, now, fetcher, config }, origin) {
      const api = new URL(
        "https://chromeuxreport.googleapis.com/v1/records:queryRecord",
      );
      api.searchParams.set("key", config.cruxKey);
      const options = {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          origin,
          metrics: [
            "largest_contentful_paint",
            "interaction_to_next_paint",
            "cumulative_layout_shift",
          ],
        }),
      };
      return mapResponse(fetcher, api, options, (data) => {
        const record = data?.record;
        const value = (id) => record?.metrics?.[id]?.percentiles?.p75;
        const date = record?.collectionPeriod?.lastDate;
        return ready(
          "Chrome UX Report",
          url,
          origin,
          "experience",
          "https://developer.chrome.com/docs/crux/api/",
          now,
          {
            facts: [
              fact("最大内容绘制 P75", value("largest_contentful_paint"), "ms"),
              fact("交互响应 P75", value("interaction_to_next_paint"), "ms"),
              fact("布局偏移 P75", value("cumulative_layout_shift")),
            ],
            asOf: date
              ? `${date.year}-${String(date.month).padStart(2, "0")}-${String(date.day).padStart(2, "0")}`
              : undefined,
            note: "近 28 天的真实用户体验样本。",
          },
        );
      });
    },
  },
  {
    source: "PageSpeed Insights",
    match: (url, config) => config.pageSpeedKey && url.href,
    async load({ url, now, fetcher, config }, page) {
      const api = new URL(
        "https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
      );
      api.search = new URLSearchParams({
        url: page,
        key: config.pageSpeedKey,
        strategy: "mobile",
        category: "performance",
      }).toString();
      return mapResponse(fetcher, api, {}, (data) => {
        const score = data?.lighthouseResult?.categories?.performance?.score;
        return ready(
          "PageSpeed Insights",
          url,
          url.hostname,
          "experience",
          "https://pagespeed.web.dev/",
          now,
          {
            facts: [
              fact(
                "移动端性能",
                typeof score === "number" ? Math.round(score * 100) : null,
                "/ 100",
              ),
            ],
            asOf: data?.analysisUTCTimestamp?.slice(0, 10),
            note: "Lighthouse 移动端实验室测量。",
          },
        );
      });
    },
  },
];

function numericCount(value) {
  if (typeof value === "number") return value;
  const digits = typeof value === "string" ? value.replace(/[\s,]/g, "") : "";
  return /^\d+$/.test(digits) ? Number(digits) : null;
}

async function mapResponse(fetcher, url, settings, parse) {
  const response = await requestJson(fetcher, url, settings);
  if (response.status !== "ready") return response;
  return parse(response.data);
}

async function repoDetails({ url, now, fetcher, config }, project, github) {
  const [owner, name] = project.map(encodeURIComponent);
  const api = new URL(
    `https://${github ? "api.github.com" : "gitee.com/api/v5"}/repos/${owner}/${name}`,
  );
  const opts =
    github && config.githubToken
      ? {
          headers: {
            Accept: "application/json",
            Authorization: `Bearer ${config.githubToken}`,
          },
        }
      : publicCache(1200);
  return mapResponse(fetcher, api, opts, (data) =>
    ready(
      github ? "GitHub" : "Gitee",
      url,
      data?.full_name ?? url.hostname,
      "repository",
      url.href,
      now,
      {
        facts: [
          fact("Star", data?.stargazers_count, "个"),
          fact("Fork", data?.forks_count, "个"),
          fact(
            github ? "订阅" : "关注",
            github ? data?.subscribers_count : data?.watchers_count,
            "人",
          ),
          fact("开放议题", data?.open_issues_count, "条"),
        ],
        note: "公开仓库活跃度。",
      },
    ),
  );
}

export async function serviceResults(
  url,
  {
    now = Date.now(),
    fetcher = globalThis.fetch.bind(globalThis),
    config = {},
    browserOnly = false,
    retrySources,
  } = {},
) {
  return Promise.all(
    DESCRIPTORS.flatMap((provider) => {
      if (
        (browserOnly && !provider.browser) ||
        (retrySources && !retrySources.includes(provider.source))
      )
        return [];
      const target = provider.match(url, config);
      if (!target) return [];
      return [
        (async () => {
          try {
            return {
              source: provider.source,
              browser: Boolean(provider.browser),
              ...(await provider.load({ url, now, fetcher, config }, target)),
            };
          } catch {
            return {
              source: provider.source,
              browser: Boolean(provider.browser),
              status: "unavailable",
            };
          }
        })(),
      ];
    }),
  );
}
