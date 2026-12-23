import { profileEvidence, reportTerm } from "./report-copy.js";
import { english, ui, locale } from "./locale.js";
import { graphLink } from "./domestic-links.js";
import recovery from "./data/recovery.json" with { type: "json" };
import field from "./data/domestic-field.json" with { type: "json" };
import precision from "./data/precision.json" with { type: "json" };
import growth from "./data/annual-growth.json" with { type: "json" };
import review from "./data/annual-review.json" with { type: "json" };
import checks from "./data/domestic-checks.json" with { type: "json" };
import { setDigits } from "./showcase/digits.js";

const fmt = new Intl.NumberFormat(locale, {
  notation: "compact",
  maximumSignificantDigits: 2,
});
const scenario = new Intl.NumberFormat(locale, {
  notation: "compact",
  maximumSignificantDigits: 4,
});
const compact = (n) => fmt.format(n);
const pct = (n) => (100 * n).toFixed(1) + "%";
const times = (n) => n.toFixed(2) + ui(" 倍");
const groupName = {
  city: ui("地市级门户"),
  county: ui("县区级门户"),
  portal: ui("政府门户"),
  department: ui("政府部门"),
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
    node(doc, "strong", reportTerm(profile.category)),
    cite(doc, profileEvidence(profile.evidence), profile.link),
  );
  if (profile.note)
    identity.append(node(doc, "span", reportTerm(profile.note)));
  if (!f) return;
  const warm = !!f.site;
  const local = f.check === "growth";
  const { coverage, estimate: s } = local
    ? growth.summary
    : f.peers
      ? { estimate: precision.fixed.methods.blend }
      : checks[f.check];
  const range = compact(f.lower) + " – " + compact(f.upper) + " PV";
  const value = node(doc, "div", "", "domestic-value");
  const title =
    f.year +
    ui(" 年 · ") +
    (local
      ? ui("同城增速估算")
      : warm
        ? ui("持平情景推算")
        : ui("全年浏览量估算"));
  value.append(
    node(doc, "span", title),
    node(
      doc,
      "strong",
      f.estimate
        ? ui("约 ") +
            (warm ? scenario.format(f.estimate) : compact(f.estimate)) +
            " PV"
        : range,
    ),
    node(
      doc,
      "span",
      f.estimate
        ? ui("参考区间 ") + range
        : ui("仅供判断量级 · 不提供单点估算"),
    ),
  );
  const body = node(doc, "div", "", "domestic-copy");
  const year = warm && !local ? f.year - 1 : f.year;
  body.append(
    node(
      doc,
      "strong",
      (local ? groupName.county : groupName[f.group]) +
        " · " +
        year +
        ui(" 年回测 ") +
        s.n +
        ui(" 站"),
    ),
    node(
      doc,
      "p",
      ui("中位误差 ") +
        times(s.median) +
        ui("，") +
        pct(s.within2) +
        (f.peers
          ? ui(" 在两倍以内。校正需要同地市公开年报。")
          : ui(" 在两倍以内。区间覆盖了 ") + pct(coverage) + ui(" 的实测值。")),
    ),
  );
  if (local) {
    body.append(
      node(
        doc,
        "p",
        ui("上年实测 ") +
          f.baseline.toLocaleString(locale) +
          ui(" PV。按同地市 ") +
          f.references.length +
          ui(" 个县区门户的年报增速中位数调整。区间用其他省级地区 ") +
          f.calibration +
          ui(" 条同期误差校准。这是回顾性估算。"),
      ),
    );
    for (const peer of f.references)
      body.append(cite(doc, peer.host, peer.source), " ");
  } else if (f.peers) {
    body.append(
      node(
        doc,
        "p",
        ui("使用 ") +
          f.peers.length +
          ui(" 个同地市县区年报校正链接模型，区间按外省 ") +
          f.calibration +
          ui(" 条回测误差计算。"),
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
        ui(
          "假设全年与上年持平，按同类网站上年的变化范围给出区间。未使用当年实时数据。",
        ),
      ),
    );
  else {
    const info = node(
      doc,
      "p",
      ui("未找到同期年报。按行政层级和两项链接排名估算，误差可能很大。"),
    );
    body.append(
      info,
      cite(doc, ui("Common Crawl · 2025 年秋季"), graphLink),
      node(
        doc,
        "p",
        ui("调和中心性排名 ") +
          f.harmonic.toLocaleString(locale) +
          ui(" · PageRank 排名 ") +
          f.pageRank.toLocaleString(locale),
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
  choice.setAttribute("aria-label", ui("选择政务网站评测范围"));
  function option(key, text) {
    const item = node(doc, "option", text);
    item.value = key;
    choice.append(item);
  }
  option("growth", ui("2025 · 县区门户 · 同城增速校正"));
  option("eligible", ui("2025 · 符合排名范围的门户"));
  for (const kind of ["city", "county"])
    option(kind, "2025 · " + groupName[kind]);
  option("all", ui("2025 · 包含超出排名范围的门户"));
  for (const year of [2025, 2024, 2023, 2022])
    for (const kind of ["portal", "department"])
      option(kind + year, year + " · " + groupName[kind] + ui(" · 有上年记录"));
  head.append(node(doc, "h2", ui("政务网站估算有多准？")), choice);
  const description = node(doc, "p", "", "dim");
  const grid = node(doc, "div", "", "domestic-grid");
  const figures = [
    ui("中位误差"),
    ui("90 分位误差"),
    ui("两倍以内"),
    ui("区间覆盖率"),
  ].map((label) => {
    const box = node(doc, "div", "");
    const number = node(doc, "strong", "");
    box.append(node(doc, "span", label), number);
    grid.append(box);
    return number;
  });
  const comparison = node(doc, "p", "");
  const help = node(doc, "p", "", "dim");
  const update = () => {
    const key = choice.value;
    const local = key === "growth";
    const warm = /\d{4}$/.test(key);
    const {
      estimate: s,
      baseline,
      coverage,
      paired,
    } = local ? growth.summary : checks[key];
    const [lo, hi] = (warm || local ? paired : checks[key].againstRank).ratioCI
      .estimate;
    const method = local
      ? ui(
          "用本站上年 PV 和同地市至少三个其他县区门户的同期年报增速估算，逐站留出。",
        )
      : warm
        ? ui("以上一年 PV 为参考，按时间逐年回测。")
        : ui("用行政层级和同期链接排名估算，每次留出一个省级地区。");
    description.textContent =
      method +
      ui("共 ") +
      s.n +
      ui(" 站，覆盖 ") +
      paired.regions +
      ui(" 个省级地区。");
    [times(s.median), times(s.p90), pct(s.within2), pct(coverage)].forEach(
      (v, i) => setDigits(figures[i], v),
    );
    const control = local
      ? ui("沿用上年 PV 的中位误差为 ") +
        times(baseline.median) +
        ui("，90 分位误差为 ") +
        times(baseline.p90)
      : warm
        ? ui("按同类站增速调整的中位误差为 ") + times(baseline.median)
        : ui("仅用调和中心性排名的中位误差为 ") +
          times(checks[key].rankOnly.median) +
          ui("，同级门户中位数基线为 ") +
          times(baseline.median);
    comparison.textContent =
      control +
      ui("。按省重采样，") +
      (local
        ? ui("同城校正与持平方案")
        : warm
          ? ui("持平与增速方案")
          : ui("模型与单排名方案")) +
      ui("的中位误差比为 ") +
      lo.toFixed(2) +
      " – " +
      hi.toFixed(2) +
      ui("（95% 区间）。") +
      (lo <= 1 && hi >= 1 ? ui("无法确认哪种方法更准。") : "");
    help.textContent =
      ui(
        "两倍以内指估算值在实测值的 0.5 至 2 倍之间。区间目标覆盖率为 90%，实际表现随样本变化。",
      ) +
      (local
        ? ui(
            "同城校正依赖当年其他网站的年报，不能用于提前预测。另用新收录的 ",
          ) +
          review.growth.estimate.n +
          ui(" 站核对，中位误差从 ") +
          times(review.growth.baseline.median) +
          ui(" 降至 ") +
          times(review.growth.estimate.median) +
          ui("，样本仅来自本溪和锦州。")
        : key === "county"
          ? ui("县区级模型未优于基线，查询仅显示范围。")
          : "");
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
  select.setAttribute("aria-label", ui("选择新收录的门户年报"));
  const recent = recovery.audit;
  const reports = [...review.rows, ...recent.rows, ...field.rows];
  for (const [i, row] of reports.entries()) {
    const item = node(doc, "option", english ? row.host : row.name);
    item.value = String(i);
    select.append(item);
  }
  header.append(node(doc, "h3", ui("用新收录的年报核对")), select);
  const text = node(doc, "p", "", "dim");
  const grid = node(doc, "div", "", "domestic-grid");
  const values = [
    ui("官方年报 PV"),
    ui("模型回测 PV"),
    ui("偏差倍数"),
    ui("是否落入区间"),
  ].map((label) => {
    const tile = node(doc, "div", "");
    const value = node(doc, "strong", "");
    tile.append(node(doc, "span", label), value);
    grid.append(tile);
    return value;
  });
  const line = node(doc, "p", "");
  line.setAttribute("aria-live", "polite");
  function update() {
    const index = Number(select.value);
    const r = reports[index];
    const third = index < review.rows.length;
    const newest = index < review.rows.length + recent.count;
    const batch = third ? review : newest ? recent : field;
    const score = third
      ? review.metrics
      : newest
        ? recent.metrics.frozen
        : field.metrics;
    text.textContent =
      (third
        ? ui("第三批 · ") +
          review.total +
          ui(" 份当年年报中有 ") +
          review.rows.length +
          ui(" 站有原估算")
        : newest
          ? ui("第二批 · ") + recent.count + ui(" 份新年报均有原估算")
          : ui("第一批 · ") +
            field.total +
            ui(" 份年报中有 ") +
            field.rows.length +
            ui(" 站有原估算")) +
      ui("。中位误差 ") +
      times(score.median) +
      ui("，") +
      pct(score.within2) +
      ui(" 在两倍以内，") +
      (batch.covered ?? batch.hits) +
      ui(" 站落入原区间。仅核对 2025 年全年数据，区间可能很宽。");

    [
      compact(r.pv),
      compact(r.estimate),
      times(Math.max(r.pv / r.estimate, r.estimate / r.pv)),
      r.lower <= r.pv && r.pv <= r.upper ? ui("是") : ui("否"),
    ].forEach((v, i) => setDigits(values[i], v));
    line.replaceChildren(
      cite(doc, r.host + ui(" · 查看年报"), r.url),
      ui("　实测 ") +
        r.pv.toLocaleString(locale) +
        ui(" PV · 估算区间 ") +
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
