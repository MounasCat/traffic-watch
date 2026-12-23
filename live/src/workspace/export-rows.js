import { ui } from "../locale.js";
import { isoDay } from "../periods.js";

// Keep the observation window, reporting host and provenance alongside every value.
export function comparisonRows(matches) {
  const rows = [
    [
      ui("查询网址"),
      ui("统计对象"),
      ui("来源"),
      ui("指标"),
      ui("统计日或结束日"),
      ui("数值"),
      ui("起始日"),
      ui("来源链接"),
    ],
  ];
  for (const row of matches) {
    const start = rows.length;
    for (const point of row.history)
      rows.push([
        row.url,
        row.rankHost,
        "Tranco",
        ui("全球排名"),
        isoDay(point.time),
        point.views,
        isoDay(point.time),
        "",
      ]);
    for (const point of row.daily)
      rows.push([
        row.url,
        row.trafficHost,
        row.source,
        ui("日 PV"),
        isoDay(point.time),
        point.views,
        isoDay(point.time),
        "",
      ]);
    for (const window of row.rolling) {
      const src = "https://analytics.usa.gov/data/";
      rows.push(
        [
          row.url,
          row.name,
          ui("美国 DAP"),
          ui("30 天访问次数"),
          window.end,
          window.visits,
          window.start,
          src,
        ],
        [
          row.url,
          row.name,
          ui("美国 DAP"),
          ui("30 天 PV"),
          window.end,
          window.views,
          window.start,
          src,
        ],
      );
    }
    for (const year of row.years) {
      const end = isoDay(year.time);
      rows.push([
        row.url,
        row.name,
        ui("中国政府网站年报"),
        ui("年度 PV"),
        end,
        year.views,
        end.slice(0, 4) + "-01-01",
        year.sourceUrl,
      ]);
    }
    if (row.links != null)
      rows.push([
        row.url,
        row.linksHost,
        "Majestic Million",
        ui("外链排名"),
        row.linksDate,
        row.links,
        "",
        "",
      ]);
    if (rows.length === start)
      rows.push([row.url, "", "", ui("暂无数据"), "", "", "", ""]);
  }
  return rows;
}
