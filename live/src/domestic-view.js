import { graphLink } from "./domestic-links.js";
import recovery from "./data/recovery.json" with { type: "json" };
import field from "./data/domestic-field.json" with { type: "json" };
import precision from "./data/precision.json" with { type: "json" };
import checks from "./data/domestic-checks.json" with { type: "json" };
import { setDigits } from "./showcase/digits.js";

const fmt = new Intl.NumberFormat("zh-CN", {
  notation: "compact",
  maximumSignificantDigits: 2,
});
const scenario = new Intl.NumberFormat("zh-CN", {
  notation: "compact",
  maximumSignificantDigits: 4,
});
const compact = (n) => fmt.format(n);
const pct = (n) => (100 * n).toFixed(1) + "%";
const times = (n) => n.toFixed(2) + " 倍";
const groupName = {
  city: "地市级门户",
  county: "县区级门户",
  portal: "政府门户",
  department: "政府部门",
};

function node(doc, tag, text, className) {
  const el = doc.createElement(tag);
  el.textContent = text;
  if (className) el.className = className;
  return el;
}
function cite(doc, text, url) {
  const el = node(doc, url ? "a" : "span", text);
  if (url) {
    el.href = url;
    el.target = "_blank";
    el.rel = "noopener noreferrer";
  }
  return el;
}

export function renderProfile(doc, profile) {
  const identity = doc.getElementById("industry");
  const panel = doc.getElementById("domestic-estimate");
  identity.replaceChildren();
  panel.replaceChildren();
  identity.hidden = !profile;
  const f = profile?.forecast;
  panel.hidden = !f;
  if (!profile) return;
  identity.append(
    node(doc, "strong", profile.category),
    cite(doc, profile.evidence, profile.link),
  );
  if (profile.note) identity.append(node(doc, "span", profile.note));
  if (!f) return;
  const warm = !!f.site;
  const { coverage, estimate: s } = f.peers
    ? { estimate: precision.fixed.methods.blend }
    : checks[f.check];
  const range = compact(f.lower) + " – " + compact(f.upper) + " PV";
  const value = node(doc, "div", "", "domestic-value");
  const title = f.year + " 年 · " + (warm ? "持平情景推算" : "全年浏览量估算");
  value.append(
    node(doc, "span", title),
    node(
      doc,
      "strong",
      f.estimate
        ? "约 " +
            (warm ? scenario.format(f.estimate) : compact(f.estimate)) +
            " PV"
        : range,
    ),
    node(
      doc,
      "span",
      f.estimate ? "参考区间 " + range : "仅供判断量级 · 不提供单点估算",
    ),
  );
  const body = node(doc, "div", "", "domestic-copy");
  const year = warm ? f.year - 1 : f.year;
  body.append(
    node(
      doc,
      "strong",
      groupName[f.group] + " · " + year + " 年回测 " + s.n + " 站",
    ),
    node(
      doc,
      "p",
      "中位误差 " +
        times(s.median) +
        "，" +
        pct(s.within2) +
        (f.peers
          ? " 在两倍以内。校正需要同地市公开年报。"
          : " 在两倍以内。区间覆盖了 " + pct(coverage) + " 的实测值。"),
    ),
  );
  if (f.peers) {
    body.append(
      node(
        doc,
        "p",
        "使用 " +
          f.peers.length +
          " 个同地市县区年报校正链接模型，区间按外省 " +
          f.calibration +
          " 条回测误差计算。",
      ),
    );
    for (const peer of f.peers)
      body.append(cite(doc, peer.host, peer.source), " ");
    body.append(cite(doc, "Common Crawl", graphLink));
  } else if (warm)
    body.append(
      node(
        doc,
        "p",
        "假设全年与上年持平，按同类网站上年的变化范围给出区间。未使用当年实时数据。",
      ),
    );
  else {
    const info = node(
      doc,
      "p",
      "未找到同期年报。按行政层级和两项链接排名估算，误差可能很大。",
    );
    body.append(
      info,
      cite(doc, "Common Crawl · 2025 年秋季", graphLink),
      node(
        doc,
        "p",
        "调和中心性排名 " +
          f.harmonic.toLocaleString("zh-CN") +
          " · PageRank 排名 " +
          f.pageRank.toLocaleString("zh-CN"),
      ),
    );
  }
  panel.append(value, body);
}

export function setupDomesticStudy(doc) {
  const section = doc.getElementById("domestic-study");
  const head = node(doc, "div", "", "domestic-head");
  const choice = node(doc, "select", "");
  choice.id = "domestic-scope";
  choice.setAttribute("aria-label", "选择政务网站评测范围");
  function option(key, text) {
    const item = node(doc, "option", text);
    item.value = key;
    choice.append(item);
  }
  option("eligible", "2025 · 符合排名范围的门户");
  for (const kind of ["city", "county"])
    option(kind, "2025 · " + groupName[kind]);
  option("all", "2025 · 包含超出排名范围的门户");
  for (const year of [2025, 2024, 2023, 2022])
    for (const kind of ["portal", "department"])
      option(kind + year, year + " · " + groupName[kind] + " · 有上年记录");
  head.append(node(doc, "h2", "政务网站估算有多准？"), choice);
  const description = node(doc, "p", "", "dim");
  const grid = node(doc, "div", "", "domestic-grid");
  const figures = ["中位误差", "90 分位误差", "两倍以内", "区间覆盖率"].map(
    (label) => {
      const box = node(doc, "div", "");
      const number = node(doc, "strong", "");
      box.append(node(doc, "span", label), number);
      grid.append(box);
      return number;
    },
  );
  const comparison = node(doc, "p", "");
  const help = node(doc, "p", "", "dim");
  const update = () => {
    const key = choice.value;
    const warm = /\d{4}$/.test(key);
    const { estimate: s, baseline, coverage, paired } = checks[key];
    const [lo, hi] = (warm ? paired : checks[key].againstRank).ratioCI.estimate;
    const method = warm
      ? "以上一年 PV 为参考，按时间逐年回测。"
      : "用行政层级和同期链接排名估算，每次留出一个省级地区。";
    description.textContent =
      method + "共 " + s.n + " 站，覆盖 " + paired.regions + " 个省级地区。";
    [times(s.median), times(s.p90), pct(s.within2), pct(coverage)].forEach(
      (v, i) => setDigits(figures[i], v),
    );
    const control = warm
      ? "按同类站增速调整的中位误差为 " + times(baseline.median)
      : "仅用调和中心性排名的中位误差为 " +
        times(checks[key].rankOnly.median) +
        "，同级门户中位数基线为 " +
        times(baseline.median);
    comparison.textContent =
      control +
      "。按省重采样，" +
      (warm ? "持平与增速方案" : "模型与单排名方案") +
      "的中位误差比为 " +
      lo.toFixed(2) +
      " – " +
      hi.toFixed(2) +
      "（95% 区间）。" +
      (lo <= 1 && hi >= 1 ? "无法确认哪种方法更准。" : "");
    help.textContent =
      "两倍以内指估算值在实测值的 0.5 至 2 倍之间。区间目标覆盖率为 90%，实际表现随样本变化。" +
      (key === "county" ? "县区级模型未优于基线，查询仅显示范围。" : "");
  };
  const result = node(doc, "div", "", "domestic-result");
  result.setAttribute("aria-live", "polite");
  result.append(description, grid, comparison, help);
  section.replaceChildren(head, result, fieldReview(doc));
  choice.addEventListener("change", update);
  update();
}

function fieldReview(doc) {
  const box = node(doc, "div", "", "domestic-field");
  const header = node(doc, "div", "", "domestic-head");
  const select = node(doc, "select", "");
  select.id = "domestic-field-site";
  select.setAttribute("aria-label", "选择新收录的门户年报");
  const recent = recovery.audit;
  const reports = [...recent.rows, ...field.rows];
  for (const [i, row] of reports.entries()) {
    const item = node(doc, "option", row.name);
    item.value = String(i);
    select.append(item);
  }
  header.append(node(doc, "h3", "用新收录的年报核对"), select);
  const text = node(doc, "p", "", "dim");
  const grid = node(doc, "div", "", "domestic-grid");
  const values = ["官方年报 PV", "模型回测 PV", "偏差倍数", "是否落入区间"].map(
    (label) => {
      const tile = node(doc, "div", "");
      const value = node(doc, "strong", "");
      tile.append(node(doc, "span", label), value);
      grid.append(tile);
      return value;
    },
  );
  const line = node(doc, "p", "");
  line.setAttribute("aria-live", "polite");
  function update() {
    const index = Number(select.value);
    const r = reports[index];
    const newest = index < recent.count;
    const batch = newest ? recent : field;
    const score = newest ? recent.metrics.frozen : field.metrics;
    text.textContent =
      (newest
        ? "第二批 · " + recent.count + " 份新年报均有原估算"
        : "第一批 · " +
          field.total +
          " 份年报中有 " +
          field.rows.length +
          " 站有原估算") +
      "。中位误差 " +
      times(score.median) +
      "，" +
      pct(score.within2) +
      " 在两倍以内，" +
      (batch.covered ?? batch.hits) +
      " 站落入原区间。仅核对 2025 年全年数据，区间可能很宽。";

    [
      compact(r.pv),
      compact(r.estimate),
      times(Math.max(r.pv / r.estimate, r.estimate / r.pv)),
      r.lower <= r.pv && r.pv <= r.upper ? "是" : "否",
    ].forEach((v, i) => setDigits(values[i], v));
    line.replaceChildren(
      cite(doc, r.host + " · 查看年报", r.url),
      "　实测 " +
        r.pv.toLocaleString("zh-CN") +
        " PV · 估算区间 " +
        compact(r.lower) +
        " – " +
        compact(r.upper) +
        " PV",
    );
  }
  box.append(header, text, grid, line);
  select.addEventListener("change", update);
  update();
  return box;
}
