// Optional release art, run from the repository with the quiz-cover toolchain.
// Each miniature is a month of observed daily counts, scaled to its own peak.
// Only the printed totals should be compared across the two different sites.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";

const read = (path) =>
  JSON.parse(readFileSync(new URL(path, import.meta.url), "utf8"));
const catalog = read("../src/data/cold-catalog.json");
const publisher = read("../../data/studies/cold-publisher-01.json").report;
const portal = read("../../data/studies/cold-check-public.json").portal;
const format = (n) => n.toLocaleString("en-US");
const svg = (en) => {
  const t = (english, chinese) => (en ? english : chinese);
  const card = (x, entry, kind, ink, tint) => {
    const { host, daily } = entry;
    const point = catalog.sites[host].estimate;
    const total = entry.pageviews ?? entry.domainPv;
    const series = Object.keys(daily)
      .sort()
      .map((key) => daily[key]);
    assert.equal(series.length, 30);
    assert.equal(
      series.reduce((n, d) => n + d, 0),
      total,
    );
    assert.match(host, /^[a-z0-9.-]+$/);
    const ratio = Math.max(point, total) / Math.min(point, total);
    const label = ratio.toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
    const bars = series
      .map((d, i) => {
        const h = Math.round((d * 74) / Math.max(...series));
        return `<rect x="${i * 6}" y="${74 - h}" width="4.5" height="${h}" rx="2.2"/>`;
      })
      .join("");
    return `<g transform="translate(${x} 210)">
  <rect width="532" height="286" rx="27" fill="#ffffff" stroke="#d6e3f3" stroke-width="2"/>
  <rect x="28" y="28" width="6" height="26" rx="3" fill="${ink}"/>
  <text x="47" y="49" font-size="22" font-weight="700">${kind}</text>
  <text x="504" y="48" text-anchor="end" fill="#486484" font-size="18">${host}</text>
  <g transform="translate(322 80)" fill="${ink}" opacity=".88">${bars}</g>
  <text x="25" y="152" font-size="${ratio > 1000 ? 51 : 73}" letter-spacing="-3" font-weight="700" fill="${ink}">${label}×</text>
  <rect x="26" y="185" width="480" height="76" rx="12" fill="${tint}"/>
  <text x="46" y="213" fill="#46617f" font-size="18">${t("Estimated PV", "估算 PV")}</text>
  <text x="46" y="247" font-size="29" font-weight="700">${format(point)}</text>
  <path d="M240 223h36m-9-9 9 9-9 9" stroke="#7590af" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" fill="none"/>
  <text x="484" y="213" text-anchor="end" fill="#46617f" font-size="18">${t("Reported PV", "公开月报 PV")}</text>
  <text x="484" y="247" text-anchor="end" font-size="29" font-weight="700">${format(total)}</text>
</g>`;
  };
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <rect width="1200" height="630" fill="#f1f6fd"/>
  <g font-family="DejaVu Sans, Noto Sans CJK SC" fill="#102d50">
   <g transform="translate(58 43) scale(1.15)">
    <rect width="40" height="40" rx="11" fill="#0068db"/>
    <path d="M9.5 23v7m7-16v16m7-21v21m7-12v12" fill="none" stroke="white" stroke-linecap="round" stroke-width="4.5"/>
   </g>
   <text x="118" y="76" font-size="29" font-weight="700" letter-spacing="-1">${t("Traffic Watch", "流量观察")}</text>
   <text x="1143" y="74" text-anchor="end" font-size="22" font-weight="700" fill="#446181">${t("URL-ONLY TEST    /    NOV 2026", "只看网址   /   2026 年 11 月")}</text>
   <text x="54" y="167" font-size="${t(57, 61)}" letter-spacing="-2" font-weight="700">${t("One model. How close did it get?", "同一套算法，月浏览量能估多准？")}</text>
   ${card(57, publisher, t("Publisher", "个人站"), "#06765d", "#ebf8f5")}
   ${card(611, portal, t("Software site", "下载站"), "#b6471a", "#fff3ed")}
   <text x="58" y="550" font-size="22" font-weight="700">${t("Monthly error factor · two public examples", "月浏览量误差倍数 · 两个公开案例")}</text>
   <text x="58" y="583" fill="#486484" font-size="18">${t("Each daily chart uses its own peak. Time zones unconfirmed.", "每日柱图各按本站峰值缩放。两站统计时区未核实。")}</text>
   <rect x="775" y="525" width="368" height="68" rx="17" fill="#0566d9"/>
   <text x="959" y="568" text-anchor="middle" font-size="24" font-weight="700" fill="white">${t("Check your own site", "核对你的网站")}  →</text>
  </g>
</svg>`;
};

for (const en of [false, true]) {
  const png = execFileSync(
    "inkscape",
    ["--pipe", "--export-type=png", "--export-filename=-"],
    { input: svg(en) },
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
    new URL(`../src/blind${en ? "-en" : ""}.jpg`, import.meta.url),
    jpg,
  );
}
