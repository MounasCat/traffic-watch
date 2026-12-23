import { ui, locale } from "./locale.js";
import external from "./data/cn-external.json" with { type: "json" };
import months from "./data/cn-months.json" with { type: "json" };
import { add, choices } from "./study-controls.js";

const { estimated, sites: tested, inInterval } = external.coverage;
const groups = {
  structure: [
    ui("只输入网址 · 首页与站点地图"),
    ui(
      "2026 年 11 月，逐站隐藏本站全部 PV。12 月采集首页和地图，属于事后检验。12 站中 8 站可试算，2 站规模越界，1 站无地图，1 站只给排名参考。后 4 站也纳入压力测试。",
    ),
  ],
  external: [
    ui("新站检验 · 只输入网址"),
    ui`2026 年 11 月，${tested} 个新站中 ${estimated} 站可试算，原版区间覆盖 ${inInterval} 站。只用原来的 10 个站点训练，隐藏新站全部流量。12 月采集地图与首页，属于事后检验。候选模型将各特征权重向均分收缩，中位误差增加，保留原版。查询时优先显示公开计数，实测不计入模型命中。`,
  ],
  externalPrevious: [
    ui("新站检验 · 已知上月逐日 PV"),
    ui(
      "只比较相邻的完整月份。基准沿用上月合计，对照方案按星期匹配上月最后四周，越近权重越高。每站可以有多条记录，不能代表只输入网址的精度。",
    ),
  ],
  eligible: [
    ui("首页与地图 · 可试算的 8 站"),
    ui(
      "11 月 12 站中，8 站有可用地图且网址总数处于其他训练站范围内。首页与地图晚于目标月。把其余 4 站无法试算也计为失败时，只有 8 / 12 达标。",
    ),
  ],
  earlier: [
    ui("补测 · 4 至 6 月的 21 个站月"),
    ui(
      "沿用 11 月留出本站时的估算值，回看 9 站新核对的完整月份。没有用这些月份重新训练。12 个站月符合试算范围，3 个越界，6 个无地图。相同站点多次参与，属于事后检验。",
    ),
  ],
  dwell: [
    ui("访问次数与时长 · 跨站跨月校准"),
    ui(
      "需要本站当月访问次数和总时长。只从其他站更早的月份学习每多浏览一页的典型秒数，与按平均会话时长回归比较。79 个站月中 62 个有足够数据，不能代表单凭网址的精度。",
    ),
  ],
  sitemap: [
    ui("只输入网址 · 补充站点地图"),
    ui(
      "2026 年 11 月，整站留出。基准按排名档位估算或用未匹配组的中位数。用 12 月 21 日公开站点地图的链接数补充 10 站。地图晚于目标月，属于事后检验。另 2 站沿用基准。",
    ),
  ],
  supported: [
    ui("站点地图 · 规模在范围内"),
    ui(
      "在相同的 12 站中，仅看有地图且网址数量落在其他训练站范围内的 8 站。每次留出目标站，基准为其余未匹配档位的网站中位数。地图采集于目标月结束后。",
    ),
  ],
  blind: [
    ui("只输入网址 · 全部 12 站"),
    ui(
      "2026 年 11 月，留出目标站全部 PV。基准用其余网站的中位数。只有一个站能按中国区档位估算，其他 11 站用同样缺少信号的站点中位数做压力测试。误差较大，查询页不展示这种填充值。",
    ),
  ],
  cold: [
    ui("只输入网址 · 匹配档位"),
    ui(
      "2026 年 11 月，仅有一个高校学生社区满足条件。以 17 个法国参考网站的几何平均数为基准，改用相同排名档位的 9 站。这个案例无法代表高校官网。",
    ),
  ],
  assisted: [
    ui("公开访问次数和时长 · 整站留出"),
    ui(
      "2026 年 11 月，利用本站公开访问次数和总时长，隐藏全部本站 PV。基准用其他站的中位浏览深度，新方法按平均会话时长校正。需要额外统计信号。",
    ),
  ],
  previous: [
    ui("有上月每日 PV · 隐藏本月"),
    ui(
      "只看相邻完整自然月。基准沿用上月合计，新方法按星期匹配，给最近一周更高权重。同一站可多次参与。",
    ),
  ],
  commercial: [
    ui("麦考林 · 按披露时间回放"),
    ui(
      "只用目标月开始前已公开的月 PV。基准采用最近已披露的同月份数据，对照最近已披露的任一月份。仅为单个企业历史案例。",
    ),
  ],
};
const previous = {
  structure: "legacyStructure",
  eligible: "legacyEligible",
  earlier: "legacyEarlier",
};
const factor = (n) => n.toFixed(3) + ui(" 倍");
const number = (n) => n.toLocaleString(locale);
const change = (a, b) => (a === b ? ui`仍为 ${b}` : ui`从 ${a}变为 ${b}`);
export function setupMonths(doc) {
  const root = doc.getElementById("cn-months-study");
  if (!root) return;
  const top = add(root, "div", null, "reach-head");
  add(top, "h2", ui("国内与中文网站 · 全站月 PV"));
  const group = choices(
    top,
    ui("选择月度回测"),
    Object.entries(groups).map(([k, [name]]) => [k, name]),
  );
  group.id = "month-group";
  const context = add(root, "p");
  const stats = add(root, "div", null, "reach-stats");
  const notes = add(root, "p");
  const example = add(root, "div", null, "reach-head");
  add(example, "h3", ui("核对公开值"));
  const details = add(root, "div", null, "reach-history");
  details.setAttribute("aria-live", "polite");
  add(
    root,
    "p",
    ui(
      "原样本的 11 个中文个人站中，4 个首页可见备案信息。两所高校的学生社区各自独立运营。公开计数可能漏掉未埋点页面，历史披露单独回测。",
    ),
  );
  function update() {
    const key = group.value || "structure";
    const study = Object.hasOwn(external.cases, key) ? external : months;
    const rows = study.cases[key];
    const { count, sites, baseline, estimate, target } = study.checks[key];
    const old = months.checks[previous[key]];
    const reference = old?.estimate ?? baseline;
    const before = old?.target.estimate ?? target.baseline;
    context.textContent = groups[key][1];
    stats.replaceChildren();
    for (const [title, text] of [
      [old ? ui("旧版中位误差") : ui("基准中位误差"), factor(reference.median)],
      [
        key === "external" ? ui("候选中位误差") : ui("新方法中位误差"),
        factor(estimate.median),
      ],
      [ui("误差低于 1.8 倍"), target.estimate.hits + " / " + count],
      [ui("网站数 / 站月数"), sites + " / " + count],
    ]) {
      const card = add(stats, "div");
      add(card, "span", title);
      add(card, "strong", text);
    }
    notes.textContent =
      ui`低于 1.8 倍的记录${change(before.hits + ui(" 条"), target.estimate.hits + ui(" 条"))}。` +
      ui`第 90 百分位误差${change(factor(reference.p90), factor(estimate.p90))}。` +
      ui`最差误差${change(factor(before.worst), factor(target.estimate.worst))}。`;
    if (old) {
      const adjusted = new Set(
        rows.filter((r) => r.topics != null).map((r) => r.host),
      );
      notes.textContent += ui`按网址总数及缺测回退规则计算，${target.baseline.hits} 条达标。旧版统计内容页、目录和首页内链。新版校正相互标注的译文，仅 ${adjusted.size} 站的估值改变，不能据此推断其他网站的精度。`;
    }
    example.querySelector("select")?.remove();
    const select = choices(
      example,
      ui("选择网站和月份"),
      rows.map((r, i) => [String(i), r.host + " · " + r.month]),
    );
    select.id = "month-example";
    // Show the largest baseline miss first in the independent study.
    const misses = rows.map((r) =>
      Math.max(r.actual / r.baseline, r.baseline / r.actual),
    );
    const changed =
      key === "external"
        ? misses.indexOf(Math.max(...misses))
        : rows.findIndex((r) => r.topics != null);
    if (changed >= 0)
      select.querySelector(`option[value="${changed}"]`).selected = true;
    function show() {
      const r = rows[Number(select.value || 0)];
      details.replaceChildren();
      add(details, "span", r.host + " · " + r.month);
      add(
        details,
        "strong",
        ui("公开值 ") +
          number(r.actual) +
          (key === "external" ? ui(" PV，候选估算 ") : ui(" PV，估算 ")) +
          number(r.estimate) +
          " PV",
      );
      add(
        details,
        "p",
        (old ? ui("旧版 ") : ui("基准 ")) +
          number(old ? (r.unadjusted ?? r.estimate) : r.baseline) +
          (key === "external"
            ? ui(" PV，原版误差 ") +
              factor(misses[Number(select.value || 0)]) +
              ui("，候选误差 ")
            : ui(" PV，本次误差 ")) +
          factor(Math.max(r.actual / r.estimate, r.estimate / r.actual)) +
          ui("。"),
      );
      if (r.support) {
        const note = {
          missing: ui(
            "没有可用地图。仅用其他缺排名站点的中位数做压力测试，查询时不给估值。",
          ),
          outside: ui("网址总数超出训练站范围。仅作压力测试，查询时不给估值。"),
          tier: ui("只能匹配排名档位。此处用同档参考站的几何平均数评分。"),
          structure: ui("规模在可试算范围内。"),
        };
        add(details, "p", note[r.support]);
        if (r.content != null)
          add(
            details,
            "p",
            ui`内容页 ${number(r.content)} 个，父目录 ${number(r.directories)} 个，首页内链 ${number(r.links)} 个。`,
          );
        if (r.topics != null)
          add(
            details,
            "p",
            ui`同一主机的译文互相标注，合并后有 ${number(r.topics)} 个内容页、${number(r.parents)} 个父目录。训练使用原始计数，试算取合并前后两次估值的几何平均。无需抓取译文。`,
          );
      }
      if (r.dwell)
        add(
          details,
          "p",
          ui`访问 ${number(r.visits)} 次，累计 ${number(r.seconds)} 秒。另 ${r.peers} 站估得每增加一页约用 ${r.dwell.toFixed(1)} 秒。`,
        );
      const a = add(
        add(details, "div", null, "claim-links"),
        "a",
        ui("核对来源 ↗"),
      );
      if (r.map) {
        const sitemap = add(
          a.parentNode,
          "a",
          r.pages + ui(" 个站点地图网址 ↗"),
        );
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
