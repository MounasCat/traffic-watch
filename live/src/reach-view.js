import { setupRecovery } from "./recovery-view.js";
import { setDigits } from "./showcase/digits.js";
import summary from "./data/reach-summary.json" with { type: "json" };

const number = (x) => x.toLocaleString("zh-CN");
const pct = (x) => (100 * x).toFixed(1) + "%";
const factor = (x) => x.toFixed(3) + " 倍";
const references = [
  ["Tranco · 10 月 31 日", "https://tranco-list.eu/list/7462X"],
  [
    "CrUX · 6 至 11 月",
    "https://github.com/zakird/crux-top-lists/tree/main/data/global",
  ],
  ["Common Crawl · 8 至 10 月", "https://commoncrawl.org/web-graphs"],
];

function add(parent, tag, text, cls) {
  const el = parent.ownerDocument.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  parent.append(el);
  return el;
}

function link(parent, text, url) {
  const a = add(parent, "a", text);
  a.href = url;
  a.rel = "noopener noreferrer";
  a.target = "_blank";
}
function stat(parent, title, value) {
  const box = add(parent, "div");
  add(box, "span", title);
  add(box, "strong", value);
}
function scenario(parent, r) {
  const box = add(parent, "div", null, "reach-case");
  const fr = r.key === "fr";
  add(
    box,
    "span",
    fr
      ? "按法国出版网站 · 11 月"
      : "按美国联邦网站 · 11 月 11 日至 12 月 10 日",
  );
  const wide = r.wide;
  add(box, "strong", wide ? "区间过宽" : number(r.estimate) + " PV");
  add(
    box,
    "p",
    "参考范围 " +
      number(r.low) +
      " – " +
      number(r.high) +
      " PV" +
      (wide ? "。上下界相差超过 100 倍，隐藏单点。" : ""),
  );
  const detail = add(box, "details");
  add(detail, "summary", "查看最相近的 3 个实测样本");
  for (const { name, pv, url } of r.peers) {
    const p = add(detail, "div");
    link(p, name + " ›", url);
    add(p, "span", number(pv) + " PV");
  }
  add(
    detail,
    "p",
    fr
      ? "来源为 ACPM 认证月报。"
      : "来源为美国 DAP 参与主机合计，可能存在漏报。",
  );
}

export function showReach(doc, item, measured) {
  const panel = doc.getElementById("reach");
  panel.replaceChildren();
  panel.hidden = !item;
  if (!item) return;
  add(panel, "h3", item.domain + " · 公开信号");
  add(
    panel,
    "p",
    "2026 年固定快照，包含该域名下的子域信号。排名与收录规模都不能直接换算成浏览量。",
  );
  const stats = add(panel, "div", null, "reach-stats");
  stat(stats, "Tranco 排名", item.rank ? number(item.rank) : "未匹配");
  stat(stats, "链接中心性排名", number(item.harmonic));
  stat(stats, "PageRank 排名", number(item.pageRank));
  stat(stats, "收录主机", number(item.hosts));
  if (item.university) {
    const { size, position, neighbors } = item.university;
    add(
      panel,
      "p",
      "在收录的 " +
        size +
        " 个 .edu.cn 域名中，链接中心性排第 " +
        position +
        "。邻近域名为 " +
        neighbors.map(([h]) => h).join("、") +
        "。",
    );
  }
  const months = add(panel, "div", null, "reach-months");
  item.weights.forEach((weight, i) => {
    const label = add(months, "div");
    add(label, "span", i + 6 + " 月");
    add(label, "b", weight ? number(weight) : "—");
  });
  add(
    panel,
    "p",
    "CrUX 热度为各上榜来源的 100 万除以排名档位后求和，横线表示当月未匹配。" +
      (item.tier
        ? "11 月有 " +
          item.origins +
          " 个来源，最高进入全球前 " +
          number(item.tier) +
          " 档。"
        : "11 月未匹配，不能据此推断浏览量为零。"),
  );
  if (item.lastMatch) {
    const { month, count, tier, host } = item.lastMatch;
    const box = add(panel, "div", null, "reach-history");
    add(box, "span", "最近一次匹配 · 2026 年 " + month + " 月");
    add(box, "strong", host);
    add(
      box,
      "p",
      "当月共匹配 " +
        count +
        " 个来源，最高进入全球前 " +
        number(tier) +
        " 档。" +
        (host !== item.domain && host !== "www." + item.domain
          ? "这里列出的是子域名，不能代表主站或全站流量。"
          : "历史排名不能代替当月浏览量。"),
    );
  }
  const refs = add(panel, "div", null, "reach-links");
  for (const [name, url] of references) link(refs, name + " ›", url);
  if (measured || !item.scenarios) return;
  if (!item.scenarios.length) {
    add(panel, "p", "与两组训练样本都相距较远，保留信号，不提供跨行业估算。");
    return;
  }
  add(panel, "h3", "用相似站点试算浏览量");
  add(
    panel,
    "p",
    "假设该域名与下列站群的流量规律相似。以下是 2026 年历史估算，未用目标站 PV。跨地区和行业的实际误差未知，不能当作本站实测，也不能将两组结果相加。",
  );
  const cards = add(panel, "div", null, "reach-cases");
  item.scenarios.forEach((r) => scenario(cards, r));
  if (item.scenarios.length === 1)
    add(panel, "p", "另一组样本相似度不足，已省略。");
}

export function setupReach(doc) {
  setupRecovery(doc);
  const root = doc.getElementById("reach-study");
  root.innerHTML = `
 <div class="reach-head"><h2>只知道网址，能估多准？</h2>
 <select aria-label="选择评测站群" id="reach-group">
 <option value="fr">法国 · 出版网站</option><option value="us">美国 · 联邦网站</option><option value="professional">法国 · 整组留出专业站</option></select></div>
 <p id="reach-context"></p>
 <div class="reach-stats"><div><span>仅排名</span><strong></strong></div><div><span>多源与相似站校正</span><strong></strong></div><div><span>误差在两倍内</span><strong></strong></div><div><span>区间覆盖率</span><strong></strong></div></div>
 <p id="reach-compare"></p>
 <p>前两项是中位误差倍数，越接近 1 越好。参考区间目标覆盖率为 90%。跨地区、行业和时期的误差可能更大。</p>`;
  const select = doc.getElementById("reach-group");
  function update() {
    const key = select.value;
    const stats = summary[key],
      v = stats.metrics;
    doc.getElementById("reach-context").textContent =
      key === "professional"
        ? "只用大众站拟合和校准，整组留出 14 个专业站。样本较少。"
        : stats.count +
          " 个独立域名，按域名做五折回测。输入为 Tranco、CrUX 和 Common Crawl，不使用本站访问量或历史 PV。";
    const values = [
      factor(v.rank.median),
      factor(v.cv.median),
      pct(v.cv.within2),
      pct(stats.cv.coverage),
    ];
    root
      .querySelectorAll("strong")
      .forEach((node, i) => setDigits(node, values[i]));
    doc.getElementById("reach-compare").textContent =
      "使用另一国样本训练，中位误差为 " +
      factor(v.transfer.median) +
      "。同来源模型的第 90 百分位误差为 " +
      factor(v.cv.p90) +
      "。" +
      (key === "us" ? "部分参与站点统计不完整，参考范围很宽。" : "");
  }
  select.addEventListener("change", update);
  update();
}
