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
  "/en": [
    "Website Traffic Checker & Pageview Estimates · Traffic Watch",
    "Check a public domain for observed pageviews or model estimates. See the reporting period, sources and uncertainty. Open source with an HTTP API and MCP.",
  ],
};

const escape = (value) =>
  value
    .replaceAll("&", "&amp;")
    .replaceAll('"', "&quot;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");

export function metadata(url) {
  const known = Object.hasOwn(pages, url.pathname);
  const path = known ? url.pathname : "/";
  const en = path === "/en";
  const [title, summary] = pages[path];
  // Never reflect user input, search strings, or proxy headers in a card.
  const canonical = escape(url.origin + path);
  const indexable = known && !url.searchParams.has("url");
  const image = escape(url.origin + "/social.jpg");
  const alt = en
    ? "Traffic Watch · Chinese Wikipedia hourly pageviews on December 11, 2026"
    : "流量观察 · 2026 年 12 月 11 日中文维基百科逐小时浏览量";
  const schema = {
    "@context": "https://schema.org",
    "@type": path === "/guide" ? "Article" : "WebApplication",
    name: title,
    description: summary,
    url: url.origin + path,
    inLanguage: en ? "en" : "zh-CN",
    image: url.origin + "/social.jpg",
    ...(path === "/guide"
      ? { headline: title }
      : {
          applicationCategory: "BusinessApplication",
          operatingSystem: "Web",
          sameAs: "https://github.com/MounasCat/traffic-watch",
        }),
  };
  return `<title>${title}</title>
  <meta name="description" content="${summary}" />
  ${indexable ? "" : '<meta name="robots" content="noindex,follow" />'}
  <link rel="icon" href="/brand.svg" type="image/svg+xml" />
  <link rel="canonical" href="${canonical}" />
  <meta property="og:site_name" content="Traffic Watch" />
  <meta property="og:locale" content="${en ? "en_US" : "zh_CN"}" />
  <meta property="og:type" content="${path === "/guide" ? "article" : "website"}" />
  <meta property="og:url" content="${canonical}" />
  <meta property="og:title" content="${title}" />
  <meta property="og:description" content="${summary}" />
  <meta property="og:image" content="${image}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="${alt}" />
  <meta name="twitter:card" content="summary_large_image" />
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
