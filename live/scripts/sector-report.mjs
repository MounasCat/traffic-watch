// Reuse the app controls and frozen data with no runtime network dependencies.
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const load = (path) => readFile(new URL(path, import.meta.url), "utf8");
const output = process.argv[2];
if (!output) throw new Error("Supply an HTML destination");
const template = await load("../src/traffic.html");
const panel = template.match(
  /<section class="domain-study" id="sector-study"[^]*?<\/section>/,
)?.[0];
if (!panel) throw new Error("Missing sector study section");
const result = await build({
  stdin: {
    resolveDir: fileURLToPath(new URL("../src/", import.meta.url)),
    contents:
      'import {setupSectorStudy} from "./sector-study.js";setupSectorStudy(document);',
  },
  bundle: true,
  write: false,
  target: "es2022",
  minify: true,
  charset: "utf8",
});
const code = result.outputFiles[0].text.replaceAll(/<\/script/gi, "<\\/script");
const css = await Promise.all(
  [
    "../src/signal-report.css",
    "../src/sector-study.css",
    "../src/showcase/feedback.css",
  ].map(load),
);
const file =
  `<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>流量观察 · 跨行业评测</title>
<style>` +
  css.join("\n") +
  `</style>
<main>
<header><span>流量观察　/　跨行业评测</span>
<h1>跨行业浏览量估算</h1>
<p>先选一组网站，比较美国联邦网站与同类网站训练出来的模型。下方的法国月报可逐站核对实测值和区间。每次估算都将目标网站排除在训练、选模和校准之外。</p></header>
` +
  panel +
  `
<footer>美国 DAP、法国 ACPM、捷克 TOPlist、CrUX、Common Crawl · 固定快照<br>各来源的时段和上报范围不同。日内样本用于压力测试，不能从中换算月度浏览量。报告可离线查看，打开外部来源需要联网。</footer>
</main>
<script>` +
  code +
  `</script></html>`;
await writeFile(output, file);
