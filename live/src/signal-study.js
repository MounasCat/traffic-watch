import temporal from "./data/signal-temporal.json" with { type: "json" };
import snapshot from "./data/signal-study.json" with { type: "json" };
import { setMetricRows } from "./showcase/digits.js";

const { study, features } = snapshot;
const fmt = new Intl.NumberFormat("zh-CN");
const labels = {
  base: "基线",
  presence: "仅加数据可用标记",
  links: "加链接网络排名",
  scale: "加主机数和地图条目",
  maps: "仅加地图条目",
  searchFlag: "仅加词条数据可用标记",
  search: "加词条搜索引流",
  fallback: "有词条引流时才加入",
  priorFlag: "仅加上年披露标记",
  prior: "加上年发文量",
  priorLinks: "上年发文与链接排名",
  posts: "加当年发文量",
  combined: "全部指标 · 组合",
  linear: "全部指标 · 线性",
  trees: "全部指标 · 随机树",
};
const sources = {
  cn: [
    "Common Crawl · 2025 年 9–11 月",
    "https://data.commoncrawl.org/projects/hyperlinkgraph/cc-main-2025-sep-oct-nov/index.html",
  ],
  us: [
    "Common Crawl · 2026 年 8–10 月",
    "https://data.commoncrawl.org/projects/hyperlinkgraph/cc-main-2026-aug-sep-oct/index.html",
  ],
  maps: ["GSA · 2026 年 11 月", "https://digital.gov/guides/site-scanning"],
  search: [
    "Wikimedia · 2026 年 11 月",
    "https://meta.wikimedia.org/wiki/Research:Wikipedia_clickstream",
  ],
};

export function evidenceFor(url) {
  if (url.pathname !== "/") return null;
  const bare = url.hostname.replace(/^www\./, "");
  const entry = Object.hasOwn(features, bare)
    ? features[bare]
    : features["www." + bare];
  if (!entry?.harmonic && !entry?.entries && !entry?.search) return null;
  return { host: bare, china: bare.endsWith(".gov.cn"), entry };
}

function evidenceText(r) {
  return [
    r.harmonic &&
      "调和中心性排名 " +
        fmt.format(r.harmonic) +
        "，PageRank 排名 " +
        fmt.format(r.pageRank),
    r.hosts && "收录主机 " + fmt.format(r.hosts) + " 个",
    r.entries && r.maps + " 份网站地图共 " + fmt.format(r.entries) + " 条",
    r.search &&
      "搜索引擎进入百科词条「" +
        r.title.replaceAll("_", " ") +
        "」" +
        fmt.format(r.search) +
        " 次",
  ]
    .filter(Boolean)
    .join(" · ");
}

function sourceLinks(node, r, china) {
  const items = [];
  if (r.harmonic) items.push(china ? sources.cn : sources.us);
  if (r.entries) items.push(sources.maps);
  if (r.search)
    items.push(sources.search, [
      "词条对应关系",
      "https://www.wikidata.org/wiki/" + r.item,
    ]);
  node.replaceChildren(
    ...items.map(([title, href]) => {
      const a = document.createElement("a");
      a.href = href;
      a.textContent = title;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      return a;
    }),
  );
}

export function showEvidence(target) {
  const node = document.getElementById("signal-evidence");
  const info = evidenceFor(target);
  node.hidden = !info;
  if (!info) {
    node.open = false;
    return;
  }
  const { entry: r, china } = info;
  node.querySelector("p").textContent = evidenceText(r) + "。";
  node.querySelector(".dim").textContent =
    (china ? "按主机匹配。" : "按根域汇总。") +
    "这些历史指标不能直接换算成 PV。" +
    (r.search ? "词条点击发生在维基百科，不计入该站访问量。" : "");
  sourceLinks(node.querySelector(".signal-links"), r, china);
}

export function groupSites(scope) {
  const [cohort, part] = scope.split("/");
  const group = study[cohort];
  const hosts = Object.keys(group.rows).filter((h) => {
    const tag = group.rows[h][1];
    if (part === "previous") return group.rows[h][3] !== null;
    if (part === "withSearch") return Boolean(features[h]?.search);
    if (part === "sparse") return tag === true;
    return part === "all" || tag === part;
  });
  return { hosts, group, cohort, summary: group.metrics[part] };
}

export function setupSignals(doc, annualSources = {}) {
  const get = (id) => doc.getElementById("signal-" + id);
  const scope = get("scope"),
    site = get("site");
  setMetricRows(
    get("years"),
    Object.entries(temporal).map(([year, row]) => [
      year + " 年 · " + row.n + " 站",
      ...["base", "prior", "lastPV"].map(
        (key) => row.methods[key].median.toFixed(3) + "×",
      ),
    ]),
    doc,
  );
  function annotate(table) {
    const headers = table.closest("table").querySelectorAll("th");
    for (const row of table.children)
      Array.from(row.children).forEach((cell, i) => {
        cell.dataset.label = headers[i].textContent;
      });
  }
  annotate(get("years"));
  let current;
  function renderSite() {
    const { group, summary, cohort } = current;
    const host = site.value;
    const [pv, , posts, prior, ...estimates] = group.rows[host];
    const r = features[host] ?? {};
    get("actual").textContent =
      host +
      " · " +
      (posts ? "年报披露 " : "DAP 记录 ") +
      fmt.format(pv) +
      " PV";
    get("values").textContent =
      [
        prior && "上年发文 " + fmt.format(prior) + " 条",
        posts && "当年发文 " + fmt.format(posts) + " 条",
        evidenceText(r),
      ]
        .filter(Boolean)
        .join(" · ") || "该站未匹配到补充数据。";
    sourceLinks(get("links"), r, cohort === "cn");
    const source = doc.createElement("a");
    source.href =
      cohort === "cn"
        ? (annualSources[host] ?? "/lookup/" + host)
        : "https://analytics.usa.gov/data/";
    source.textContent = cohort === "cn" ? "查询该站年报" : "DAP 数据说明";
    source.target = "_blank";
    source.rel = "noopener noreferrer";
    get("links").prepend(source);
    setMetricRows(
      get("rows"),
      group.methods.map((key, i) => {
        const m = summary.methods[key];
        return [
          cohort === "cn" && ["combined", "linear", "trees"].includes(key)
            ? labels[key].replace("全部指标", "当年发文与链接")
            : labels[key],
          m.median.toFixed(3) + "×",
          m.p90.toFixed(3) + "×",
          (100 * m.within2).toFixed(2) + "%",
          m.ratio95?.join(" – ") ?? "—",
          fmt.format(estimates[i]),
        ];
      }),
      doc,
    );
    annotate(get("rows"));
  }
  function render() {
    current = groupSites(scope.value);
    const { hosts, summary, cohort } = current;
    const cn = cohort === "cn";
    get("history").hidden = !cn;
    const { n, coverage: c } = summary;
    get("note").textContent = cn
      ? "2025 全年 · " +
        n +
        " 个政务网站，按省份留出。链接排名覆盖 " +
        c.harmonic +
        " 个站。当年发文量随年报披露，仅供事后分析。"
      : "2026 年 11 月 11 日至 12 月 10 日 · " +
        n +
        " 个根域，按域名五折留出。链接排名覆盖 " +
        c.harmonic +
        " 个，网站地图 " +
        c.entries +
        " 个，词条引流 " +
        c.search +
        " 个。DAP 只统计参与上报并入榜的主机。";
    get("baseline").textContent = cn
      ? "基线使用排名、Chrome 热度、行政层级与部门类别。每次排除一整个省份和同根域站点。所有子组沿用完整样本的留出结果。可用标记在本组只记录是否匹配链接排名。"
      : (cohort === "matched"
          ? "原模型使用排名、Chrome 来源数和三个月热度。"
          : "扩展组还使用引用子网数，允许 Chrome 缺失。未覆盖组和有词条引流组都沿用扩展组的留出结果。") +
        " 搜索引流仅指从搜索引擎进入相关英文维基百科词条的点击。DAP 只统计参与上报且入榜的主机，覆盖不足时误差可能很大。";
    const preferred = hosts.includes(site.value)
      ? site.value
      : cn
        ? "www.suzhou.gov.cn"
        : "nasa.gov";
    site.replaceChildren(...hosts.map((h) => new Option(h, h)));
    if (hosts.includes(preferred)) site.value = preferred;
    renderSite();
  }
  scope.addEventListener("change", render);
  site.addEventListener("change", renderSite);
  render();
}
