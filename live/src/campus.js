// A school year and a calendar year are different scopes. Keep the source's
// wording, including 人次 and 万余, out of the PV and session series.
import records from "./data/cn-campus.json" with { type: "json" };

export const campuses = records;
const bare = (host) => host.replace(/^www\./, "");
export function campusValue(row) {
  return row.value.replace(/^\d+(?=人?次$)/, (v) =>
    Number(v).toLocaleString("zh-CN"),
  );
}
export function campusLink(row) {
  return row.url + (row.page ? "#page=" + row.page : "");
}

export function campusReport(url) {
  if (!url.hostname.endsWith(".edu.cn") || url.pathname !== "/") return null;
  const rows = campuses.filter(
    (r) => !r.joint && bare(r.host) === bare(url.hostname),
  );
  if (!rows.length) return null;
  const r = rows[0];
  return {
    status: "ready",
    metric: "campus-annual",
    source: "高校信息公开年报",
    sourceKind: "public-analytics",
    url: url.origin + "/",
    sourceUrl: campusLink(r),
    measuredHost: r.host,
    facts: [
      { label: r.period + " · " + r.metric, value: campusValue(r), unit: "" },
      { label: "统计范围", value: r.name + " · " + r.scope, unit: "" },
    ],
    note: "沿用学校披露口径。访问量、人次和浏览次数的定义可能不同，不参与自然年 PV 估算。",
    disclosures: rows,
    points: [],
  };
}

export function campusBranches(host) {
  if (!host.endsWith(".edu.cn")) return [];
  const labels = new Map();
  for (const r of campuses) {
    if (r.host.endsWith("." + bare(host)) && bare(r.host) !== bare(host))
      labels.set(r.host, r.name + " · " + r.scope);
  }
  return [...labels];
}
