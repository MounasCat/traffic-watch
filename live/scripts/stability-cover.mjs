// Optional Open Graph art. Rebuild with Node.js, Inkscape, ImageMagick,
// DejaVu Sans and Noto Sans CJK SC, as for the other hosted cards.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import {
  bestPoint,
  defaultHost,
  findSite,
  months,
  score,
  sites,
} from "../src/stability/model.js";

const site = findSite(defaultHost);
assert.match(site.host, /^[a-z0-9.-]+$/);
const primary = score(site, site.primary);
const hindsight = score(site, bestPoint(site));
const count = sites.reduce((sum, s) => sum + score(s, s.primary).count, 0);
assert.deepEqual(
  [sites.length, count, primary.count, primary.hits, hindsight.hits],
  [38, 231, 11, 1, 8],
);

function cover(en) {
  const t = (a, b) => (en ? a : b);
  const ink = "#102b4b",
    faint = "#415f80",
    blue = "#387ac9",
    green = "#00735d",
    rust = "#bb4610";
  const label = (
    x,
    y,
    size,
    text,
    color = ink,
    weight = 400,
    anchor = "start",
  ) =>
    `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" font-weight="${weight}" text-anchor="${anchor}">${text}</text>`;
  const block = (y, series, labelText, color) =>
    `<g transform="translate(85 ${y})">
      <path d="M0 -8h37" stroke="${color}" stroke-width="4" stroke-dasharray="9 5"/>
      ${label(49, 0, 19, labelText, color, 700)}
      ${label(0, 76, 74, series.hits, color, 700)}
      ${label(59, 73, 29, "/ " + series.count + " " + t("months", "个月"), faint, 700)}
    </g>`;
  const level = (n) => Math.round(258 - (n * 258) / 20000);
  const path = (series, color) =>
    `<path d="${series.rows.map((r, i) => `${i ? "V" : "M0 "}${level(r.estimate)}H${i * 50 + 50}`).join("")}" fill="none" stroke="${color}" stroke-width="4" stroke-dasharray="9 5"/>`;
  const bars = primary.rows
    .map((r, i) => {
      const x = 25 + i * 50;
      return (
        (r.actual === null
          ? label(x, 224, 24, "×", faint, 500, "middle")
          : `<rect x="${x - 16}" y="${level(r.actual)}" width="32" height="${258 - level(r.actual)}" rx="5" fill="${blue}"/>`) +
        label(x, 288, 17, months[i].slice(5), faint, 500, "middle")
      );
    })
    .join("");
  const grid = [0, 10000, 20000]
    .map(
      (n) =>
        `<path d="M0 ${level(n)}h650" stroke="#d2dfed" stroke-width="1.5"/>` +
        label(
          -12,
          level(n) + 5,
          16,
          n ? n / 1000 + "k" : "0",
          faint,
          500,
          "end",
        ),
    )
    .join("");
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <rect width="1200" height="630" fill="#f0f5fc"/>
  <g font-family="DejaVu Sans, Noto Sans CJK SC">
   <g transform="translate(58 37) scale(1.08)">
    <rect width="40" height="40" rx="11" fill="#0068db"/>
    <path d="M9.5 23v7m7-16v16m7-21v21m7-12v12" fill="none" stroke="white" stroke-linecap="round" stroke-width="4.5"/>
   </g>
   ${label(114, 69, 28, t("Traffic Watch", "流量观察"), ink, 700)}
   ${label(1142, 67, 22, t("38 sites   /   231 monthly reports", "38 个网站   /   231 份月报"), faint, 700, "end")}
   <text x="54" y="152" font-size="${t(50, 60)}" letter-spacing="-1.8" fill="${ink}" font-weight="700">${t("How long does a traffic estimate last?", "一份流量估值，能用几个月？")}</text>
   <rect x="57" y="186" width="1086" height="352" rx="29" fill="white" stroke="#d8e3f0" stroke-width="2"/>
   ${label(85, 230, 22, t("Error below 1.8×", "误差低于 1.8 倍"), ink, 700)}
   ${block(282, primary, t("Primary estimate", "主估值"), rust)}
   ${block(410, hindsight, t("Best fit in hindsight", "事后最优值"), green)}
   <path d="M367 216v292" stroke="#dae4f1" stroke-width="2"/>
   <g transform="translate(449 223)">
    ${grid}${bars}${path(primary, rust)}${path(hindsight, green)}
    ${label(650, -7, 18, site.host + " · PV", ink, 700, "end")}
   </g>
   ${label(58, 595, 20, t("Nov 2025 – Nov 2026    ×  Missing report", "2025 年 11 月至 2026 年 11 月    ×  缺少月报"), faint, 500)}
   ${label(1142, 596, 24, t("Try your own estimate →", "拖动估值，逐月核对 →"), "#035fbe", 700, "end")}
  </g>
</svg>`;
}

for (const en of [false, true]) {
  const png = execFileSync(
    "inkscape",
    ["--pipe", "--export-type=png", "--export-filename=-"],
    { input: cover(en) },
  );
  const jpg = execFileSync(
    "convert",
    [
      "png:-",
      "-strip",
      "-sampling-factor",
      "4:4:4",
      "-quality",
      "91",
      "jpeg:-",
    ],
    { input: png },
  );
  writeFileSync(
    new URL(`../src/stability${en ? "-en" : ""}.jpg`, import.meta.url),
    jpg,
  );
}
