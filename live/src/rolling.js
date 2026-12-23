import { ui, locale } from "./locale.js";
import { download } from "./export.js";
import { seriesFor, periodChange, signedPercent } from "./periods.js";

const get = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat(locale);
function cell(text) {
  const td = document.createElement("td");
  td.textContent = text;
  return td;
}

export function renderRolling(report) {
  const windows = report.windows;
  get("rolling").hidden = !windows?.length;
  if (!windows?.length) return;
  const { rolling } = seriesFor(null, report);
  const delta = periodChange(rolling);
  get("rolling-note").textContent =
    (delta == null
      ? ui("尚无完整的前 30 天对照。")
      : ui("浏览量较前 30 天 ") + signedPercent(delta) + ui("。")) +
    ui("每行覆盖截至当日的 30 天，相邻记录有重叠，不能相加。");
  const rows = windows.slice().reverse();
  get("rolling-table").replaceChildren(
    ...rows.map((w) => {
      const tr = document.createElement("tr");
      tr.append(
        cell(w.end),
        cell(fmt.format(w.views)),
        cell(fmt.format(w.visits)),
        cell((w.views / w.visits).toFixed(2)),
      );
      return tr;
    }),
  );
  get("rolling-export").onclick = () =>
    download(
      [
        [
          ui("统计主机"),
          ui("起始日"),
          ui("截止日"),
          ui("30 天 PV"),
          ui("30 天访问次数"),
          ui("来源"),
        ],
        ...rows.map((w) => [
          report.measuredHost,
          w.start,
          w.end,
          w.views,
          w.visits,
          report.sourceUrl,
        ]),
      ],
      report.measuredHost + "-dap",
    );
}
