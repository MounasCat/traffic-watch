import months from "./data/cn-months.json" with { type: "json" };
import { add, choices } from "./study-controls.js";

const groups = {
  sitemap: [
    "只输入网址 · 补充站点地图",
    "2026 年 11 月，整站留出。基准按排名档位估算或用未匹配组的中位数。用 12 月 21 日公开站点地图的链接数补充 10 站。地图晚于目标月，属于事后检验。另 2 站沿用基准。",
  ],
  supported: [
    "站点地图 · 规模在范围内",
    "在相同的 12 站中，仅看有地图且网址数量落在其他训练站范围内的 8 站。每次留出目标站，基准为其余未匹配档位的网站中位数。地图采集于目标月结束后。",
  ],
  blind: [
    "只输入网址 · 全部 12 站",
    "2026 年 11 月，留出目标站全部 PV。基准用其余网站的中位数。只有一个站能按中国区档位估算，其他 11 站用同样缺少信号的站点中位数做压力测试。误差较大，查询页不展示这种填充值。",
  ],
  cold: [
    "只输入网址 · 匹配档位",
    "2026 年 11 月，仅有一个高校学生社区满足条件。以 17 个法国参考网站的几何平均数为基准，改用相同排名档位的 9 站。这个案例无法代表高校官网。",
  ],
  assisted: [
    "公开访问次数和时长 · 整站留出",
    "2026 年 11 月，利用本站公开访问次数和总时长，隐藏全部本站 PV。基准用其他站的中位浏览深度，新方法按平均会话时长校正。需要额外统计信号。",
  ],
  previous: [
    "有上月每日 PV · 隐藏本月",
    "只看相邻完整自然月。基准沿用上月合计，新方法按星期匹配，给最近一周更高权重。同一站可多次参与。",
  ],
  commercial: [
    "麦考林 · 按披露时间回放",
    "只用目标月开始前已公开的月 PV。基准采用最近已披露的同月份数据，对照最近已披露的任一月份。仅为单个企业历史案例。",
  ],
};
const factor = (n) => n.toFixed(3) + " 倍";
const number = (n) => n.toLocaleString("zh-CN");
export function setupMonths(doc) {
  const root = doc.getElementById("cn-months-study");
  if (!root) return;
  const top = add(root, "div", null, "reach-head");
  add(top, "h2", "国内与中文网站 · 全站月 PV");
  const group = choices(
    top,
    "选择月度回测",
    Object.entries(groups).map(([k, [name]]) => [k, name]),
  );
  group.id = "month-group";
  const context = add(root, "p");
  const stats = add(root, "div", null, "reach-stats");
  const notes = add(root, "p");
  const example = add(root, "div", null, "reach-head");
  add(example, "h3", "核对公开值");
  const details = add(root, "div", null, "reach-history");
  details.setAttribute("aria-live", "polite");
  add(
    root,
    "p",
    "11 个中文个人站中，4 个首页可见备案信息。两所高校的学生社区各自独立运营。公开计数可能漏掉未埋点页面，历史披露单独回测。",
  );
  function update() {
    const key = group.value || "sitemap";
    const rows = months.cases[key];
    const { count, sites, baseline, estimate } = months.checks[key];
    context.textContent = groups[key][1];
    stats.replaceChildren();
    for (const [title, text] of [
      ["基准中位误差", factor(baseline.median)],
      ["新方法中位误差", factor(estimate.median)],
      ["误差在两倍内", (100 * estimate.within2).toFixed(1) + "%"],
      ["网站数 / 站月数", sites + " / " + count],
    ]) {
      const card = add(stats, "div");
      add(card, "span", title);
      add(card, "strong", text);
    }
    notes.textContent =
      "误差倍数越接近 1 越好。第 90 百分位误差从 " +
      factor(baseline.p90) +
      " 变为 " +
      factor(estimate.p90) +
      "。";
    example.querySelector("select")?.remove();
    const select = choices(
      example,
      "选择网站和月份",
      rows.map((r, i) => [String(i), r.host + " · " + r.month]),
    );
    select.id = "month-example";
    function show() {
      const r = rows[Number(select.value || 0)];
      details.replaceChildren();
      add(details, "span", r.host + " · " + r.month);
      add(
        details,
        "strong",
        "公开值 " +
          number(r.actual) +
          " PV，估算 " +
          number(r.estimate) +
          " PV",
      );
      add(
        details,
        "p",
        "基准 " +
          number(r.baseline) +
          " PV，本次误差 " +
          factor(Math.max(r.actual / r.estimate, r.estimate / r.actual)) +
          "。",
      );
      const a = add(
        add(details, "div", null, "claim-links"),
        "a",
        "核对来源 ↗",
      );
      if (r.map) {
        const sitemap = add(a.parentNode, "a", r.pages + " 个站点地图网址 ↗");
        sitemap.href = r.map;
        sitemap.rel = "noopener noreferrer";
        sitemap.target = "_blank";
      }
      a.href = r.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    }
    select.addEventListener("change", show);
    show();
  }
  group.addEventListener("change", update);
  update();
}
