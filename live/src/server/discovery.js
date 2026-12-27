import { isEnglishPath } from "../dashboard-path.js";
// Keep the public sitemap deliberately small. A lookup can target any host,
// and indexed copies of a result page could imply we measured that site.
const pages = {
  "/": [
    "网站流量查询与月度 PV 估算 · 流量观察",
    "输入网址，查看可追溯的公开浏览量、流量估算区间和排名。对比多个网站的变化趋势，核对来源和统计日期。开源，可自托管。",
  ],
  "/challenge": [
    "站长实测 · 核对网站月度 PV 估算误差",
    "用相同月份和统计范围的实际浏览量，核对网站流量估算、误差倍数与参考区间。实际 PV 仅在浏览器中处理。",
  ],
  "/guide": [
    "网站流量怎么看？PV、访问次数与排名的区别 · 流量观察",
    "用苏州市政府年报和中文博客的公开计数，学会核对网站访问量、辨别全站 PV 与估算区间，避免把年度数据直接换算成月度流量。",
  ],
  "/lab": [
    "批量核验与月度 PV 预测 · 流量观察",
    "批量核对最多 20 个网站的公开数据和估算误差，或根据一个完整月份的逐日浏览量预测下个月。真实 PV 在浏览器本地处理。",
  ],
  "/blind": [
    "一个网址，月浏览量能估多准？ · 流量观察",
    "核对两份真实月报，看看同一个估算模型为什么相差 1.15 倍和 2,042 倍。也可在浏览器内私下核验自己的 11 月全站 PV，支持逐日 CSV。",
  ],
  "/stability": [
    "同一个流量估值，能用几个月？｜流量观察",
    "拖动估值，逐月核对 38 个网站的 231 份公开月报。看看为什么有 13 个站连事后选值也无法让所有月份的误差都低于 1.8 倍。",
  ],
  "/benchmark": [
    "只给网址，月浏览量能估多准？ · 流量观察",
    "按网站核对真实月浏览量与预先保存的估值。比较结构模型、自动查找上月计数和修复后复测，查看备案样本与统计范围。",
  ],
  "/quiz": [
    "10 个网址和 334 个网址，哪站月浏览量更高？ · 流量观察",
    "用三组真实网站考考你的判断。选择你认为月浏览量更高的站，揭晓 2026 年 11 月的公开计数，再核对每个站的来源。",
  ],
  "/en": [
    "Website traffic analysis and pageview trends · Traffic Watch",
    "Explore traffic, pageviews, rankings and public sources. Compare sites, follow changes, read annual reports and check the accuracy of traffic estimates.",
  ],
  "/en/check": [
    "Historical website traffic checker · Traffic Watch",
    "Look up reported pageviews or an estimated range for a website. Check the dates, domains and sources, then compare with your own analytics.",
  ],
  "/en/compare": [
    "Saved traffic comparisons · Traffic Watch",
    "Compare pageviews, visits or ranks for up to four websites. Inspect reporting dates, source coverage and unusual traffic, then download the chart as CSV.",
  ],
  "/en/challenge": [
    "Check a traffic estimate against your analytics · Traffic Watch",
    "Compare a historical traffic estimate with your own pageviews for the same period and hosts. Your analytics count stays in your browser.",
  ],
  "/en/lab": [
    "Batch traffic checks and monthly pageview forecasts · Traffic Watch",
    "Check traffic estimates for up to 20 sites or forecast next month from daily pageviews. Your analytics counts stay in your browser.",
  ],
  "/en/blind": [
    "Check a small website’s pageview estimate · Traffic Watch",
    "Compare two published cases with errors of 1.15× and 2,042×. Check your own November pageviews and daily CSV in your browser.",
  ],
  "/en/stability": [
    "How long does a traffic estimate last? · Traffic Watch",
    "Try a fixed estimate against 231 monthly reports from 38 websites. See why 13 sites miss the 1.8× target in at least one month even with hindsight.",
  ],
  "/en/benchmark": [
    "Website traffic estimation accuracy for small sites · Traffic Watch",
    "Explore November 2026 pageview errors for Chinese-language sites. Compare estimates made before seeing the counts with a later replay and export the data.",
  ],
  "/en/quiz": [
    "10 URLs vs 334. Which site had more views? · Traffic Watch",
    "Guess the busier site in three matchups. Reveal real November 2026 pageviews and check each public counter. No sign-up required.",
  ],
  "/en/guide": [
    "Pageviews, visits and unique visitors explained · Traffic Watch",
    "Read public traffic reports and estimates using real examples. Learn how pageviews differ from visits and why dates and host coverage matter.",
  ],
};

// Keep a language pair on the same task. A guide or self-check should never
// send a search visitor to the other language's homepage.
function alternates(path) {
  // These two supplemental English tools have no separate Chinese route.
  if (path === "/en/check" || path === "/en/compare")
    return { en: path, "x-default": path };
  const zh = path.replace(/^\/en(?=\/|$)/, "") || "/";
  const en = zh === "/" ? "/en" : "/en" + zh;
  return { "zh-CN": zh, en, "x-default": en };
}

const escape = (value) =>
  value
    .replaceAll("&", "&amp;")
    .replaceAll('"', "&quot;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");

export function metadata(url) {
  const known = Object.hasOwn(pages, url.pathname);
  const path = known ? url.pathname : isEnglishPath(url.pathname) ? "/en" : "/";
  const en = path.startsWith("/en");
  const guide = path.endsWith("/guide");
  const [title, summary] = pages[path];
  // Never reflect user input, search strings, or proxy headers in a card.
  const canonical = escape(url.origin + path);
  const indexable = known && !url.searchParams.has("url");
  const quiz = path.endsWith("/quiz");
  const blind = path.endsWith("/blind");
  const stability = path.endsWith("/stability");
  const artwork = stability
    ? "stability"
    : blind
      ? "blind"
      : quiz
        ? "quiz"
        : "social";
  const image = url.origin + "/" + artwork + (en ? "-en" : "") + ".jpg";
  const locales = Object.entries(alternates(path))
    .map(
      ([lang, route]) =>
        `<link rel="alternate" hreflang="${lang}" href="${escape(url.origin + route)}" />`,
    )
    .join("\n  ");
  const alt = stability
    ? en
      ? "For teek.seasir.top a fixed estimate hits one of eleven months. Even the best fit in hindsight only hits eight."
      : "teek.seasir.top 的主估值在 11 个月里仅 1 个月达标，即使看过答案再选固定日均值，最多也只中 8 个月。"
    : blind
      ? en
        ? "Two November 2026 public reports compared with the same estimator. A publisher missed by 1.15× and a software site by 2,041.73×."
        : "同一算法估算 2026 年 11 月浏览量，与两份公开月报相比，个人站相差 1.15 倍，下载站相差 2,041.73 倍。"
      : quiz
        ? en
          ? "Guess which site got more views, a tool with 10 URLs or a blog with 334."
          : "猜猜哪个网站浏览量更高，10 个网址的工具站，还是 334 个网址的博客？"
        : en
          ? "Traffic Watch · November 2026 pageview estimate for blog.diqigan.cn, with a range of 524 to 11,862"
          : "流量观察 · 2026 年 12 月 11 日中文维基百科逐小时浏览量";
  const schema = {
    "@context": "https://schema.org",
    "@type": guide ? "Article" : "WebApplication",
    name: title,
    description: summary,
    url: url.origin + path,
    inLanguage: en ? "en" : "zh-CN",
    image,
    ...(guide
      ? { headline: title }
      : {
          applicationCategory: "BusinessApplication",
          operatingSystem: "Web",
          sameAs: "https://github.com/MounasCat/traffic-watch",
        }),
  };
  return `<title>${escape(title)}</title>
  <meta name="description" content="${escape(summary)}" />
  ${indexable ? "" : '<meta name="robots" content="noindex,follow" />'}
  <link rel="icon" href="/brand.svg" type="image/svg+xml" />
  <link rel="canonical" href="${canonical}" />
  ${indexable ? locales : ""}
  ${!alternates(path)["zh-CN"] ? "" : '<meta property="og:locale:alternate" content="' + (en ? "zh_CN" : "en_US") + '" />'}
  <meta property="og:site_name" content="Traffic Watch" />
  <meta property="og:locale" content="${en ? "en_US" : "zh_CN"}" />
  <meta property="og:type" content="${guide ? "article" : "website"}" />
  <meta property="og:url" content="${canonical}" />
  <meta property="og:title" content="${escape(title)}" />
  <meta property="og:description" content="${escape(summary)}" />
  <meta property="og:image" content="${image}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="${alt}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="${escape(title)}" />
  <meta name="twitter:description" content="${escape(summary)}" />
  <meta name="twitter:image:alt" content="${alt}" />
  <meta name="twitter:image" content="${image}" />
  ${indexable ? '<script type="application/ld+json">' + JSON.stringify(schema).replaceAll("<", "\\u003c") + "</script>" : ""}`;
}

export function crawlerAsset(url) {
  if (url.pathname === "/robots.txt")
    return [
      `User-agent: *
Allow: /
Disallow: /api/
Disallow: /mcp
Disallow: /site/
Sitemap: ${url.origin}/sitemap.xml
`,
      "text/plain",
    ];
  if (url.pathname === "/llms.txt")
    return [
      `# Traffic Watch · 流量观察

> Compare website pageviews from public reports and historical estimates. Input a public domain or homepage. Reports have dates, sources and coverage limits. The site works in English and Chinese.

## Start here

- [English dashboard](${url.origin}/en)
- [中文看板](${url.origin}/)
- [Check a website against your analytics](${url.origin}/en/challenge)
- [Check a saved estimate locally](${url.origin}/en/blind)
- [用实测月报核对网址估算](${url.origin}/blind)
- [How long does an estimate last? Explore 231 monthly reports](${url.origin}/en/stability)
- [同一估值能用几个月？逐月核对 231 份月报](${url.origin}/stability)
- [Small-site traffic accuracy and blind tests](${url.origin}/en/benchmark)
- [中文小站月浏览量估算误差](${url.origin}/benchmark)
- [Guess the monthly pageviews](${url.origin}/en/quiz)
- [用真实月度 PV 试试你的判断](${url.origin}/quiz)

## Public interfaces

- [OpenAPI 3.1](${url.origin}/api/v1/openapi.json)
- [Request examples and limits](https://github.com/MounasCat/traffic-watch/blob/main/docs/api.md)
- [Source and offline tools](https://github.com/MounasCat/traffic-watch)

For estimates from page structure alone, use /api/v1/structure. For calendar-month PV use /api/v1/history. For estimates use /api/v1/estimates. A month with no record is unknown. Check the host, reporting scope and time zone before comparing results. Never present a forecast, rank, visitor count or visit count as measured pageviews. Keep site-owner analytics private.
`,
      "text/plain",
    ];
  if (url.pathname === "/sitemap.xml")
    return [
      `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${Object.keys(pages)
  .map((path) => "<url><loc>" + escape(url.origin + path) + "</loc></url>")
  .join("\n")}
</urlset>`,
      "application/xml",
    ];
  return null;
}
