// Localize the shared template at build time. Only visible copy and human
// labels are translated. IDs, values, filter keys and raw data stay intact.
import { parseHTML } from "linkedom";
import { readFile, writeFile } from "node:fs/promises";
import labels from "../src/locales/dashboard.en.json" with { type: "json" };
import { showcase } from "../src/showcase/page.js";
import { studyPage } from "../src/dap.js";
import { dashboardPath } from "../src/dashboard-path.js";

const attributes = [
  "title",
  "aria-label",
  "aria-valuetext",
  "label",
  "placeholder",
  "alt",
];

function translate(source) {
  if (!/\p{Script=Han}/u.test(source)) return source;
  const key = source.trim().replace(/\s+/g, " ");
  if (!Object.hasOwn(labels, key))
    throw Error("Missing dashboard translation for " + key);
  return source.replace(source.trim(), () => labels[key]);
}

function translateTree(node) {
  if (node.nodeType === 3) {
    node.nodeValue = translate(node.nodeValue);
    return;
  }
  if (node.nodeType !== 1) return;
  for (const attr of attributes) {
    if (node.hasAttribute(attr))
      node.setAttribute(attr, translate(node.getAttribute(attr)));
  }
  for (const child of node.childNodes) translateTree(child);
}

export function englishDashboard(source) {
  const { document } = parseHTML(source);
  document.documentElement.lang = "en";
  translateTree(document.body);
  const bilingual = [
    "/lab",
    "/challenge",
    "/guide",
    "/quiz",
    "/benchmark",
    "/blind",
  ];
  for (const a of document.querySelectorAll("a[href]")) {
    const path = a.getAttribute("href");
    if (
      path.startsWith("/lookup/") ||
      path.startsWith("/#") ||
      bilingual.includes(path)
    )
      a.setAttribute("href", dashboardPath(path, true));
  }

  // Keep the snapshot-only checker and the existing saved comparison sets
  // accessible without replacing any of the shared dashboard tools.
  const switcher = document.querySelector("#masthead .language");
  switcher.setAttribute("href", "/?lang=zh");
  switcher.setAttribute("lang", "zh-CN");
  switcher.setAttribute("hreflang", "zh-CN");
  switcher.setAttribute("data-language", "zh-CN");
  switcher.textContent = "中文";
  document.querySelector('#global-nav [data-page="annual"]').textContent =
    "Reports";
  for (const a of document.querySelectorAll("footer [data-language]")) {
    const check = a.getAttribute("href") === "/en";
    a.removeAttribute("data-language");
    a.removeAttribute("lang");
    a.setAttribute("href", check ? "/en/check" : "/en/compare");
    a.textContent = check ? "Snapshot checker" : "Saved comparisons";
  }
  const saved = document.createElement("a");
  saved.setAttribute("href", "/en/compare");
  saved.textContent = "Saved comparisons";
  document.querySelector("#compare .examples").append(saved);
  return document.toString();
}

export async function buildDashboards() {
  const template = await readFile(
    new URL("../src/traffic.html", import.meta.url),
    "utf8",
  );
  // Resolve numeric placeholders after translation so data refreshes cannot
  // invalidate the keys for the surrounding prose.
  const page = showcase(template);
  for (const [name, html] of [
    ["traffic", page],
    ["traffic.en", englishDashboard(page)],
  ]) {
    await writeFile(
      new URL("../dist/web/" + name + ".html", import.meta.url),
      studyPage(html),
    );
  }
}
