// Optional artwork build. Run with Node, Inkscape, ImageMagick and Noto Sans CJK.
// It uses the same icons and URL counts as the first round and includes no scores.
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { shapes, rounds } from "../src/quiz/page.js";

for (const en of [false, true]) {
  const t = (a, b) => (en ? a : b);
  const tile = ([, count, , eng, zh, art], i) => {
    const x = i ? 611 : 62,
      ink = i ? "#693ac8" : "#0365cf",
      tint = i ? "#f1eaff" : "#e5f1ff";
    return `<g transform="translate(${x} 215)">
 <rect width="527" height="262" rx="32" fill="#ffffff"/>
 <g transform="translate(32 27)">
 <rect width="68" height="68" rx="19" fill="${tint}"/>
 <g transform="translate(9 9)scale(.78)" stroke="${ink}" fill="none" stroke-linecap="round" stroke-width="4" stroke-linejoin="round">${shapes[art]}</g>
 </g>
 <text x="122" y="73" font-size="32">${t(eng, zh)}</text>
 <text x="36" y="213" fill="${ink}" font-size="106">${count} <tspan font-size="38">${t("URLs", "个网址")}</tspan></text>
 </g>`;
  };
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
 <rect width="1200" height="630" fill="#f1f4fa"/>
 <g font-family="DejaVu Sans, Noto Sans CJK SC" font-weight="bold" fill="#141827">
 <g transform="translate(62 40)"><rect width="45" height="45" fill="#0068db" rx="13"/>
 <path d="M11 26v8m8-18v18m8-24v24m8-14v14" stroke="white" stroke-linecap="round" stroke-width="5"/></g>
 <text x="126" y="74" font-size="30">${t("Traffic Watch", "流量观察")}</text>
 <text x="1138" y="73" text-anchor="end" font-size="25" fill="#525a6b">${t("NOV 2026   /   3 ROUNDS", "2026 年 11 月   /   共三题")}</text>
 <text x="62" y="167" font-size="${en ? 56 : 66}" letter-spacing="${en ? -2 : 0}">${t("Which site got more pageviews?", "哪个网站的月浏览量更高？")}</text>
 ${rounds[0].sites.map(tile).join("")}
 <text x="62" y="561" font-size="${en ? 27 : 31}" fill="#4e586b" font-weight="normal">${t("Pick a site to see the real pageview counts.", "选一个网站，揭晓两站的真实浏览量。")}</text>
 <rect x="842" y="511" width="296" height="82" rx="41" fill="#0068db"/>
 <text x="990" y="563" text-anchor="middle" font-size="29" fill="white">${t("Take the quiz", "开始挑战")}  →</text>
 </g></svg>`;
  const png = execFileSync(
    "inkscape",
    ["--pipe", "--export-type=png", "--export-filename=-"],
    { input: svg },
  );
  const jpg = execFileSync(
    "convert",
    [
      "png:-",
      "-strip",
      "-sampling-factor",
      "4:4:4",
      "-quality",
      "90",
      "jpeg:-",
    ],
    { input: png },
  );
  writeFileSync(
    new URL(`../src/quiz${en ? "-en" : ""}.jpg`, import.meta.url),
    jpg,
  );
}
