import assert from "node:assert/strict";
import { setImmediate } from "node:timers/promises";
import { test } from "node:test";
import { parseHTML } from "linkedom";
import worker from "../dist/server/index.js";
import { setupEnglish } from "../src/english.js";
import { pageviewSnapshot } from "../src/server/estimates.js";
import { annualRows } from "../src/cn-reports.js";

const origin = "https://metrics.example.org:8443";
// Presentation routes never need live provider data. Only the normal page
// counter should write to D1 when these documents are served.
function get(path, method = "GET") {
  const DB = { prepare: () => ({ bind: () => ({ run: async () => ({}) }) }) };
  return worker.fetch(
    new Request(origin + path, {
      method,
      headers: { "x-forwarded-host": "other.invalid" },
    }),
    { DB },
    { waitUntil() {} },
  );
}
const page = async (path) => parseHTML(await (await get(path)).text());

test("all and only the public documents appear in an origin-relative sitemap", async () => {
  const robots = await (await get("/robots.txt")).text();
  assert.match(robots, /Disallow: \/api\//);
  assert.ok(robots.includes("Sitemap: " + origin + "/sitemap.xml"));
  const sitemap = await get("/sitemap.xml");
  assert.match(sitemap.headers.get("content-type"), /application\/xml/);
  const urls = [...(await sitemap.text()).matchAll(/<loc>(.*?)<\/loc>/g)].map(
    (m) => m[1],
  );
  assert.deepEqual(
    urls,
    [
      "/",
      "/challenge",
      "/guide",
      "/lab",
      "/blind",
      "/stability",
      "/benchmark",
      "/quiz",
      "/en",
      "/en/check",
      "/en/compare",
      "/en/challenge",
      "/en/lab",
      "/en/blind",
      "/en/stability",
      "/en/benchmark",
      "/en/quiz",
      "/en/guide",
    ].map((path) => origin + path),
  );
  const titles = new Set();
  for (const url of urls) {
    const path = new URL(url).pathname;
    const { document: doc } = await page(path + "?utm_source=newsletter");
    const one = (selector) => {
      assert.equal(
        doc.querySelectorAll(selector).length,
        1,
        path + " " + selector,
      );
      return doc.querySelector(selector);
    };
    titles.add(one("title").textContent);
    const meta = one('meta[name="description"]').content;
    assert.ok(meta.length > 20);
    assert.equal(one('link[rel="canonical"]').href, url);
    assert.equal(
      one('meta[property="og:image"]').content,
      origin +
        (path.endsWith("/blind")
          ? "/blind"
          : path.endsWith("/stability")
            ? "/stability"
            : path.endsWith("/quiz")
              ? "/quiz"
              : "/social") +
        (path.startsWith("/en") ? "-en.jpg" : ".jpg"),
    );
    const supplemental = path === "/en/check" || path === "/en/compare";
    const zh = supplemental ? "/" : path.replace(/^\/en/, "") || "/";
    const en = supplemental ? path : zh === "/" ? "/en" : "/en" + zh;
    if (supplemental)
      assert.equal(doc.querySelector('link[hreflang="zh-CN"]'), null);
    for (const [locale, target] of Object.entries({
      ...(supplemental ? {} : { "zh-CN": zh }),
      en,
      "x-default": en,
    }))
      assert.equal(
        one(`link[rel="alternate"][hreflang="${locale}"]`).href,
        origin + target,
      );
    const lang = path === en ? "en" : "zh-CN";
    assert.equal(doc.documentElement.lang, lang);
    assert.equal(
      new URL(
        one(
          lang === "en"
            ? 'header a[data-language="zh-CN"]'
            : 'header a[data-language="en"]',
        ).href,
        origin,
      ).pathname,
      lang === "en" ? zh : en,
    );
    const schema = JSON.parse(
      one('script[type="application/ld+json"]').textContent,
    );
    assert.equal(schema.url, url);
    assert.equal(schema.inLanguage, lang);
    assert.equal(
      schema["@type"],
      path.endsWith("/guide") ? "Article" : "WebApplication",
    );
    assert.equal(schema.description, meta);
    assert.doesNotMatch(
      doc.head.innerHTML,
      /other\.invalid|newsletter|<!-- metadata -->/,
    );
    assert.equal(doc.querySelector('meta[name="robots"]'), null);
    const resources = [
      ...doc.querySelectorAll('script[src], link[rel="stylesheet"]'),
    ];
    for (const asset of resources) {
      const ref = asset.getAttribute("src") ?? asset.getAttribute("href");
      const reply = await get(ref, "HEAD");
      assert.equal(reply.status, 200, ref);
      assert.equal(await reply.text(), "");
    }
  }
  assert.equal(titles.size, urls.length);
});

test("submitted hosts and parameters cannot enter a preview or crawler index", async () => {
  for (const path of [
    "/lookup/private.example.org/?token=xyz",
    "/?url=private.example.org",
    "/en/lookup/private.example.org?token=xyz",
    "/en?url=private.example.org",
    "/en/dashboard",
  ]) {
    const { document: doc } = await page(path);
    assert.equal(
      doc.querySelector('meta[name="robots"]').content,
      "noindex,follow",
    );
    assert.doesNotMatch(doc.head.innerHTML, /private\.example|token|xyz/);
    assert.equal(
      doc.querySelector('link[rel="canonical"]').href,
      origin + (path.startsWith("/en") ? "/en" : "/"),
    );
  }
  for (const path of [
    "/blind.jpg",
    "/blind-en.jpg",
    "/stability.jpg",
    "/stability-en.jpg",
    "/social.jpg",
    "/social-en.jpg",
    "/en/guide",
    "/en/dashboard",
    "/en/check",
    "/en/compare",
    "/en/lab",
    "/lab",
    "/en/challenge",
    "/robots.txt",
    "/brand.svg",
    "/guide",
    "/challenge",
    "/en",
    "/sitemap.xml",
  ]) {
    const head = await get(path, "HEAD");
    assert.equal(head.status, 200);
    assert.equal(await head.text(), "");
    assert.equal((await get(path, "POST")).status, 404);
  }
  const img = await get("/social.jpg");
  assert.equal(img.headers.get("content-type"), "image/jpeg");
  assert.deepEqual(
    [...new Uint8Array(await img.arrayBuffer()).slice(0, 3)],
    [255, 216, 255],
  );
});

test("guide figures agree with the live snapshot and annual tables", async () => {
  const { document } = await page("/guide");
  const en = (await page("/en/guide")).document;
  const checker = (await page("/en/check")).document;
  const nasa = pageviewSnapshot(new URL("https://www.nasa.gov"));
  for (const doc of [en, checker])
    assert.ok(
      doc.body.textContent.includes(
        nasa.observation.value.toLocaleString("en-US"),
      ),
    );
  const row = annualRows("www.suzhou.gov.cn").find((r) => r[0] === 2025);
  const snapshot = pageviewSnapshot(new URL("https://blog.diqigan.cn"));
  const [{ value, low, high }] = snapshot.estimates;
  for (const n of [
    row[1],
    row[2],
    value,
    low,
    high,
    pageviewSnapshot(new URL("https://pengs.top")).observation.value,
  ])
    assert.ok(
      [document, en].every((doc) =>
        doc.body.textContent.includes(n.toLocaleString("en-US")),
      ),
      String(n),
    );
});

test("English checks show public records, separate estimates and no-data outcomes", async () => {
  const { document: doc, window } = await page("/en/check");
  let calls = 0;
  setupEnglish(doc, async (host) => {
    calls++;
    return pageviewSnapshot(new URL("https://" + host));
  });
  const get = (id) => doc.getElementById(id);
  const query = async (host) => {
    get("domain").value = host;
    get("lookup").dispatchEvent(
      new window.Event("submit", { cancelable: true }),
    );
    await setImmediate();
  };
  await query("https://user:pass@example.com/");
  assert.equal(calls, 0);
  await query("pengs.top");
  assert.match(get("reports").textContent, /Observed pageviews2,301 PV/);
  assert.match(get("reports").textContent, /www.pengs.top/);
  await query("blog.diqigan.cn");
  assert.match(get("reports").textContent, /Estimated pageviews3,269 PV/);
  assert.match(get("reports").textContent, /524 – 11,862/);
  assert.equal(get("live-reports").hidden, false);
  assert.equal(
    get("live-reports").href,
    "/en/dashboard#domain=blog.diqigan.cn",
  );
  assert.equal(get("verify").hidden, false);
  assert.equal(
    get("verify").getAttribute("href"),
    "/en/challenge#domain=blog.diqigan.cn",
  );
  get("domain").dispatchEvent(new window.Event("input"));
  assert.equal(get("verify").hidden, true);
  assert.equal(get("live-reports").hidden, true);
  assert.equal(get("live-reports").href, "/en/dashboard");
  assert.equal(get("verify").getAttribute("href"), "/en/challenge");
  await query("v2ex.com");
  assert.equal(get("reports").children.length, 2);
  assert.match(get("reports").textContent, /Rolling 30 days/);
  await query("not-in-snapshot.example.org");
  assert.equal(get("reports").children.length, 0);
  assert.match(get("notice").textContent, /outside/);
  assert.equal(
    get("live-reports").href,
    "/en/dashboard#domain=not-in-snapshot.example.org",
  );
});

test("owner tools use same-origin lookups, reject native form posts and have bilingual navigation", async () => {
  for (const path of [
    "/",
    "/challenge",
    "/guide",
    "/en",
    "/en/dashboard",
    "/en/guide",
    "/en/challenge",
  ]) {
    const { document } = await page(path);
    const tools = path.startsWith("/en") ? "/en/lab" : "/lab";
    assert.ok(document.querySelector('a[href="' + tools + '"]'), path);
  }
  for (const path of ["/lab", "/en/lab"]) {
    const reply = await get(path);
    const csp = reply.headers.get("content-security-policy");
    assert.match(csp, /form-action 'none'/);
    assert.match(csp, /connect-src 'self';/);
    const { document } = parseHTML(await reply.text());
    assert.equal(document.querySelectorAll("form [name]").length, 0);
    assert.equal(document.querySelectorAll("form textarea").length, 2);
  }
});

test("the public service summary advertises docs without reflecting arbitrary input", async () => {
  const result = await get("/llms.txt?url=private.invalid");
  const info = await result.text();
  assert.equal(result.status, 200);
  assert.match(result.headers.get("content-type"), /^text\/plain/);
  assert.ok(info.includes(origin + "/api/v1/openapi.json"));
  assert.ok(info.includes(origin + "/en/quiz"));
  assert.ok(info.includes(origin + "/quiz"));
  assert.doesNotMatch(info, /other\.invalid|private\.invalid/);
  assert.equal(await (await get("/llms.txt", "HEAD")).text(), "");
});
