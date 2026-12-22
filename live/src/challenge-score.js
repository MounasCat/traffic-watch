import { normalizeTarget } from "./public-url.js";

// Only send the public hostname. In particular, pasted tracking parameters
// and credentials must never make it into the GET request or a feedback link.
export function publicHost(input) {
  const url = normalizeTarget(input);
  if (url.pathname !== "/") throw new Error("请仅填写域名或网站首页。");
  return url.hostname;
}

export function parseViews(text) {
  const value = text.trim();
  if (
    !/^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(value) ||
    !Number.isSafeInteger(Number(value.replaceAll(",", "")))
  ) {
    throw new Error("请填写非负整数，可使用英文逗号分隔千位。");
  }
  return Number(value.replaceAll(",", ""));
}

// A hidden point stays hidden. Zero counts still have a direction and can
// fall in a range, but they have no finite multiplicative error.
export function compareViews({ value, low, high }, actual) {
  const inside = low <= actual && actual <= high;
  if (value === null)
    return { inside, direction: null, factor: null, hit: null };
  const direction = value > actual ? "高估" : value < actual ? "低估" : "相符";
  const min = Math.min(value, actual);
  const max = Math.max(value, actual);
  return {
    inside,
    direction,
    factor: min === 0 ? null : max / min,
    // Compare against 9/5 exactly, even when the displayed ratio rounds to 1.8.
    hit: min === 0 ? null : BigInt(max) * 5n < BigInt(min) * 9n,
  };
}

export const periods = {
  "calendar-month": "自然月",
  "rolling-30d": "滚动 30 天",
};
export const groups = {
  "small-sites": "小型内容站",
  "fr-publishers": "法国出版站",
  "us-federal": "美国联邦网站",
};
export const models = {
  sitemap: "站点地图",
  global: "全球排名",
  regional: "地区排名",
  compact: "精简回归",
  "regional-only": "地区区间",
};

export function periodLabel(period) {
  return periods[period.kind] + " · " + period.start + " 至 " + period.end;
}

export function intervalLabel(inside) {
  return inside ? "落在参考区间内" : "落在参考区间外";
}

// Use an allowlist for the volunteer's public text. Omitting the exact ratio
// as well as both counts prevents reconstructing a count from a known estimate.
export function feedbackText(
  { period, model, basis },
  { direction, hit, inside },
) {
  return [
    "流量观察 · 站长自测（非独立盲测）",
    periodLabel(period),
    groups[basis] + " · " + models[model],
    [
      direction ?? "仅有区间",
      hit === null ? "未计算倍数" : hit ? "误差 < 1.8 倍" : "误差 ≥ 1.8 倍",
      intervalLabel(inside),
    ].join(" · "),
  ].join("\n");
}
