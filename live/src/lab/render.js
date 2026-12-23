// Render every external value as text, including domain names and source
// labels. Links are optional and restricted to explicit HTTPS destinations.
function view(root) {
  const doc = root.ownerDocument;
  const en = doc.documentElement.lang === "en";
  const t = (english, chinese) => (en ? english : chinese);
  const number = new Intl.NumberFormat(en ? "en" : "zh-CN", {
    maximumFractionDigits: 3,
  });
  const n = (value) => (value == null ? "—" : number.format(value));
  function node(tag, content, className) {
    const el = doc.createElement(tag);
    if (content != null) el.textContent = content;
    if (className) el.className = className;
    return el;
  }
  function stats(values) {
    const list = node("dl", null, "stats");
    for (const [label, value] of values) {
      const pair = node("div");
      pair.append(node("dt", label), node("dd", value));
      list.append(pair);
    }
    return list;
  }
  function table(title, labels, rows) {
    const wrap = node("div", null, "scroll");
    wrap.setAttribute("role", "region");
    wrap.setAttribute("aria-label", title);
    wrap.setAttribute("tabindex", "0");
    const grid = node("table"),
      header = node("tr"),
      head = node("thead"),
      body = node("tbody");
    for (const label of labels) {
      const th = node("th", label);
      th.setAttribute("scope", "col");
      header.append(th);
    }
    head.append(header);
    for (const row of rows) {
      const tr = node("tr");
      for (const [i, content] of row.entries()) {
        const cell = node(i === 0 ? "th" : "td");
        if (i === 0) cell.setAttribute("scope", "row");
        cell.append(content);
        tr.append(cell);
      }
      body.append(tr);
    }
    grid.append(node("caption", title, "visually-hidden"), head, body);
    wrap.append(grid);
    return wrap;
  }
  return { doc, t, n, node, stats, table };
}

function safeSource(source) {
  try {
    const url = new URL(source);
    if (url.protocol === "https:" && !url.username && !url.password)
      return url.href;
  } catch {
    /* A missing link does not affect the observation. */
  }
  return null;
}

export function renderAudit(root, { counts, records, comparisons, groups }) {
  const { t, n, node, stats, table } = view(root);
  const small = (label) => node("small", label);
  const factor = (value) => (value == null ? "—" : n(value) + "×");
  const cadence = (p) =>
    p.kind === "rolling-30d"
      ? t("Rolling 30 days", "滚动 30 天")
      : t("Calendar month", "自然月");
  const period = (p) => p.start + " – " + p.end;
  const basis = (key) =>
    ({
      "small-sites": t("Small sites", "小型网站"),
      "prior-month": t("Previous daily counts", "上月逐日计数"),
      "us-federal": t("US federal sites", "美国联邦网站"),
      "fr-publishers": t("French publishers", "法国出版网站"),
      "Umami 公开统计": t("Umami", "Umami 公开统计"),
    })[key] ?? key;
  const model = (key) =>
    ({
      sitemap: t("Sitemap", "站点地图"),
      "home-structure": t("Homepage structure", "首页结构"),
      "prior-weekday": t("Weighted weekdays", "星期加权"),
      "regional-only": t("Regional range", "区域区间"),
      regional: t("Regional", "区域"),
      global: t("Global", "全球"),
      compact: t("Compact", "精简模型"),
    })[key] ?? key;
  const context = (r) =>
    [basis(r.basis), model(r.model)].filter(Boolean).join(" · ");
  const category = (key) =>
    ({
      measured: t("Reported", "公开实测"),
      estimated: t("Estimated", "模型估算"),
      unavailable: t("Unavailable", "暂无结果"),
    })[key];
  const flags = {
    "wide-interval": t("Very wide range", "区间过宽"),
    "interval-only": t("Range only", "只有区间"),
    "includes-subdomains": t("Includes subdomains", "含子域名"),
    "no-sitemap": t("No usable sitemap", "未取得可用地图"),
    atypical: t("Atypical signals", "信号异常"),
  };
  const reasons = {
    "insufficient-signals": t("Insufficient signals", "信号不足"),
    "group-only": t("Only a group total is public", "只有多站合计"),
    "outside-coverage": t("Outside snapshot coverage", "不在快照范围内"),
  };
  const verdict = {
    measured: t("Reported separately", "实测单列"),
    unavailable: t("No estimate", "暂无估算"),
    estimated: t("No actual PV supplied", "未填写实测 PV"),
    range: t("Range only", "仅有区间"),
    period: t("Dates differ", "日期不匹配"),
    scope: t("Host coverage differs", "主机范围不匹配"),
    zero: t("No ratio for zero", "零值不算倍数"),
  };
  const direction = {
    high: t("High", "高估"),
    low: t("Low", "低估"),
    equal: t("Exact", "相符"),
  };
  const groupHeading = (g) =>
    [context(g), cadence(g.period), period(g.period)].join(" · ");
  function row(r) {
    const site = node("div", r.host, "host");
    const info = node("div", category(r.status));
    if (r.scope !== r.host)
      site.append(small(t("Scope ", "统计范围 ") + r.scope));
    if (r.period)
      info.append(
        small(context(r)),
        small(cadence(r.period)),
        small(period(r.period)),
      );
    if (reasons[r.reason]) info.append(small(reasons[r.reason]));
    if (r.flags.length)
      info.append(small(r.flags.map((key) => flags[key]).join(" · ")));
    const link = safeSource(r.source);
    if (link) {
      const a = node("a", t("Source ↗", "查看来源 ↗"));
      a.href = link;
      a.rel = "noreferrer noopener";
      a.target = "_blank";
      a.setAttribute("aria-label", r.host + " · " + t("Source", "来源"));
      site.append(a);
    }
    const published = node("div", n(r.value));
    if (r.low != null) published.append(small(n(r.low) + " – " + n(r.high)));
    const actual = node("div", n(r.actual));
    if (r.actual != null)
      actual.append(small(r.actualStart + " – " + r.actualEnd));
    const check = node("div", verdict[r.result]);
    if (r.result === "scored") {
      check.append(
        node("strong", factor(r.factor) + " · " + direction[r.direction]),
        small(
          r.hit
            ? t("Below 1.8×", "小于 1.8 倍")
            : t("1.8× or higher", "大于或等于 1.8 倍"),
        ),
      );
    }
    if (r.inside !== null)
      check.append(
        small(
          r.inside
            ? t("Inside range", "落在区间内")
            : t("Outside range", "落在区间外"),
        ),
      );
    return [site, info, published, actual, check];
  }

  root.replaceChildren(
    stats([
      [t("Sites", "网站"), counts.sites],
      [category("measured"), counts.measured],
      [category("estimated"), counts.estimated],
      [category("unavailable"), counts.unavailable],
    ]),
  );
  if (groups.length) {
    root.append(
      node("h3", t("Accuracy by model and period", "按模型与日期核验误差")),
      node(
        "p",
        t(
          "Each model has its own sample. Only positive point pairs count toward the 1.8× target. Ratios are rounded after scoring.",
          "按模型分别统计。点估计和实测值均大于零才计算达标率。先按原始数值判定，再对显示的倍数四舍五入。",
        ),
        "note",
      ),
    );
    for (const g of groups) {
      const group = node("section", null, "group");
      group.append(
        node("h4", groupHeading(g)),
        stats([
          [
            t("Below 1.8×", "小于 1.8 倍"),
            g.points ? g.hits + " / " + g.points : "—",
          ],
          [t("Median error", "中位误差"), factor(g.median)],
          [t("90th percentile", "P90 误差"), factor(g.p90)],
          [t("Inside range", "落在区间内"), g.covered + " / " + g.matched],
        ]),
      );
      root.append(group);
    }
  } else if (records.some((r) => r.actual != null)) {
    root.append(
      node(
        "p",
        t(
          "No matching estimate to score. Check the dates, scope and status below.",
          "没有可评分的估算，请核对下表中的日期、主机范围和状态。",
        ),
        "note",
      ),
    );
  }
  root.append(
    node("h3", t("Details by site", "逐站明细")),
    table(
      t("Snapshot and actual pageviews", "快照与后台 PV 对照"),
      [
        t("Site", "网站"),
        t("Source and period", "来源与日期"),
        t("Snapshot PV", "快照 PV"),
        t("Your PV", "后台 PV"),
        t("Check", "核验"),
      ],
      records.map(row),
    ),
  );
  if (comparisons.length) {
    root.append(
      node("h3", t("Comparable sites", "同口径网站")),
      node(
        "p",
        t(
          "Each chart has its own scale. Only results with matching source, model and dates appear together.",
          "每张图独立设置刻度。仅将来源、模型和日期一致的结果绘在一起。",
        ),
        "note",
      ),
    );
  }
  for (const g of comparisons) {
    const section = node("section", null, "group");
    section.append(node("h4", category(g.status) + " · " + groupHeading(g)));
    for (const { scope, value } of g.entries) {
      const line = node("div", null, "ranking");
      const meter = node("meter");
      meter.setAttribute("min", "0");
      meter.setAttribute("max", String(g.entries[0].value || 1));
      meter.setAttribute("value", String(value));
      meter.setAttribute("aria-hidden", "true");
      line.append(node("span", scope), meter, node("strong", n(value) + " PV"));
      section.append(line);
    }
    root.append(section);
  }
}

const date = (month, i) => month + "-" + String(i + 1).padStart(2, "0");

export function forecastCSV(forecast) {
  return [
    [
      "date",
      "forecast_pv",
      "source_month",
      "source_pv",
      "forecast_month",
      "forecast_month_pv",
    ],
    ...forecast.daily.map((value, i) => [
      date(forecast.month, i),
      value,
      forecast.sourceMonth,
      forecast.baseline,
      forecast.month,
      forecast.estimate,
    ]),
  ];
}

export function renderForecast(root, f) {
  const { doc, t, n, node, stats, table } = view(root);
  const dayValue = t("Predicted daily PV", "预计每日 PV");
  const change = f.baseline ? f.estimate / f.baseline - 1 : null;
  const pct =
    change === null
      ? "—"
      : new Intl.NumberFormat(doc.documentElement.lang, {
          style: "percent",
          maximumFractionDigits: 1,
          signDisplay: "exceptZero",
        }).format(change);
  root.replaceChildren(
    stats([
      [f.month + " · " + t("Forecast PV", "预计 PV"), n(f.estimate)],
      [f.sourceMonth + " · " + t("Actual PV", "实际 PV"), n(f.baseline)],
      [t("Monthly change", "较上月"), pct],
      [t("Days in forecast", "预测天数"), f.days],
    ]),
  );
  const plot = node("figure");
  const peak = Math.max(...f.daily);
  plot.append(node("figcaption", dayValue + " · " + f.month));
  const svg = (tag, attrs) => {
    const el = doc.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    return el;
  };
  // The table contains the accessible equivalent, including exact eighths.
  const bars = svg("svg", {
    viewBox: "0 0 " + f.days * 20 + " 108",
    "aria-hidden": "true",
  });
  f.daily.forEach((pv, i) => {
    const height = peak ? (pv / peak) * 104 : 0;
    const bar = svg("rect", {
      x: i * 20 + 2,
      y: 106 - height,
      width: 16,
      height,
      rx: 3,
    });
    const title = svg("title", {});
    title.textContent = date(f.month, i) + " · " + n(pv) + " PV";
    bar.append(title);
    bars.append(bar);
  });
  const labels = node("div", null, "axis");
  labels.append(
    node("span", date(f.month, 0)),
    node("span", t("Peak ", "最高 ") + n(peak) + " PV"),
    node("span", date(f.month, f.days - 1)),
  );
  plot.append(bars, labels);
  const details = node("details");
  details.append(
    node("summary", t("View all daily values", "查看每日明细")),
    table(
      dayValue,
      [t("Date", "日期"), dayValue],
      f.daily.map((v, i) => [date(f.month, i), n(v)]),
    ),
  );
  root.append(
    plot,
    node(
      "p",
      t(
        "Daily values keep fractional pageviews. The monthly total is rounded once after summing. Changes include differences in month length.",
        "每日保留小数，按月汇总后才取整。月度变化包含月份天数差异。",
      ),
      "note",
    ),
    details,
  );
}
