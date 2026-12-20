// Generate a standalone, offline version of the same study used by the app.
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const load = (path) => readFile(new URL(path, import.meta.url), "utf8");
const output = process.argv[2];
if (!output) throw new Error("Supply a destination .html path");
const annual = JSON.parse(await load("../../data/china/reports.json"));
const urls = Object.fromEntries(
  annual
    .filter((r) => r.year === 2025 && r.url.startsWith("https://"))
    .map((r) => [r.host, r.url]),
);
const markup = await load("../src/traffic.html");
const section = markup.match(
  /<section class="domain-study" id="signals"[^]*?<\/section>/,
)?.[0];
if (!section) throw new Error("Missing signal study section");
const client = await build({
  stdin: {
    contents:
      'import { setupSignals } from "./signal-study.js"; setupSignals(document,' +
      JSON.stringify(urls) +
      ");",
    resolveDir: fileURLToPath(new URL("../src/", import.meta.url)),
  },
  bundle: true,
  write: false,
  target: "es2022",
  minify: true,
  charset: "utf8",
});
const code = client.outputFiles[0].text.replaceAll(/<\/script/gi, "<\\/script");
const data = JSON.parse(await load("../src/data/signal-temporal.json"));
const years = Object.entries(data).map(([year, row]) => {
  const bars = ["base", "prior", "lastPV"].map((key, i) => {
    const value = row.methods[key].median;
    return (
      '<div class="bar"><span>' +
      ["仅网站属性", "加上年发文", "沿用上年 PV"][i] +
      '</span><i style="width:' +
      (100 * value) / 3 +
      '%"></i><b>' +
      value.toFixed(3) +
      "×</b></div>"
    );
  });
  return (
    "<article><h3>" +
    year +
    " 年 <small>" +
    row.n +
    " 站</small></h3>" +
    bars.join("") +
    "</article>"
  );
});
const css = await Promise.all(
  [
    "../src/signal-report.css",
    "../src/signal-study.css",
    "../src/showcase/feedback.css",
  ].map(load),
);
await writeFile(
  output,
  `<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>流量观察 · 网站浏览量估算实验</title>
<style>` +
    css.join("\n") +
    `</style>
<main>
<header><span>流量观察　/　模型评测</span>
<h1>发文量能帮我们估算浏览量吗？</h1>
<p>对比中国政务网站连续两年的年报。只用往年、其他省份的样本训练，逐年检验。加入上年发文量后，三年的中位误差都有下降。能查到上年真实 PV 时，直接沿用它更准。</p></header>
<div class="years">` +
    years.join("") +
    `</div>
<p class="dim intro">图中为中位误差倍数，越接近 1 越好。共 805 对相邻年度记录，同一站点可以跨年出现。上年发文量与上年 PV 分开比较。</p>
` +
    section +
    `
<footer>流量观察 · 离线实验报告　/　中国政务网站年报、美国 DAP、Tranco、CrUX、Majestic、Common Crawl、GSA、Wikidata 和 Wikimedia Clickstream。站点数据取自固定快照，打开原始来源需要联网。美国样本的词条点击与本站浏览量分别统计。不同实验的年份、特征和训练范围各有不同。</footer>
</main>
<script>` +
    code +
    `</script></html>`,
);
