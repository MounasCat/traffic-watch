import { icon, heroArt, detailArt } from "./art.js";

const sites = [
  ["globe", "中文维基百科", "zh.wikipedia.org"],
  ["college", "苏州大学", "www.suda.edu.cn"],
  ["gate", "南京大学", "nju.edu.cn"],
  ["hall", "苏州市政府", "www.suzhou.gov.cn"],
  ["orbit", "NASA", "www.nasa.gov"],
  ["code", "OpenHarmony", "gitee.com/OpenHarmony/docs"],
];
const compare =
  "/#compare?site=www.suzhou.gov.cn&site=www.xa.gov.cn&site=www.haikou.gov.cn&metric=years";
const tools = [
  [
    "graph",
    "流量趋势",
    "按小时、天或自然月查看浏览量",
    "实测",
    "/lookup/zh.wikipedia.org",
    "中文维基百科 · Wikimedia",
  ],
  [
    "globe",
    "全球排名",
    "追踪每日排名变化",
    "参考",
    "/lookup/www.suda.edu.cn",
    "苏州大学 · Tranco",
  ],
  [
    "data",
    "国内年报",
    "查看年度浏览量与同比",
    "实测",
    "#annual",
    "政务网站与高校 · 年报原文",
  ],
  [
    "time",
    "网站对比",
    "按同一日期对比 2 至 4 个网站",
    "分析",
    "#compare",
    "多来源 · 同期数据",
  ],
];
const topics = [
  [
    "daily",
    "公开统计",
    "一次浏览如何计数？",
    "Wikimedia 按小时汇总各语言站点的浏览量。查询具体词条时，使用按天统计的页面浏览量。不同来源的去重规则和覆盖范围可能不同。",
    "查看中文维基百科",
    "/lookup/zh.wikipedia.org",
  ],
  [
    "annual",
    "年度数据",
    "年报里的访问量怎么算？",
    "政府网站年报里的“网站总访问量”按页面浏览量统计。同比仅使用同一标识码的连续两年。苏州市政府门户和苏州大学是独立网站，数据分别展示。",
    "打开苏州市政府年报",
    "/lookup/www.suzhou.gov.cn",
  ],
  [
    "rank",
    "估算边界",
    "排名能说明什么？",
    "Tranco 衡量域名的相对热度。模型将排名、Chrome 热度和外链等特征结合用于估算。超出训练范围时只展示相近网站的分布，避免给出没有依据的精确数字。",
    "查看模型评测",
    "#models",
  ],
  [
    "compare",
    "滚动窗口",
    "如何比较 30 天流量？",
    "美国 DAP 每天公布近 30 天的访问次数与浏览量。相邻两期重叠 29 天。需要比较环比时，只使用截止日相隔 30 天的两份完整报表。",
    "查看 NASA 数据",
    "/lookup/www.nasa.gov",
  ],
];
function header() {
  return `<header id="masthead"><div class="shell header">
 <a class="brand" href="#overview">${icon("brand")}流量观察</a>
 <nav class="page-tabs" aria-label="主导航" id="global-nav">
 ${[
   ["overview", "概览"],
   ["annual", "国内年报"],
   ["compare", "网站对比"],
   ["watch", "我的关注"],
   ["models", "模型评测"],
   ["catalog", "数据源"],
 ]
   .map(([key, label]) => `<a href="#${key}" data-page="${key}">${label}</a>`)
   .join("")}
 </nav>
 <a class="language" href="/en" lang="en" hreflang="en" data-language="en">English</a>
 <div class="theme-switch" role="group" aria-label="外观">
 ${[
   ["system", "跟随系统"],
   ["light", "浅色模式"],
   ["dark", "深色模式"],
 ]
   .map(
     ([key, label]) =>
       `<button type="button" title="${label}" aria-label="${label}" data-theme-choice="${key}" aria-pressed="${key === "system"}">${icon(key)}</button>`,
   )
   .join("")}
 </div>
 <button type="button" id="menu-toggle" aria-expanded="false" aria-label="打开导航" aria-controls="global-nav"><span></span><span></span></button></div></header>`;
}
function hero() {
  return `<nav class="chapters" aria-label="热门网站示例"><div>
 ${sites.map(([symbol, label, url]) => `<button type="button" data-source="https://${url}" title="查询${label}">${icon(symbol)}<span>${label}</span></button>`).join("")}
 </div></nav>
 <section class="intro" aria-labelledby="title">
 <div class="hero-copy">
 <h1 id="title">网站流量分析</h1>
 <p class="hero-sub">输入网址，查看浏览量、排名和变化趋势。</p>
 </div>
 <div class="hero-tools" id="query-tools">
 <form id="traffic-form" class="lookup-form">
 <label for="traffic-url" class="visually-hidden">网站网址</label>
 <div class="search">${icon("search")}
 <input id="traffic-url" type="text" placeholder="输入网址或域名" maxlength="512" required inputmode="url" autocomplete="url" autocapitalize="none" spellcheck="false"/>
 <button type="submit" class="primary" id="traffic-submit"><span>查询流量</span><span class="querying" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span></button></div>
 </form>
 <a class="pill secondary" href="#compare">网站对比</a>
 </div>
 <p id="message" role="status" aria-live="polite"></p>
 <div class="hero-show">
 <div class="stage"><canvas id="waves" aria-hidden="true"></canvas>${heroArt()}</div>
 <div class="hero-links"><button type="button" data-source="https://zh.wikipedia.org/">查看示例${icon("right")}</button>
 <a class="text-link" href="/blind">网址盲测</a>
 <a class="text-link" href="/benchmark">估算有多准？</a>
 <a class="text-link" href="/challenge">站长实测</a>
 <a class="text-link" href="/lab">批量核验与预测</a>
 <button type="button" id="discover">探索功能${icon("right")}</button></div>
 </div></section>`;
}
function lineup() {
  return `<section class="lineup section-pad" aria-labelledby="lineup-title">
 <div class="section-top"><h2 id="lineup-title" tabindex="-1">分析工具</h2>
 <div class="filters" role="group" aria-label="筛选工具">
 ${[
   ["全部", "全部"],
   ["实测", "实测"],
   ["参考", "排名"],
   ["分析", "对比"],
 ]
   .map(
     ([k, v]) =>
       `<button type="button" data-filter="${k}" aria-pressed="${k === "全部"}">${v}</button>`,
   )
   .join("")}</div></div>
 <div class="lineup-track" id="lineup-track" tabindex="0" aria-label="四种观察方式">
 ${tools
   .map(
     ([symbol, name, desc, category, href, source]) =>
       `<a class="product" data-category="${category}" href="${href}">
    ${icon(symbol)}<h3>${name}</h3><p>${desc}</p><small>${source}</small>
   </a>`,
   )
   .join("")}
 </div></section>`;
}
function bento() {
  return `<section class="benefits section-pad" aria-labelledby="benefits-title">
 <h2 id="benefits-title">应用示例</h2>
 <div class="bento">
 <article class="wide reveal"><h3>三地政府门户年度浏览量</h3><p>2021 至 2025 年 · 政府网站年报</p>
 <a class="text-link" href="${compare}">打开对比${icon("right")}</a>
 <div class="legend"><span>苏州</span><span>西安</span><span>海口</span></div>${detailArt("compare")}</article>
 <article class="reveal follow"><div class="tile-icon">${icon("bell")}</div><div><h3>变化提醒</h3>
 <p>设置下降阈值，在关注列表查看提醒。</p><a class="text-link" href="#watch">我的关注${icon("right")}</a></div></article>
 <article class="reveal facts"><strong>19,519,093</strong><div><h3>苏州市政府门户</h3><p>2025 年页面浏览量（PV）</p><a class="text-link" href="/lookup/www.suzhou.gov.cn">核对年报${icon("right")}</a></div></article>
 </div></section>`;
}
function gallery() {
  return `<section class="gallery section-pad" aria-labelledby="stories-title">
 <div class="section-top"><h2 id="stories-title">数据解读</h2><div class="pager">${["left", "right"].map((key, i) => `<button type="button" data-step="${i ? 1 : -1}" aria-controls="stories" aria-label="${i ? "下一张" : "上一张"}">${icon(key)}</button>`).join("")}</div></div>
 <div id="stories" tabindex="0" aria-label="流量分析指南">
 ${topics
   .map(
     (
       [id, tag, title],
       i,
     ) => `<article class="story ${id}"><p class="kicker">${tag}</p><h3>${title}</h3>${detailArt(["waves", "bars", "ranking", "compare"][i])}
 <button type="button" aria-haspopup="dialog" aria-label="了解${tag}" data-story="${id}">${icon("plus")}</button></article>`,
   )
   .join("")}</div>
 ${topics.map(([id, tag, title, desc, cta, href]) => `<dialog id="story-${id}" aria-labelledby="title-${id}"><button type="button" aria-label="关闭" data-dismiss>${icon("close")}</button><p class="kicker">${tag}</p><h3 id="title-${id}">${title}</h3><p>${desc}</p><a class="pill" href="${href}">${cta}</a></dialog>`).join("")}</section>`;
}
function footer() {
  return `<footer><div class="shell">
 <div class="foot-columns">
 ${[
   [
     "流量观察",
     ["首页", "#overview"],
     ["网站对比", "#compare"],
     ["我的关注", "#watch"],
     ["English", "/en"],
     ["English dashboard", "/en/dashboard"],
   ],
   [
     "公开数据",
     ["国内年报", "#annual"],
     ["数据源目录", "#catalog"],
     ["统计口径", "#how"],
     ["流量查询指南", "/guide"],
   ],
   [
     "示例与评测",
     ["苏州大学", "/lookup/www.suda.edu.cn"],
     ["中文维基百科", "/lookup/zh.wikipedia.org"],
     ["小站估算误差", "/benchmark"],
     ["网址盲测", "/blind"],
     ["猜网站月浏览量", "/quiz"],
     ["模型评测", "#models"],
     ["GitHub 开源仓库", "https://github.com/MounasCat/traffic-watch"],
   ],
 ]
   .map(
     ([name, ...links]) =>
       `<details open><summary>${name}${icon("plus")}</summary>${links.map(([v, url]) => `<a href="${url}"${url.startsWith("/en") ? ' lang="en" data-language="en"' : ""}>${v}</a>`).join("")}</details>`,
   )
   .join("")}
 </div><p>流量观察 <span>免费使用，无需注册。统计时间以各来源为准。</span><span id="campaign-note" hidden></span></p></div></footer>`;
}
export function showcase(template) {
  return template
    .replace("{{Masthead}}", header())
    .replace("{{Hero}}", hero())
    .replace("{{Showcase}}", lineup() + bento() + gallery())
    .replace("{{Footer}}", footer());
}
