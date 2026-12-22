// Package the site-owner check as self-contained local files. Use exactly the same
// models and definitions as the HTTP endpoint. No service worker or localhost.
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { build } from "esbuild";
import { packIndex } from "./pack-index.mjs";

const localSnapshot = {
  name: "offline-snapshot",
  setup(builder) {
    builder.onLoad({ filter: /[\\/]challenge-fetch\.js$/ }, () => ({
      resolveDir: process.cwd(),
      contents: `import {pageviewSnapshot} from "./src/server/estimates.js";
        export async function fetchSnapshot(host) {
          return pageviewSnapshot(new URL("https://"+host+"/"));
        }`,
    }));
  },
};

const read = (path) =>
  readFile(path, "utf8").then((s) => s.replaceAll("\r\n", "\n"));

async function buildPage(name, styles, title) {
  const bundle = await build({
    entryPoints: ["src/" + name + ".js"],
    bundle: true,
    plugins: [packIndex(), localSnapshot],
    write: false,
    format: "iife",
    platform: "browser",
    target: "es2022",
    charset: "utf8",
    minify: true,
    supported: { "inline-script": false },
  });
  const js = bundle.outputFiles[0].text;
  const theme = await read("src/theme-init.js.txt");
  const css =
    (await read("src/style.css")) +
    "\n" +
    (await read("src/" + styles + ".css"));
  // Hash inline content as the HTML parser sees it. Block all outbound fetches,
  // form submissions and embedded resources, even if the page is hosted later.
  const hash = (s) =>
    "'sha256-" + createHash("sha256").update(s).digest("base64") + "'";
  const policy =
    "default-src 'none'; base-uri 'none'; form-action 'none'; connect-src 'none'; style-src " +
    hash(css) +
    "; script-src " +
    hash(theme) +
    " " +
    hash(js);
  const html = (await read("src/" + name + ".html"))
    .replace(
      /<!-- metadata -->[\s\S]*?<\/head>/,
      () => `
<meta http-equiv="Content-Security-Policy" content="${policy}" />
<meta name="referrer" content="no-referrer" />
<title>${title}</title>
<style>${css}</style>
<script>${theme}</script></head>`,
    )
    .replace("</body>", () => `<script>${js}</script></body>`);
  return html;
}

const repo = "https://github.com/MounasCat/traffic-watch";
const license = (await read("../LICENSE"))
  .replaceAll("&", "&amp;")
  .replaceAll("<", "&lt;");
const challenge = (
  await buildPage("challenge", "challenge", "离线站长实测 · 流量观察")
)
  .replace('href="/"', 'href="' + repo + '"')
  .replace('href="/#models"', 'href="' + repo + '/blob/main/docs/studies.md"')
  .replace(">站长实测<", ">站长实测 · 离线版<")
  .replace(
    "仅提交公开域名。后台 PV 只在本页计算，不上传、不保存。",
    "离线计算，域名和后台 PV 均不上传。外部链接需要联网。",
  )
  .replace(
    "</aside>",
    () => `<details><summary>许可与数据来源</summary>
<p>代码采用 MIT 许可。随附的第三方数据按各自条款使用。<a href="${repo}/blob/main/docs/data-sources.md">查看来源与许可说明</a></p>
<p lang="en">${license}</p></details></aside>`,
  );
const icon = (await read("src/brand.svg")).replace(
  "<svg ",
  '<svg width="30" height="30" aria-hidden="true" ',
);
const english = (await buildPage("english", "learn", "Offline Traffic Watch"))
  .replace(/<img src="\/brand.svg"[^>]+>/, () => icon)
  .replace('href="/en"', 'href="' + repo + '/blob/main/README.en.md"')
  .replace('href="/"', 'href="traffic-watch-check.html"')
  .replace(
    /<p class="hint">[\s\S]*?<\/p>/,
    '<p class="hint">Offline snapshot. This check runs entirely in your browser. Only external links need a connection.</p>',
  )
  .replace(
    /<noscript[\s\S]*?<\/noscript\s*>/,
    "<noscript>Enable JavaScript to check a domain.</noscript>",
  )
  .replace(
    'href="/api/v1/openapi.json"',
    'href="' + repo + '/blob/main/live/src/server/openapi.json"',
  )
  .replace(
    'href="/guide" lang="zh-CN">中文查询指南',
    'href="traffic-watch-check.html" lang="zh-CN">站长实测',
  )
  .replace(
    "</main>",
    () =>
      `<details><summary>MIT software license</summary><p>Third-party data is subject to separate terms.</p><p>${license}</p></details></main>`,
  );

await mkdir("../dist", { recursive: true });
for (const [page, html] of [
  ["check", challenge],
  ["en", english],
]) {
  if (
    html.includes("/api/v1/estimates") ||
    /<(?:script|link|img) [^>]*(src|href)=/.test(html) ||
    html.includes('href="/') ||
    html.includes("Only the hostname goes") ||
    html.includes("仅提交公开域名")
  )
    throw new Error(
      "Offline document still contains a network dependency: " + page,
    );
  await writeFile("../dist/traffic-watch-" + page + ".html", html);
}
