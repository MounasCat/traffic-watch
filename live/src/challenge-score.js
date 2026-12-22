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
export function compareViews(
  { value, low, high },
  actual,
  directions = { high: "高估", low: "低估", equal: "相符" },
) {
  const inside = low <= actual && actual <= high;
  return { inside, ...comparePoint(value, actual, directions) };
}

// Reuse the exact same error and target for historical forecasts. A point
// forecast has no calibrated interval, so report no coverage for it.
export function comparePoint(
  value,
  actual,
  directions = { high: "high", low: "low", equal: "equal" },
) {
  if (value === null) return { direction: null, factor: null, hit: null };
  const direction =
    value > actual
      ? directions.high
      : value < actual
        ? directions.low
        : directions.equal;
  const min = Math.min(value, actual);
  const max = Math.max(value, actual);
  return {
    direction,
    factor: min === 0 ? null : max / min,
    // Compare against 9/5 exactly, even when the displayed ratio rounds to 1.8.
    hit: min === 0 ? null : BigInt(max) * 5n < BigInt(min) * 9n,
  };
}
