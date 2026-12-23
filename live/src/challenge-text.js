// Both pages share one scoring and redaction path. Keep language-specific copy
// here, including the messages for missing data and interval-only estimates.
const zh = {
  periods: { "calendar-month": "自然月", "rolling-30d": "滚动 30 天" },
  groups: {
    "small-sites": "小型内容站",
    "prior-month": "上月逐日计数",
    "fr-publishers": "法国出版站",
    "us-federal": "美国联邦网站",
  },
  models: {
    sitemap: "站点地图",
    "home-structure": "首页结构",
    "prior-weekday": "星期加权",
    global: "全球排名",
    regional: "地区排名",
    compact: "精简回归",
    "regional-only": "地区区间",
  },
  missing: {
    "outside-coverage": "当前历史快照未收录这个网站。",
    "insufficient-signals": "可用的域名信号不足，暂时无法可靠估算。",
    "group-only": "公开总量覆盖多个域名，不能分配给单个网站。",
  },
  loading: "正在读取历史快照…",
  loadError: "无法读取快照，请稍后再试。",
  invalidDomain:
    "请仅填写公开域名或网站首页，不要包含路径、查询参数或登录信息。",
  invalidCount: "请填写非负整数，可使用英文逗号分隔千位。",
  coverage: "覆盖范围",
  unavailable: "暂无可核对的估算",
  noModel: "缺少匹配的模型。",
  tryAnother: "这不表示流量为零。请换一个域名，或试试小型博客示例。",
  captured: "快照读取时间（本机）",
  count: "公开计数",
  measured: "已有公开实测值，没有独立估算可供核对。本次不计算模型误差。",
  estimate: "估算",
  range: "参考区间",
  noPoint: "仅提供参考区间",
  hostScope: "仅核对该主机下的全部页面。",
  domainScope: "域名信号包含子域，请核对全站范围。",
  rolling: "请按上方日期选择完整的 30 天，不能用自然月替代。",
  monthly: "请核对上方完整自然月。",
  delayed: "地图采集晚于统计月，仅供历史对照。",
  caution: "跨行业或国家使用时可能有较大偏差。",
  atypical: "该信号组合较少见。",
  wide: "参考区间过宽。",
  onlyRange: "只能检验区间是否覆盖实测值，不计算误差倍数。",
  noEstimate: "模型未提供单点估值。",
  zero: "有一项为零，无法计算误差倍数。",
  explain: (factor, hit) =>
    `误差约 ${factor} 倍，按原值判断${hit ? "低于" : "达到或超过"} 1.8 倍。`,
  inside: "实测值落在参考区间内",
  outside: "实测值落在参考区间外",
  summary: "流量观察 · 站长自测（非独立盲测）",
  rangeOnly: "仅有区间",
  skipped: "未计算倍数",
  below: "误差 < 1.8 倍",
  above: "误差 ≥ 1.8 倍",
  copied: "已复制脱敏摘要",
  manualCopy: "请手动复制已选文字",
};

const en = {
  periods: {
    "calendar-month": "Calendar month",
    "rolling-30d": "Rolling 30 days",
  },
  groups: {
    "small-sites": "Small content sites",
    "prior-month": "Previous daily counts",
    "fr-publishers": "French publishers",
    "us-federal": "US federal sites",
  },
  models: {
    sitemap: "Sitemap",
    "home-structure": "Homepage structure",
    "prior-weekday": "Weighted weekdays",
    global: "Global rank",
    regional: "Regional rank",
    compact: "Compact regression",
    "regional-only": "Regional range",
  },
  missing: {
    "outside-coverage": "This site is outside the historical snapshot.",
    "insufficient-signals":
      "There is too little evidence for a reliable estimate.",
    "group-only":
      "The reported total covers several domains and cannot be assigned to one site.",
  },
  loading: "Loading the historical snapshot…",
  loadError: "Could not load the snapshot. Wait a minute and try again.",
  invalidDomain:
    "Enter a public domain or homepage without a path, query, fragment or credentials.",
  invalidCount:
    "Enter a whole number of zero or more. You can use commas to group thousands.",
  coverage: "Coverage",
  unavailable: "No estimate available",
  noModel: "No model fits this site.",
  tryAnother:
    "Missing data does not mean zero traffic. Try another domain or the small blog example.",
  captured: "Snapshot loaded (local time)",
  count: "Public count",
  measured:
    "We have a public count for this site. There is no independent estimate to score.",
  estimate: "Estimate",
  range: "Reference range",
  noPoint: "Range only",
  hostScope: "Include all pages on this host only.",
  domainScope:
    "Signals can include subdomains. Check the scope of your analytics.",
  rolling: "Use the exact 30 days shown above, even if they span two months.",
  monthly: "Use the full calendar month shown above.",
  delayed: "The sitemap was collected after the reporting month.",
  caution: "Estimates can vary widely across countries or industries.",
  atypical: "This combination of signals is unusual.",
  wide: "The range is very wide.",
  onlyRange: "Only range coverage can be checked. There is no error ratio.",
  noEstimate: "There is no point estimate to compare.",
  zero: "One of the counts is zero, so the error ratio is undefined.",
  explain: (factor, hit) =>
    `The error ratio is about ${factor}×. Before rounding, it is ${hit ? "below" : "at or above"} 1.8×.`,
  directions: {
    high: "Overestimate",
    low: "Underestimate",
    equal: "Exact match",
  },
  inside: "Your count is within the range",
  outside: "Your count is outside the range",
  summary: "Traffic Watch · Owner self-check (no independent validation)",
  rangeOnly: "Range only",
  skipped: "No ratio",
  below: "Error < 1.8×",
  above: "Error ≥ 1.8×",
  copied: "Redacted summary copied",
  manualCopy: "Copy the selected text manually",
};

export function challengeText(language) {
  const english = language === "en";
  const copy = english ? en : zh;
  const number = new Intl.NumberFormat(language).format;
  const join = (parts) => parts.join(english ? " " : "");
  const modelLabel = (row) =>
    copy.groups[row.basis] + " · " + copy.models[row.model];
  const interval = (inside) => (inside ? copy.inside : copy.outside);

  function periodLabel({ kind, start, end }) {
    return (
      copy.periods[kind] + " · " + start + (english ? " – " : " 至 ") + end
    );
  }

  function scopeHint(row, domain) {
    return (
      domain +
      " · " +
      join([
        ["sitemap", "prior-weekday", "home-structure"].includes(row.model)
          ? copy.hostScope
          : copy.domainScope,
        row.period.kind === "rolling-30d" ? copy.rolling : copy.monthly,
      ])
    );
  }

  function estimateNote(row) {
    const notes = [
      modelLabel(row) + (english ? " model." : "模型。"),
      row.model === "prior-weekday"
        ? english
          ? "Uses the previous month’s public daily counts."
          : "用上月公开逐日计数预测。"
        : row.model === "home-structure"
          ? english
            ? "Estimated from a December homepage snapshot."
            : "按 12 月首页快照回看 11 月。"
          : row.model === "sitemap"
            ? copy.delayed
            : copy.caution,
    ];
    if (row.flags.includes("atypical")) notes.push(copy.atypical);
    if (row.flags.includes("no-sitemap"))
      notes.push(
        english ? "No usable sitemap was available." : "未取得可用的站点地图。",
      );
    if (row.value === null) {
      if (row.flags.includes("wide-interval")) notes.push(copy.wide);
      notes.push(copy.onlyRange);
    }
    return join(notes);
  }

  function explainScore({ factor, direction, hit }) {
    if (factor === null)
      return direction === null ? copy.noEstimate : copy.zero;
    return copy.explain(number(factor), hit);
  }

  // Allowlist the fields in a public summary. Even the exact ratio can reveal
  // a private count when the model's estimate is known.
  function feedbackText(row, { direction, hit, inside }) {
    return [
      copy.summary,
      periodLabel(row.period),
      modelLabel(row),
      [
        direction ?? copy.rangeOnly,
        hit === null ? copy.skipped : hit ? copy.below : copy.above,
        interval(inside),
      ].join(" · "),
    ].join("\n");
  }

  function sourceLabel({ source, hosts }) {
    const name = english && source === "Umami 公开统计" ? "Umami" : source;
    return name + " · " + hosts.join(english ? ", " : "、");
  }

  return {
    copy,
    number,
    periodLabel,
    scopeHint,
    estimateNote,
    explainScore,
    feedbackText,
    sourceLabel,
    interval,
    missing: (reason) =>
      join([copy.missing[reason] ?? copy.noModel, copy.tryAnother]),
  };
}
