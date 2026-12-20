import { summarize } from "./traffic.js";
import panel from "./data/wiki-month.json" with { type: "json" };
import metrics from "./data/wiki-forecast.json" with { type: "json" };

const day = 86_400_000;
const stamp = (s) => s.replaceAll("-", "") + "00";
const pv = (label, value) => ({ label, value, unit: "PV" });

// Keep the archived series separate from live hourly PV and individual articles.
export function wikiMonth(url, now = Date.now()) {
  const host = url.hostname;
  if (
    url.pathname !== "/" ||
    now < Date.parse(panel.end) + day ||
    metrics.panelSHA256 !== panel.panelSHA256 ||
    !Object.hasOwn(panel.rows, host)
  )
    return null;
  const row = panel.rows[host];
  const points = row.daily.map((views, i) => ({
    time: Date.parse(panel.start) + i * day,
    views,
  }));
  const observed = row.daily.reduce((s, v) => s + v, 0);
  const facts = [pv("30 天实测", observed)];
  let note = panel.start + " 至 " + panel.end + " · 固定快照，仅含用户浏览。";
  if (row.estimate != null) {
    facts.push(
      pv("期初预测", row.estimate),
      pv("参考下限", row.lower),
      pv("参考上限", row.upper),
    );
    note += row.boosted
      ? "期初预测使用历史数据和梯度提升修正。"
      : "期初预测沿用前 30 天实测量。";
    if (row.unseen) note += "该语言的所有项目都未参与拟合或区间校准。";
  }
  return {
    url: url.origin + "/",
    measuredHost: host,
    status: "ready",
    metric: "pageviews",
    source: "Wikimedia · 30 天快照",
    sourceKind: "wiki",
    sourceUrl:
      "https://wikimedia.org/api/rest_v1/metrics/pageviews/aggregate/" +
      host +
      "/all-access/user/daily/" +
      stamp(panel.start) +
      "/" +
      stamp(panel.end),
    periodStart: panel.start,
    asOf: panel.end,
    bucket: "day",
    points,
    summary: summarize(points, "day", now),
    facts,
    note,
  };
}
