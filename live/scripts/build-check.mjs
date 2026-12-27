// Package the site-owner check as self-contained local files. Use exactly the same
// models and definitions as the HTTP endpoint. No service worker or localhost.
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { labPage } from "../src/lab/page.js";
import { build } from "esbuild";
import { packIndex } from "./pack-index.mjs";
import { portableFile } from "./build-blind.mjs";

const localSnapshot = {
  name: "offline-snapshot",
  setup(builder) {
    builder.onLoad({ filter: /[\\/]lab[\\/]lookup\.js$/ }, () => ({
      resolveDir: process.cwd(),
      contents: `import {pageviewSnapshot} from "./src/server/estimates.js";
        export async function lookupHosts(hosts) {
          return hosts.map(host=>pageviewSnapshot(new URL("https://"+host+"/")));
        }`,
    }));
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

async function buildPage(name, styles, title, template = name) {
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
  const source =
    typeof template === "function"
      ? template()
      : await read("src/" + template + ".html");
  const html = source
    .replaceAll('href="/en/lab"', 'href="traffic-watch-batch-en.html"')
    .replaceAll('href="/lab"', 'href="traffic-watch-batch.html"')
    // Dashboard requests need a running service. Omit those links entirely.
    .replace(/<a\b[^>]*\bdata-online\b[^>]*>[\s\S]*?<\/a\s*>/g, "")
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
  .replace('href="/?lang=zh"', 'href="' + repo + '/blob/main/README.zh-CN.md"')
  .replace('href="/en/challenge"', 'href="traffic-watch-check-en.html"')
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
const englishCheck = (
  await buildPage(
    "challenge",
    "challenge",
    "Offline self-check · Traffic Watch",
    "challenge.en",
  )
)
  .replace('href="/en"', 'href="traffic-watch-en.html"')
  .replace('href="/en/guide"', 'href="' + repo + '#how-to-read-a-report"')
  .replace('href="/challenge"', 'href="traffic-watch-check.html"')
  .replace(
    /Only the domain is sent\.[\s\S]*?tab\./,
    "Offline mode. Your domain and pageview count stay on this device. External links need a connection.",
  )
  .replace(
    "</aside>",
    () =>
      `<details><summary>MIT software license</summary><p>Third-party data is subject to separate terms. <a href="${repo}/blob/main/docs/data-sources.md">Data sources</a></p><p>${license}</p></details></aside>`,
  );
const icon = (await read("src/brand.svg")).replace(
  "<svg ",
  '<svg width="30" height="30" aria-hidden="true" ',
);
const english = (await buildPage("english", "learn", "Offline Traffic Watch"))
  .replace(/<img src="\/brand.svg"[^>]+>/, () => icon)
  .replace('href="/en"', 'href="traffic-watch-en.html"')
  .replaceAll('href="/en/guide"', 'href="' + repo + '#how-to-read-a-report"')
  .replaceAll('href="/en/challenge"', 'href="traffic-watch-check-en.html"')
  .replaceAll('href="/?lang=zh"', 'href="traffic-watch-check.html"')
  .replace("中文看板", "离线站长实测")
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
    "</main>",
    () =>
      `<details><summary>MIT software license</summary><p>Third-party data is subject to separate terms.</p><p>${license}</p></details></main>`,
  );

async function buildLab(lang) {
  const en = lang === "en";
  const name = en
    ? "Offline owner tools · Traffic Watch"
    : "离线站长工具 · 流量观察";
  const html = await buildPage("lab/client", "lab", name, () =>
    labPage(lang, true),
  );
  const caption = en ? "License and data sources" : "许可与数据来源";
  const note = en
    ? "Third-party data uses separate terms. External links need a connection."
    : "第三方数据遵循原有条款，外部链接需要联网。";
  return html.replace(
    "</main>",
    () =>
      `<details><summary>${caption}</summary><p>${note} <a href="${repo}/blob/main/docs/data-sources.md">${caption}</a></p><p lang="en">${license}</p></details></main>`,
  );
}

await mkdir("../dist", { recursive: true });
for (const [page, html] of [
  ["batch", await buildLab("zh-CN")],
  ["batch-en", await buildLab("en")],
  ["check", challenge],
  ["en", english],
  ["check-en", englishCheck],
  ["check-v40", portableFile(await read("src/blind/portable.html"))],
]) {
  if (
    html.includes("/api/v1/estimates") ||
    /<(?:script|link|img) [^>]*(src|href)=/.test(html) ||
    html.includes('href="/') ||
    html.includes("Only the domain is sent") ||
    html.includes("Only the hostname goes") ||
    html.includes("仅提交公开域名")
  )
    throw new Error(
      "Offline document still contains a network dependency: " + page,
    );
  await writeFile("../dist/traffic-watch-" + page + ".html", html);
}

// Verify the final HTML, including the inline CSP hashes, after bundling.
await import("./check-offline.mjs");
