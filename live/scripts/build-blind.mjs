// Use the same source for the portable HTML file and both hosted languages.
// Externalize the executable script and stylesheet for the Worker's CSP.
import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { parseHTML } from "linkedom";
import catalog from "../src/data/cold-catalog.json" with { type: "json" };

const repo = "https://github.com/MounasCat/traffic-watch";

function page(source, en) {
  const { document: doc } = parseHTML(source);
  const lang = en ? "en" : "zh-CN";
  const other = en ? "zh-CN" : "en";
  const one = (selector) => doc.querySelector(selector);
  doc.documentElement.lang = lang;
  doc.documentElement.setAttribute("data-locale", lang);
  one("meta[http-equiv]").remove();
  one("title").replaceWith(doc.createComment(" metadata "));
  const style = one("style");
  const css =
    style.textContent +
    "\n#shareCase {min-height:41px;padding:8px 14px}" +
    "\n#shareFeedback {overflow-wrap:anywhere}";
  const link = doc.createElement("link");
  link.rel = "stylesheet";
  link.href = "/blind.css";
  style.replaceWith(link);
  const script = one("script:not([type])");
  const js = script.textContent;
  script.textContent = "";
  script.src = "/blind.js";
  const metrics = doc.createElement("script");
  metrics.src = "/blind-metrics.js";
  script.after(metrics);
  one("#archive").textContent = JSON.stringify(catalog).replaceAll(
    "<",
    "\\u003c",
  );

  const home = doc.createElement("a");
  home.href = en ? "/en" : "/?lang=zh";
  home.textContent = en ? "Traffic Watch" : "流量观察";
  one("nav strong").replaceChildren(home);
  const language = doc.createElement("a");
  language.id = "language";
  language.href = en ? "/blind" : "/en/blind";
  language.lang = other;
  language.setAttribute("data-language", other);
  language.textContent = en ? "中文" : "English";
  one("#language").replaceWith(language);
  const github = doc.createElement("a");
  github.href = repo;
  github.id = "repository";
  github.textContent = "GitHub";
  one("nav").append(github);
  one(".eyebrow").textContent = en
    ? "URL-ONLY TEST · NOV 2026"
    : "网址盲测 · 2026 年 11 月";
  one(".intro p.hint").textContent = en
    ? "Try two public cases. Check a saved estimate against your own pageviews in this browser."
    : "看两个公开案例，也能用自己的全站月 PV 在浏览器里核对。";

  const calendar = doc.createElement("a");
  calendar.href = en ? "/en/stability" : "/stability";
  calendar.textContent = en
    ? "Does one estimate work every month? Explore 38 sites →"
    : "同一个估值，能用几个月？逐月核对 38 个站 →";
  one(".intro p.hint").after(calendar);
  const footer = one("footer");
  const share = doc.createElement("p");
  share.id = "attribution";
  share.hidden = true;
  share.textContent = en
    ? "Tagged links can count page opens and the first lookup, example and GitHub click by day, source and language. No domain, file or pageview total is included."
    : "带来源的链接可按日、渠道和语言汇总页面打开、首次查询、案例和仓库点击。不含输入的域名、文件或实测数。";
  footer.append(share);
  const offline = doc.createElement("a");
  offline.id = "offline";
  offline.href = "/traffic-watch-check-v40.html";
  offline.setAttribute("download", "traffic-watch-check-v40.html");
  offline.textContent = en ? "Download offline checker" : "下载离线核对页";
  const tools = one("footer .tools");
  tools.querySelector("a").textContent = en
    ? "Star on GitHub"
    : "在 GitHub 上点 Star";
  const copy = doc.createElement("button");
  copy.id = "shareCase";
  copy.type = "button";
  copy.textContent = en ? "Copy public example link" : "复制公开案例链接";
  const status = doc.createElement("p");
  status.id = "shareFeedback";
  status.setAttribute("role", "status");
  tools.prepend(offline, copy);
  tools.after(status);
  // This page loads first-party assets and can send tagged interactions.
  // Keep the no-network statement specific to the downloadable HTML.
  one("#privacy-zh").textContent =
    "同一主机所有页面，按北京时间核对。主估值与实测的较大值除以较小值，严格低于 1.8 倍才达标。";
  one("#privacy-en").textContent =
    "Use one host, all paths and Shanghai time. Divide the larger value by the smaller. Only the primary estimate counts, strictly below 1.8×.";
  return { html: doc.toString(), css, js };
}

export function portableFile(source) {
  // The browser normalizes line endings before applying inline CSP hashes.
  // Only the two literal blocks run. The JSON script is a data island.
  source = source.replace(/\r\n?/g, "\n");
  for (const tag of ["style", "script"]) {
    const token = "{{" + tag + "Hash}}";
    const parts = source.split("<" + tag + ">");
    if (source.split(token).length !== 2 || parts.length !== 2)
      throw Error("Missing or ambiguous offline block");
    const end = parts[1].indexOf("</" + tag + ">");
    if (end < 0) throw Error("Unterminated inline block");
    const hash = createHash("sha256").update(parts[1].slice(0, end));
    source = source.replace(token, hash.digest("base64"));
  }
  // Keep the download identical to the Python-generated file. A callback
  // avoids replacement-string expansion inside arbitrary JSON text.
  const marker = '<script id="archive" type="application/json">{}</script>';
  if (source.split(marker).length !== 2) throw Error("Missing catalog marker");
  const data = JSON.stringify(catalog).replaceAll("<", "\\u003c");
  return source.replace(marker, () => marker.replace("{}", () => data));
}

export async function buildBlind() {
  const source = await readFile("src/blind/portable.html", "utf8");
  await writeFile("dist/web/portable.html", portableFile(source));
  const zh = page(source, false);
  const en = page(source, true);
  if (zh.js !== en.js || zh.css !== en.css)
    throw Error("The local checker must share one interface");
  await writeFile("dist/web/blind.html", zh.html);
  await writeFile("dist/web/blind.en.html", en.html);
  await writeFile("dist/web/blind.script.txt", zh.js);
  await writeFile("dist/web/blind.style.txt", zh.css);
}
