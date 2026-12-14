// Presentation snapshots only. The query and comparison paths use live reports.
import { previewPoints, lastHour, readingAt } from "./preview.js";
import sample from "./sample.json" with { type: "json" };

const symbols = {
  brand: '<path d="M4 15v5m6-13v13m6-17v17m6-10v10" stroke-width="3.4"/>',
  globe:
    '<circle cx="12" cy="12" r="10"/><ellipse cx="12" cy="12" rx="4.5" ry="10"/><path d="M2 12h20M4 6.2q8 3.4 16 0M4 17.8q8-3.4 16 0"/>',
  college:
    '<path d="M1 8.7 12 3l11 5.7-11 5.7L1 8.7Zm4 2.2v5.2q7 5.9 14 0v-5.2M22 9.5v7l-1 3h2l-1-3"/>',
  gate: '<path d="M2 21h20M4 21V7h16v14M2 7h20l-2-3H4L2 7Zm6 14v-5a4 4 0 0 1 8 0v5M6.5 9.5h11M2 10v10m20-10v10"/>',
  hall: '<path d="m2 8 10-6 10 6v1H2V8Zm3 3v7m4.6-7v7m4.8-7v7m4.6-7v7M3 19h18M1 22h22"/>',
  orbit:
    '<circle cx="12" cy="12" r="7.7"/><path d="M4 12C-6 23 11 16 16 13c9-5 8-9 2-7M6 3v3M4.5 4.5h3M19 18v4m-2-2h4"/>',
  code: '<rect x="1.5" y="3" width="21" height="18" rx="3"/><path d="M2 7h20M5 5h.1M8 5h.1m.5 6-3 3 3 3m7-6 3 3-3 3M13 10l-2 8"/>',
  system:
    '<rect x="2" y="3" width="20" height="14" rx="2.5"/><path d="M9 21h6M12 17v4"/>',
  light:
    '<circle cx="12" cy="12" r="4.4"/><path d="M12 1v3m0 16v3m11-11h-3M4 12H1m19-8-2 2M6 18l-2 2M4 4l2 2m12 12 2 2"/>',
  dark: '<path d="M20.8 14A9.25 9.25 0 0 1 10 3.2 9.25 9.25 0 1 0 20.8 14Z"/>',
  search: '<circle cx="10" cy="10" r="7.3"/><path d="m15.5 15.5 6 6"/>',
  left: '<path d="m14.5 6-6 6 6 6"/>',
  right: '<path d="m9.5 6 6 6-6 6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  close: '<path d="m5 5 14 14M5 19 19 5"/>',
  time: '<circle cx="12" cy="12" r="9.5"/><path d="M12 6v6l4 2"/>',
  data: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14a8 3 0 0 0 16 0V5M4 12a8 3 0 0 0 16 0"/>',
  graph: '<path d="M3 3v18h18M7 15l4-5 4 2 6-7"/>',
  bell: '<path d="M18 10a6 6 0 0 0-12 0c0 6-3 6-3 8h18c0-2-3-2-3-8M10 21q2 2 4 0M12 2v2"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
};
export const icon = (key) =>
  `<svg aria-hidden="true" class="glyph" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round">${symbols[key]}</svg>`;
const fmt = new Intl.NumberFormat("zh-CN");
const total = sample.views.slice(-24).reduce((a, b) => a + b);
const txt = (
  x,
  y,
  size,
  value,
  weight = 500,
  fill = "#fff",
  anchor = "start",
) =>
  `<text x="${x}" y="${y}" font-size="${size}" fill="${fill}" font-weight="${weight}" text-anchor="${anchor}">${value}</text>`;
const rect = (x, y, w, h, r, fill) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}"/>`;
const coords = (values, x, y, w, h, min = 0, max = Math.max(...values)) =>
  values.map((v, i) => [
    +(x + (i * w) / (values.length - 1)).toFixed(1),
    +(y + h - (h * (v - min)) / (max - min)).toFixed(1),
  ]);
const line = (pts, color, width) =>
  `<polyline points="${pts.join(" ")}" stroke-linejoin="round" stroke-linecap="round" fill="none" stroke="${color}" stroke-width="${width}"/>`;
function bars(values, x, y, w, h, color) {
  const step = w / values.length;
  return values
    .map((v, i) => {
      const height = Math.round((v * h) / Math.max(...values));
      return rect(
        x + i * step,
        y + h - height,
        step * 0.67,
        height,
        Math.min(5, step * 0.28),
        color,
      );
    })
    .join("");
}
const metal = `<linearGradient id="rim" x2=".87" y2="1">
  <stop stop-color="#f7fbff"/><stop offset=".1" stop-color="#616469"/><stop offset=".26" stop-color="#c9cbd1"/><stop offset=".55" stop-color="#505052"/><stop offset=".88" stop-color="#86898f"/><stop offset="1" stop-color="#dee0e1"/></linearGradient>
  <linearGradient id="base-metal"><stop stop-color="#242527"/><stop offset=".012" stop-color="#e3e6ed"/><stop offset=".035" stop-color="#777c86"/><stop offset=".072" stop-color="#dcdee2"/><stop offset=".35" stop-color="#a6a7aa"/><stop offset=".8" stop-color="#747982"/><stop offset=".947" stop-color="#d3d7d9"/><stop offset=".975" stop-color="#63666b"/><stop offset=".989" stop-color="#bfc1cc"/><stop offset="1" stop-color="#191a1c"/></linearGradient>
  <linearGradient id="lip" x2="0" y2="1"><stop stop-color="#c7c9d0"/><stop offset=".22" stop-color="#797b81"/><stop offset="1" stop-color="#16171a"/></linearGradient>
  <linearGradient id="volume" x2="0" y2="1"><stop stop-color="#198eff" stop-opacity=".82"/><stop offset="1" stop-color="#0655d9" stop-opacity="0"/></linearGradient>
  <linearGradient id="trace"><stop stop-color="#367aff"/><stop offset=".57" stop-color="#50ccff"/><stop offset="1" stop-color="#247bff"/></linearGradient>
  <linearGradient id="phonebars" x2="0" y2="1"><stop stop-color="#7ce1ff"/><stop offset="1" stop-color="#0071e3"/></linearGradient>`;
export function heroArt() {
  const pts = previewPoints;
  const muted = "#a5abb6";
  return `<div class="instrument" id="preview-device"><svg class="flagship" viewBox="0 0 920 466" role="img" aria-label="分析界面示例。中文维基百科 2026 年 12 月 11 日浏览量 9,238,123 次，苏州市政府 2025 年报浏览量 19,519,093 次">
 <defs>${metal}</defs>
 ${rect(92, 3, 690, 432, 25, "url(#rim)")}${rect(94, 5, 686, 428, 24, "#333439")}${rect(95, 6, 684, 424, 23, "#050506")}
 ${rect(105, 15, 664, 405, 14, "#101115")}
 <path d="M380 14h114v9q0 8-8 8h-98q-8 0-8-8Z" fill="black"/><circle cx="437" cy="21" r="3" fill="#192331"/>
 <g fill="#eef4ff">${[7, 15, 11, 18].map((v, i) => rect(138 + 5 * i, 61 - v, 3.5, v, 1.75, "#e3f3ff")).join("")}</g>
 ${txt(165, 59, 15, "流量观察", 650)}
 <g class="preview-total">${txt(725, 59, 13, "示例  ·  2026.12.11 UTC", 450, muted, "end")}</g>
 <g class="preview-detail" aria-hidden="true">${txt(725, 59, 13, "示例  ·  2026.12.08 – 11 UTC", 450, muted, "end")}</g>
 <path d="M136 79h598" stroke="#303136"/>
 ${txt(140, 118, 17, "中文维基百科", 550)}
 <g class="preview-total">
 ${txt(366, 170, 16, "日浏览量  ·  PV", 500, muted)}
 </g>
 <g class="preview-detail" aria-hidden="true">
   ${txt(342, 171, 16, "小时浏览量  ·  PV", 500, muted)}
   <text id="preview-time" x="698" y="170" font-size="16" text-anchor="end" fill="#88d6ff"></text>
 </g>
 ${rect(551, 103, 139, 27, 13.5, "#262930")}${txt(620, 121, 12, "Wikimedia 数据", 450, "#d8dee8", "middle")}
 ${[202, 251, 300, 349].map((y) => `<path d="M145 ${y}h553" stroke="#272a31" stroke-dasharray="4 4"/>`).join("")}
 <g class="preview-path">
 <polygon points="${pts.join(" ")} 698,352 145,352" fill="url(#volume)"/>
 ${line(pts, "#098cff29", 9)}${line(pts, "url(#trace)", 3)}
 </g>
 <g class="preview-total">
   <circle cx="${pts.at(-1)[0]}" cy="${pts.at(-1)[1]}" r="10" fill="#078aff4d"/>
   <circle cx="${pts.at(-1)[0]}" cy="${pts.at(-1)[1]}" r="4.5" stroke="#e6f5ff" stroke-width="2" fill="#1ca0ff"/>
 </g>
 <g class="preview-detail" aria-hidden="true">
  <clipPath id="plot-frame"><rect x="136" y="194" width="571" height="168"/></clipPath>
  <g clip-path="url(#plot-frame)"><g id="preview-cursor">
   <path d="M0 -160V160" stroke="#a2d9ff" stroke-opacity=".55" stroke-dasharray="4 4"/>
   <circle r="13" fill="#008bff55"/><circle r="5.5" fill="#209cff" stroke="#fff" stroke-width="2.5"/>
  </g></g>
 </g>
 ${[8, 9, 10, 11].map((v, i) => txt(146 + i * 139, 381, 13, "12 月 " + v + " 日", 450, muted)).join("")}
 <path d="M8 425h858v8q-3 15-40 15H48q-36 0-40-15Z" fill="url(#lip)"/>
 ${rect(8, 424, 858, 10, 2, "url(#base-metal)")}
 <path d="M366 424h142q0 8-11 8H377q-11 0-11-8" fill="#505259"/>
 <path d="M8 424h857" stroke="#edf3ff" opacity=".75"/>
 <g transform="translate(718 104)"><g class="preview-phone">
 ${[64, 94, 127].map((y, i) => rect(-2, y, 4, i ? 23 : 13, 2, "#93969c")).join("")}${rect(171, 102, 4, 36, 2, "#727476")}
 ${rect(0, 0, 173, 352, 33, "url(#rim)")}${rect(2, 2, 169, 348, 32, "#25262a")}${rect(3.5, 3.5, 166, 345, 31, "black")}${rect(8, 8, 157, 336, 27, "#151619")}
 ${rect(59, 15, 56, 15, 8, "#000")}<circle cx="106" cy="22" r="3" fill="#112135"/>
 ${txt(23, 26, 9, "9:41", 600)}${rect(133, 20, 14, 6, 2, "#e4e6e9")}
 ${txt(23, 63, 13, "苏州市政府", 600)}
 ${txt(23, 91, 10, "2025 年度浏览量", 400, muted)}
 ${txt(21, 119, 23, "19,519,093", 650)}
 ${txt(23, 140, 10, "中国政府网站年报", 450, muted)}
 <g class="preview-bars">${bars(sample.suzhou, 22, 164, 134, 92, "url(#phonebars)")}</g>
 ${txt(22, 274, 10, "2017", 450, muted)}${txt(151, 274, 10, "2025", 450, muted, "end")}
 <path d="M22 291h129" stroke="#393a3b"/>
 ${txt(22, 314, 12, "同比", 450, muted)}${txt(151, 314, 13, "−10.4%", 550, "#e1e4ed", "end")}
 ${rect(57, 335, 59, 3, 2, "#eee")}</g></g></svg>
 <span id="preview-amount" aria-hidden="true">${fmt.format(total)}</span>
 <input type="range" id="preview-hour" min="0" max="${lastHour}" value="${lastHour}" aria-label="中文维基百科每小时浏览量示例" aria-valuetext="${readingAt(lastHour).label}"/>
 </div>
 <output class="preview-caption" for="preview-hour" aria-live="off"><span>滑动图表，查看每小时浏览量</span><span id="preview-reading"></span></output>`;
}

export function detailArt(kind) {
  const cyan = "#44bafa";
  let inner;
  if (kind === "ranking") {
    const points = coords(
      sample.ranks.map((v) => -v),
      20,
      41,
      380,
      135,
      -Math.max(...sample.ranks),
    );
    inner =
      line(points, cyan, 4) +
      points
        .map(([x, y], i) =>
          i % 5 === 0 ? `<circle cx="${x}" cy="${y}" r="4" fill="#fff"/>` : "",
        )
        .join("") +
      txt(18, 210, 13, "2026.11.12", 450, "currentColor") +
      txt(
        404,
        210,
        13,
        sample.rankDate.replaceAll("-", "."),
        450,
        "currentColor",
        "end",
      );
  } else if (kind === "bars") {
    inner =
      bars(sample.suzhou, 20, 17, 390, 153, "currentColor") +
      txt(20, 206, 15, "2017", 500, "currentColor") +
      txt(396, 206, 15, "2025", 500, "currentColor", "end");
  } else if (kind === "compare") {
    inner =
      sample.cities
        .map((row, i) =>
          line(
            coords(row, 10, 20, 400, 153, 0, 22000000),
            ["#0071e3", "#db672d", "#8a63c8"][i],
            4,
          ),
        )
        .join("") +
      [2021, 2022, 2023, 2024, 2025]
        .map((year, i) =>
          txt(29 + i * 90, 205, 14, year, 450, "currentColor", "middle"),
        )
        .join("");
  } else {
    inner = Array.from(
      { length: 32 },
      (_, n) =>
        `<path d="M -4 ${130 + n * 3} C 66 ${120 - n * 4}, 108 ${249 - n * 5}, 196 ${100 - n * 1.5} S 318 ${243 - n * 6}, 427 ${60 + n * 4}" fill="none" stroke="currentColor" stroke-width="1.2"/>`,
    ).join("");
  }
  return `<svg viewBox="0 0 420 230" aria-hidden="true">${inner}</svg>`;
}
