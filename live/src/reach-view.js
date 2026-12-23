import { english, ui, locale } from "./locale.js";
import { setupMonths } from "./month-view.js";
import { setupSiteStudy } from "./cn-sites-view.js";
import { setupRecovery } from "./recovery-view.js";
import { setDigits } from "./showcase/digits.js";
import cnMonths from "./data/cn-months.json" with { type: "json" };
import lean from "./data/market-summary.json" with { type: "json" };
import monthly from "./data/monthly-summary.json" with { type: "json" };
import summary from "./data/regional-summary.json" with { type: "json" };
import calibration from "./data/dap-calibration.json" with { type: "json" };

const dap = calibration.checks.us;

const number = (x) => x.toLocaleString(locale);
const pct = (x) => (100 * x).toFixed(1) + "%";
const factor = (x) => x.toFixed(3) + ui(" 倍");
const references = [
  [ui("Tranco · 10 月 31 日"), "https://tranco-list.eu/list/7462X"],
  [
    ui("CrUX · 6 至 11 月"),
    "https://github.com/zakird/crux-top-lists/tree/main/data/global",
  ],
  [
    ui("CrUX · 地区榜"),
    "https://github.com/zakird/crux-top-lists/tree/main/data/country",
  ],
  [
    ui("Cisco Umbrella · 11 月 15 日（ZIP）"),
    "https://s3-us-west-1.amazonaws.com/umbrella-static/top-1m-2026-11-15.csv.zip",
  ],
  [ui("Common Crawl · 8 至 10 月"), "https://commoncrawl.org/web-graphs"],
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
  const fr = r.key !== "us";
  const regional = r.key === "regional";
  add(
    box,
    "span",
    fr
      ? ui("按法国出版网站 · 11 月")
      : ui("按美国联邦网站 · 11 月 11 日至 12 月 10 日"),
  );
  const wide = r.wide;
  add(
    box,
    "strong",
    regional
      ? ui("仅提供区间")
      : wide
        ? ui("区间过宽")
        : number(r.estimate) + " PV",
  );
  add(
    box,
    "p",
    ui("参考范围 ") +
      number(r.low) +
      " – " +
      number(r.high) +
      " PV" +
      (wide ? ui("。上下界相差超过 100 倍，隐藏单点。") : ""),
  );
  if (regional)
    add(box, "p", ui("全球榜缺少当月记录，按地区榜、链接图和 Tranco 估算。"));
  if (!fr && !r.original) {
    add(
      box,
      "p",
      ui`美国 DAP 只统计参与主机。强制评分时，${dap.target.hits}/${dap.count} 站的误差低于 1.8 倍。对未通过原匹配条件的域名，另测 ${dap.unmatched.n} 站中仅 ${dap.unmatched.hits} 站达标。`,
    );
  } else if (!regional && !r.original) {
    const group = r.monthly ? lean.lean : summary[r.key];
    add(
      box,
      "p",
      ui`参考组回测中 ${group.target.hits}/${group.count} 站的误差低于 1.8 倍。目标站可能超出这个范围。`,
    );
  }
  if (r.cnMonths)
    add(
      box,
      "p",
      ui`仅在中国区上榜，近六个月主站匹配 ${r.cnMonths} 次。法国单地区样本只有 15 站，国内误差未知。`,
    );
  if (r.monthly)
    add(
      box,
      "p",
      ui(
        "模型区分主站和子域，并比较主站在最热门地区与其余地区的热度。共使用 24 个地区的排名，尚未在国内完成校准。",
      ),
    );
  if (r.atypical)
    add(
      box,
      "p",
      ui("该站的信号组合在参考组中较少见。即使有相近网站，误差仍可能很大。"),
    );
  if (r.original)
    add(box, "p", ui("地区特征与这组样本差异过大，沿用全球榜模型。"));
  const detail = add(box, "details");
  add(detail, "summary", ui("查看最相近的 3 个实测样本"));
  for (const { name, pv, url } of r.peers) {
    const p = add(detail, "div");
    link(p, name + " ›", url);
    add(p, "span", number(pv) + " PV");
  }
  add(
    detail,
    "p",
    fr
      ? ui("来源为 ACPM 认证月报。")
      : ui("来源为美国 DAP 参与主机合计，可能存在漏报。"),
  );
}

function monthLabel(month) {
  return english
    ? new Date(Date.UTC(2026, month - 1)).toLocaleDateString(locale, {
        month: "short",
        timeZone: "UTC",
      })
    : month + " 月";
}

export function showReach(doc, item, measured) {
  const panel = doc.getElementById("reach");
  panel.replaceChildren();
  panel.hidden = !item;
  if (!item) return;
  add(panel, "h3", item.domain + ui(" · 公开信号"));
  if (item.prior) {
    const r = item.prior;
    const box = add(panel, "div", null, "reach-case");
    add(box, "span", ui("2026 年 11 月 · 依据上月计数估算"));
    add(box, "strong", number(r.estimate) + " PV");
    add(
      box,
      "p",
      ui`10 月公开计数为 ${number(r.priorPv)} PV。用最后四周的星期分布估算，参考范围为 ${number(r.low)} 至 ${number(r.high)} PV。11 月没有完整实测。`,
    );
    link(panel, ui("核对上月计数"), r.source);
    return;
  }
  if (item.smallSite) {
    const r = item.smallSite;
    if (!measured) {
      const box = add(panel, "div", null, "reach-case");
      add(box, "span", ui("2026 年 11 月 · 首页结构估算"));
      const bounds = number(r.low) + " – " + number(r.high) + " PV";
      add(
        box,
        "strong",
        r.estimate == null ? bounds : number(r.estimate) + " PV",
      );
      if (r.estimate != null)
        add(box, "p", ui`参考范围为 ${bounds}。实际浏览量可能超出范围。`);
      add(
        box,
        "p",
        ui`用 ${number(r.sites)} 个同类站的月度数据拟合。快照采于统计月之后，无法还原当时的全部页面。`,
      );
      if (r.stress)
        add(
          box,
          "p",
          ui`计入同类站中最极端的误差，范围可扩大到 ${number(r.stress.low)} – ${number(r.stress.high)} PV。`,
        );
      if (r.caution === "extrapolation")
        add(box, "p", ui("部分特征明显超出参考站范围，估算误差可能较大。"));
    }
    add(
      panel,
      "p",
      ui`${r.capturedAt.slice(0, 10)} 的首页有 ${number(r.links)} 条不同的站内路径，找到 ${number(r.datedDays)} 个截至 11 月末的日期。`,
    );
    if (r.sitemapUrl) {
      add(
        panel,
        "p",
        ui`同一主机的站点地图列出 ${number(r.pages)} 个不同网址。`,
      );
      link(panel, ui("核对站点地图"), r.sitemapUrl);
    } else {
      add(panel, "p", ui("未取得可用的站点地图，仅参考首页信号。"));
    }
    link(panel, ui("查看当前首页"), r.url);
    return;
  }
  if (item.sitemap) {
    const r = item.sitemap;
    add(
      panel,
      "p",
      ui`2026 年 12 月 21 日，公开站点地图列出 ${number(r.pages)} 个不同网址。其中约 ${number(r.content)} 个内容页，分布在 ${number(r.directories)} 个父目录中。12 月 22 日首页有 ${number(r.links)} 个不同内链。`,
    );
    if (r.topics != null)
      add(
        panel,
        "p",
        ui`合并互相标注为译文的页面后，剩下 ${number(r.topics)} 个内容页、${number(r.parents)} 个父目录。`,
      );
    link(panel, ui("核对站点地图"), r.url);
    if (measured) return;
    const box = add(panel, "div", null, "reach-case");
    const study = cnMonths.checks.eligible;
    add(box, "span", ui("小型内容网站 · 月 PV 试算"));
    add(box, "strong", number(r.estimate) + " PV");
    if (r.topics != null)
      add(
        box,
        "p",
        ui`合并前估算为 ${number(r.unadjusted)} PV。此处取合并前后估值的几何平均。`,
      );
    add(
      box,
      "p",
      ui`参考范围 ${number(r.low)} – ${number(r.high)} PV。按 ${r.sites} 个小站的 2026 年 11 月公开计数拟合。地图采集时间较晚，结果仅供比较。符合规模条件的 ${study.count} 个回测站中有 ${study.target.estimate.hits} 个低于 1.8 倍，最差 ${factor(study.target.estimate.worst)}。`,
    );
    return;
  }
  if (item.sample) {
    add(
      panel,
      "p",
      ui`2026 年 9 至 11 月，该主机连续三个月在中国区 Chrome 榜单前 ${number(item.bucket)} 档。11 月未匹配全球榜和其他 23 个地区。`,
    );
    link(panel, ...references[2]);
    if (measured) return;
    const peers = item.sample;
    const pv = peers.map((r) => r.pv);
    const box = add(panel, "div", null, "reach-case");
    add(box, "span", ui`同档位的 ${peers.length} 个法国出版网站 · 11 月`);
    add(
      box,
      "strong",
      number(Math.min(...pv)) + " – " + number(Math.max(...pv)) + " PV",
    );
    add(
      box,
      "p",
      ui(
        "这是这些参考网站的实测最小值与最大值，不能当作目标网站的置信区间。缺少链接图，国内验证样本仅有一个学生社区，暂不提供单点。",
      ),
    );
    const bound = Math.sqrt(Math.max(...pv) / Math.min(...pv));
    if (bound >= 1.8)
      add(
        box,
        "p",
        ui`仅凭这个档位给所有参考站同一个估值，最差误差至少为 ${factor(bound)}，无法全部低于 1.8 倍。`,
      );
    const more = add(box, "details");
    add(more, "summary", ui("查看同档网站的认证月报"));
    for (const p of peers) {
      const row = add(more, "div");
      link(row, p.host + " ›", p.url);
      add(row, "span", number(p.pv) + " PV");
    }
    return;
  }
  add(
    panel,
    "p",
    ui(
      "2026 年固定快照，包含该域名下的子域信号。排名与收录规模都不能直接换算成浏览量。",
    ),
  );
  const stats = add(panel, "div", null, "reach-stats");
  stat(stats, ui("Tranco 排名"), item.rank ? number(item.rank) : ui("未匹配"));
  stat(stats, ui("链接中心性排名"), number(item.harmonic));
  stat(stats, ui("PageRank 排名"), number(item.pageRank));
  stat(stats, ui("收录主机"), number(item.hosts));
  if (item.regional) {
    const {
      markets,
      total,
      homeWeight,
      dnsHosts,
      dnsHomeRank,
      cnOrigins,
      cnHomeTier,
    } = item.regional;
    add(
      panel,
      "p",
      ui`11 月在 ${total} 个地区的 Chrome 榜单中匹配 ${markets} 个地区，` +
        (homeWeight ? ui("其中包含主站。") : ui("未匹配主站。")) +
        (cnOrigins
          ? ui`中国区有 ${cnOrigins} 个来源，` +
            (cnHomeTier
              ? ui`主站进入前 ${number(cnHomeTier)} 档。`
              : ui("仅匹配子域。"))
          : ""),
    );
    if (dnsHosts)
      add(
        panel,
        "p",
        ui`Cisco Umbrella 榜单匹配 ${dnsHosts} 个域名，` +
          (dnsHomeRank
            ? ui`主站最高排名 ${number(dnsHomeRank)}。`
            : ui("未匹配主站。")) +
          ui("DNS 查询也可能来自应用或后台服务。"),
      );
  }
  if (item.university) {
    const { size, position, neighbors } = item.university;
    add(
      panel,
      "p",
      ui("在收录的 ") +
        size +
        ui(" 个 .edu.cn 域名中，链接中心性排第 ") +
        position +
        ui("。邻近域名为 ") +
        neighbors.map(([h]) => h).join(ui("、")) +
        ui("。"),
    );
    const { homeTiers } = item.university;
    const count = homeTiers.filter(Boolean).length;
    if (count) {
      add(panel, "h3", ui`中国区主站排名档位 · 6 至 11 月上榜 ${count} 次`);
      const chart = add(panel, "div", null, "reach-months");
      homeTiers.forEach((v, i) => {
        const label = add(chart, "div");
        add(label, "span", monthLabel(i + 6));
        add(label, "b", v ? ui("前 ") + number(v) : "—");
      });
    }
    add(
      panel,
      "p",
      ui(
        "主站仅含根域和 www。邮箱、图书馆等子域的使用热度不能代表官网浏览量。",
      ) +
        (!item.regional?.cnHomeTier
          ? ui("11 月中国区未匹配主站，暂不试算。")
          : ""),
    );
  }
  add(panel, "h3", ui("全球 Chrome 热度 · 含子域"));
  const months = add(panel, "div", null, "reach-months");
  item.weights.forEach((weight, i) => {
    const label = add(months, "div");
    add(label, "span", monthLabel(i + 6));
    add(label, "b", weight ? number(weight) : "—");
  });
  add(
    panel,
    "p",
    ui(
      "CrUX 热度为各上榜来源的 100 万除以排名档位后求和，横线表示当月未匹配。",
    ) +
      (item.tier
        ? ui("11 月有 ") +
          item.origins +
          ui(" 个来源，最高进入全球前 ") +
          number(item.tier) +
          ui(" 档。")
        : ui("11 月未匹配，不能据此推断浏览量为零。")),
  );
  if (item.lastMatch) {
    const { month, count, tier, host } = item.lastMatch;
    const box = add(panel, "div", null, "reach-history");
    add(box, "span", ui("全球榜最近一次匹配 · 2026 年 ") + monthLabel(month));
    add(box, "strong", host);
    add(
      box,
      "p",
      ui("当月共匹配 ") +
        count +
        ui(" 个来源，最高进入全球前 ") +
        number(tier) +
        ui(" 档。") +
        (host !== item.domain && host !== "www." + item.domain
          ? ui("这里列出的是子域名，不能代表主站或全站流量。")
          : ui("历史排名不能代替当月浏览量。")),
    );
  }
  const refs = add(panel, "div", null, "reach-links");
  for (const [name, url] of references) link(refs, name + " ›", url);
  if (measured) return;
  if (!item.scenarios) {
    if (item.university && item.regional?.cnHomeTier && !item.tier)
      add(panel, "p", ui("地区覆盖或相似样本不足，暂不试算浏览量。"));
    return;
  }
  if (!item.scenarios.length) {
    add(
      panel,
      "p",
      ui("与两组训练样本都相距较远，保留信号，不提供跨行业估算。"),
    );
    return;
  }
  add(panel, "h3", ui("用相似站点试算域名浏览量"));
  add(
    panel,
    "p",
    ui(
      "假设该域名与下列站群的流量规律相似。以下是 2026 年历史估算，未用目标站 PV。跨地区和行业的实际误差未知，结果不能当作本站实测或相加。",
    ) +
      (item.university
        ? ui("缺少中国高校同期校准数据，以下范围涵盖域名下的子域，仅供比较。")
        : ""),
  );
  const cards = add(panel, "div", null, "reach-cases");
  item.scenarios.forEach((r) => scenario(cards, r));
  if (item.scenarios.length === 1 && item.scenarios[0].key !== "regional")
    add(panel, "p", ui("另一组样本相似度不足，已省略。"));
}

export function setupReach(doc) {
  setupRecovery(doc);
  setupSiteStudy(doc);
  setupMonths(doc);
  const root = doc.getElementById("reach-study");
  root.innerHTML = `
 <div class="reach-head"><h2>${ui("只知道网址，能估多准？")}</h2>
 <select aria-label="${ui("选择评测站群")}" id="reach-group">
 <option value="lean">${ui("法国 · 网页可估站点")}</option><option value="lean_all">${ui("法国 · 全部站点")}</option>
 <option value="lean_oct">${ui("法国 · 10 月交叉核对")}</option><option value="lean_pro">${ui("法国 · 专业站留出")}</option>
 <option value="lean_transfer">${ui("新版 · 跨市场检验")}</option>
 <option value="month">${ui("旧版 · 法国自然月")}</option><option value="month_pro">${ui("自然月 · 专业站留出")}</option><option value="month_transfer">${ui("自然月模型 · 跨市场检验")}</option>
 <option value="fr">${ui("法国 · 上一版出版网站")}</option><option value="us">${ui("美国 · 联邦网站")}</option><option value="professional">${ui("法国 · 整组留出专业站")}</option>
 <option value="transfer_us">${ui("法国训练 · 美国验证")}</option><option value="transfer_fr">${ui("美国训练 · 法国验证")}</option>
 <option value="regional">${ui("法国 · 不使用全球榜")}</option><option value="absent">${ui("法国 · 当月全球榜缺失")}</option>
 <option value="cz">${ui("捷克计数器 · 全部")}</option><option value="commerce">${ui("捷克计数器 · 电商和商业")}</option><option value="education">${ui("捷克计数器 · 教育类")}</option><option value="other">${ui("捷克计数器 · 其他站点")}</option></select></div>
 <p id="reach-context"></p>
 <div class="reach-stats"><div><span id="reach-base">${ui("原模型")}</span><strong></strong></div><div><span id="reach-next">${ui("加入地区信号")}</span><strong></strong></div><div><span>${ui("误差低于 1.8 倍")}</span><strong></strong></div><div><span>${ui("区间覆盖率")}</span><strong></strong></div></div>
 <p id="reach-compare"></p>
 <details id="reach-cost"><summary>${ui("训练站点少一半，误差怎么变？")}</summary>
 <p>${ui("每轮保留同一批测试网站，只减少训练站。下表按 5 次不同的分组求平均。所有 171 站都参与评分，达标指误差低于 1.8 倍。")}</p>
 <table aria-label="${ui("不同训练规模的平均达标站数和新版中位误差")}"><thead><tr><th scope="col">${ui("每折训练")}</th><th scope="col">${ui("原版达标")}</th><th scope="col">${ui("新版达标")}</th><th scope="col">${ui("新版中位")}</th></tr></thead><tbody></tbody></table>
 <p>${ui("每次分组都会重新训练模型和校准区间。排名、链接图等公开数据保持不变。下调训练规模仅用于实验。")}</p></details>
 <details id="reach-vendor"><summary>${ui("查看与 Semrush 的同月对照")}</summary><p></p><p></p></details>
 <p>${ui("前两项是中位误差倍数，越接近 1 越好。参考区间目标覆盖率为 90%。跨地区、行业和时期的误差可能更大。")}</p>`;
  const cost = doc.getElementById("reach-cost");
  const table = cost.querySelector("tbody");
  for (const { min, max, baseline, current, median } of lean.sizes) {
    const row = add(table, "tr");
    add(row, "th", (min === max ? min : min + "–" + max) + ui(" 站")).scope =
      "row";
    add(row, "td", baseline.toFixed(1));
    add(row, "td", current.toFixed(1));
    add(row, "td", factor(median));
  }
  const select = doc.getElementById("reach-group");
  function update() {
    const key = select.value || "lean";
    const compact = key.startsWith("lean");
    const vendor = doc.getElementById("reach-vendor");
    vendor.hidden = !["lean", "lean_all"].includes(key);
    cost.hidden = vendor.hidden;
    if (!vendor.hidden) {
      const panel = lean.paired[key === "lean" ? "page" : "all"];
      const { sample, available, ours, current, vendor: other } = panel;
      const [scope, results] = vendor.querySelectorAll("p");
      scope.textContent =
        ui`11 月抽取 ${sample} 站，Semrush 公开报告有 ${available} 站可用。` +
        (key === "lean"
          ? ui`按网页规则可估 ${ours} 站。`
          : ui("本组让模型对全部网站给出估值。")) +
        ui`两边可比的有 ${other.n} 站。用公开访问次数乘以每次访问页数推算 PV，比较基准为 ACPM 月报。`;
      results.textContent = ui`误差低于 1.8 倍的站点，本项目 ${current.hits} 个，Semrush 推算 ${other.hits} 个。中位误差分别为 ${factor(current.median)}、${factor(other.median)}，第 90 百分位分别为 ${factor(current.p90)}、${factor(other.p90)}。样本小且有缺失，不能代表其他网站。`;
    }
    const {
      count,
      baseline,
      current,
      coverage,
      ratio95,
      wins,
      updated,
      target,
      total,
      gained,
      lost,
      previousWorst,
    } = calibration.checks[key] ?? lean[key] ?? monthly[key] ?? summary[key];
    const calibrated = Object.hasOwn(calibration.checks, key);
    doc.getElementById("reach-next").textContent = calibrated
      ? ui("校准后")
      : compact
        ? "V32"
        : updated != null
          ? ui("加入地区分布")
          : ui("加入地区信号");
    const counters = ["cz", "commerce", "education", "other"].includes(key);
    const regional = ["regional", "absent"].includes(key);
    doc.getElementById("reach-base").textContent = calibrated
      ? ui("旧版地区模型")
      : compact
        ? "V31"
        : counters
          ? ui("仅全球榜")
          : regional
            ? ui("排名和链接图")
            : ui("原模型");
    const context = {
      lean: ui`将 ${total} 个法国出版网站逐折当作陌生网址，按网页规则试算 2026 年 11 月全站 PV。其中 ${total - count} 站因相似样本不足未显示。参照 ACPM 认证月报。`,
      lean_all: ui(
        "2026 年 11 月 ACPM 单域名认证月报。所有站点强制评分，包含网页因相似度不足会省略的结果。超出地区模型范围时保留旧版估算。",
      ),
      lean_oct: ui(
        "10 月大众站月报与同期品牌页均核实为同一个域名。用固定的 11 月留出估值与 10 月 PV 比较，包含强制评分。相同网站跨月复核，无法代表未来预测。",
      ),
      lean_pro: ui("仅用大众网站训练，整组留出专业网站。样本很少。"),
      lean_transfer: ui(
        "法国模型在美国 DAP 参与主机的滚动 30 日总量上强制评分。部分站点覆盖不完整。网页的美国估算仍使用独立模型。",
      ),
      month: ui(
        "2026 年 11 月 ACPM 单域名认证月报。沿用同一分折，对比上一版和增加地区来源总数、热度与峰值的算法。未用本站 PV。",
      ),
      month_pro: ui("仅用大众网站训练，整组留出专业站。样本较少。"),
      month_transfer: ui(
        "在美国 DAP 参与主机的滚动 30 日数据上做压力测试。国家、行业与统计期均有差异，不能据此推算国内误差。",
      ),
      fr: ui("法国 ACPM 11 月认证月报。新增 Chrome 地区榜和 Cisco DNS 热度。"),
      us: ui`美国 DAP 11 月 11 日至 12 月 10 日参与主机合计。用 Chrome 和 DNS 热度校准，低估和高估分别处理。达标数按全部站点强制评分。按网页规则可给 ${dap.ranges} 站区间、${dap.visible} 站单点。区间上界与下界之比的中位数从 ${Math.round(dap.oldRatio)} 降到 ${Math.round(dap.ratio)}。五次分组的平均 P90 从 ${factor(dap.repeatedP90.baseline)}变为 ${factor(dap.repeatedP90.current)}。另有 ${dap.unmatched.n} 站未通过原匹配条件，区间仅覆盖 ${dap.unmatched.covered} 站。`,
      transfer_fr: ui(
        "仅用美国联邦网站训练并校准，整组留出法国出版网站。按所有站点强制评分。区间很宽，高覆盖率不能说明估算精确。",
      ),
      transfer_us: ui(
        "仅用法国出版网站训练，在美国联邦网站上验证。区间覆盖率低于目标，跨地区使用需要谨慎。",
      ),
      professional: ui("只用大众站训练和校准，整组留出法国专业站。样本较少。"),
      regional: ui(
        "法国 11 月月报。只用排名、链接图和地区榜，检验缺少全球榜时的估算。",
      ),
      absent: ui(
        "法国 11 月未匹配全球榜的子集，样本较少。基于全部 190 站分折。",
      ),
    };
    doc.getElementById("reach-context").textContent =
      count +
      ui(" 个站。") +
      (counters
        ? ui(
            "独立实验，比较全球榜与加入捷克、斯洛伐克地区榜的效果。按全部 640 站分折，验证 TOPlist 12 月 12–16 日累计浏览量，未用于查询页月度估算。",
          ) +
          (key === "education"
            ? ui("教育类含学校和教育门户，不能代表中国高校。")
            : "")
        : context[key]) +
      (compact
        ? ui`其中 ${updated} 站使用新版，其余沿用旧估算。`
        : updated != null
          ? ui`其中 ${updated} 站使用新增特征，其余沿用上版估计。国内尚缺同类验证。`
          : "") +
      (["lean_oct", "lean_pro", "lean_transfer"].includes(key) ||
      key === "professional" ||
      key.startsWith("month_") ||
      key.startsWith("transfer_")
        ? ""
        : ui("按域名五折回测。"));
    const values = [
      factor(baseline.median),
      factor(current.median),
      target.hits + " / " + count,
      pct(coverage),
    ];
    root
      .querySelectorAll("strong")
      .forEach((node, i) => setDigits(node, values[i]));
    doc.getElementById("reach-compare").textContent =
      ui`低于 1.8 倍的站数从 ${target.baseline} 变为 ${target.hits}。${compact ? ui`新增 ${gained} 站达标，${lost} 站退至阈值外。最差误差从 ${factor(previousWorst)} 变为 ${factor(target.worst)}。` : ui`最差误差 ${factor(target.worst)}。`}${wins} 个站的误差降低。第 90 百分位误差从 ${factor(baseline.p90)} 变为 ${factor(current.p90)}。中位误差比的 95% 重采样区间为 ${ratio95[0]} – ${ratio95[1]}。` +
      (ratio95[0] <= 1 && ratio95[1] >= 1
        ? ui("区间包含 1，改善尚不确定。")
        : "");
  }
  select.addEventListener("change", update);
  update();
}
