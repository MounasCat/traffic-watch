import test from "node:test";
import assert from "node:assert/strict";
import { setImmediate } from "node:timers/promises";
import { parseHTML } from "linkedom";
import { asset, dashboard, origin } from "./fixtures/shared-dashboard.mjs";
import { dashboardPath } from "../src/dashboard-path.js";
import { draftDomain, otherLanguagePath } from "../src/dashboard-links.js";
import { englishDashboard } from "../scripts/dashboard-pages.mjs";
import { annualIndex, annualReport } from "../src/cn-reports.js";
import { campusReport } from "../src/campus.js";
import { dapReports } from "../src/dap.js";
import { selectReports } from "../src/report-order.js";
import { trafficTarget } from "../src/traffic.js";
import { wikiMonth } from "../src/wiki-month.js";
import sample from "../src/showcase/sample.json" with { type: "json" };

const documents = ["/", "/en", "/en/dashboard", "/en/lookup/www.nasa.gov"];
const fields = (doc, selector, keys) =>
  [...doc.querySelectorAll(selector)].map((node) => [
    node.localName,
    ...keys.map((key) => node.getAttribute(key)),
  ]);

test("the same controls, routes, site examples and artwork ship in both languages", async () => {
  const [zh, ...en] = await Promise.all(
    documents.map(async (path) => parseHTML(await asset(path)).document),
  );
  const groups = [
    ["script[src],link[rel=stylesheet]", ["src", "href"]],
    ["[id]", ["id", "class", "type", "hidden"]],
    [
      "form,button,select,input,option",
      [
        "id",
        "type",
        "name",
        "value",
        "data-compare",
        "data-source",
        "data-filter",
        "data-theme-choice",
      ],
    ],
    [
      "[data-page],[data-view],[data-category]",
      ["data-page", "data-view", "data-category"],
    ],
    [
      "svg,svg *",
      [
        "viewBox",
        "class",
        "d",
        "points",
        "cx",
        "cy",
        "x",
        "y",
        "fill",
        "stroke",
        "transform",
      ],
    ],
  ];
  for (const doc of en) {
    assert.equal(doc.documentElement.lang, "en");
    for (const [selector, attrs] of groups)
      assert.deepEqual(
        fields(doc, selector, attrs),
        fields(zh, selector, attrs),
        selector,
      );
    assert.equal(doc.querySelector("#masthead .language").textContent, "中文");
    assert.equal(doc.querySelector("#title").textContent, "Website traffic");
    assert.doesNotMatch(
      doc.body.textContent.replace("中文", ""),
      /\p{Script=Han}|\{\{/u,
    );
    for (const attr of [
      "aria-label",
      "aria-valuetext",
      "title",
      "placeholder",
      "label",
      "alt",
    ])
      for (const el of doc.querySelectorAll("[" + attr + "]"))
        assert.doesNotMatch(el.getAttribute(attr), /\p{Script=Han}/u, attr);
    for (const a of zh.querySelectorAll('a[href^="/"]:not([data-language])')) {
      const translated = dashboardPath(a.getAttribute("href"), true);
      assert.ok(
        [...doc.querySelectorAll("a[href]")].some(
          (link) => link.getAttribute("href") === translated,
        ),
        translated,
      );
    }
    for (const href of ["/en/check", "/en/compare"])
      assert.ok(doc.querySelector('a[href="' + href + '"]'));
    assert.equal(
      doc.querySelector('link[rel="canonical"]').href,
      origin + "/en",
    );
  }
  assert.equal(zh.querySelector("#title").textContent, "网站流量分析");
  assert.equal(zh.querySelectorAll("[data-view]").length, 7);
  assert.throws(
    () => englishDashboard("<html><body>测试缺少译文</body></html>"),
    /Missing dashboard translation/,
  );
});

test("switching languages carries only validated public dashboard state", () => {
  for (const [from, expected] of [
    ["/", "/en"],
    ["/en/dashboard", "/?lang=zh"],
    ["/en#models", "/#models"],
    ["/?lang=zh#annual", "/en#annual"],
    ["/en/lookup/www.nasa.gov", "/lookup/www.nasa.gov"],
    ["/lookup/www.nasa.gov?token=private", "/en/lookup/www.nasa.gov"],
    ["/en#domain=EXAMPLE.org", "/#domain=example.org"],
    [
      "/en#site=https%3A%2F%2Fen.wikipedia.org%2Fwiki%2FVenus%3Fprivate%3D1",
      "/#site=https%3A%2F%2Fen.wikipedia.org%2Fwiki%2FVenus",
    ],
    [
      "/#compare?site=www.nasa.gov&site=www.usgs.gov&metric=rolling&date=2026-12-10&token=private",
      "/en#compare?site=www.nasa.gov&site=www.usgs.gov&metric=rolling&date=2026-12-10",
    ],
    ["/en#compare?site=localhost&site=www.nasa.gov", "/#compare"],
    ["/en?url=https://user:pass@example.com", "/?lang=zh"],
    ["/en#site=http://localhost", "/?lang=zh"],
    ["/en#unknown=private", "/?lang=zh"],
  ])
    assert.equal(otherLanguagePath(new URL(from, origin)), expected, from);
  assert.equal(draftDomain(new URL("/en#domain=localhost", origin)), "");
});

// Use the same archived rows as the service. Nothing in these tests needs
// access to real analytics accounts, DNS or an external API.
function respond(path, input) {
  if (path === "/api/annual")
    return annualIndex().filter((row) => row.host === "www.suzhou.gov.cn");
  if (path === "/api/updates/status") return { annual: {} };
  assert.equal(path, "/api/traffic");
  let url;
  try {
    url = trafficTarget(input.url);
  } catch (error) {
    return Response.json({ error: error.message }, { status: 400 });
  }
  const reports =
    input.scope === "references"
      ? []
      : [
          ...dapReports(url),
          annualReport(url),
          campusReport(url),
          wikiMonth(url, Date.parse("2026-12-22")),
        ].filter(Boolean);
  return selectReports(
    {
      targetUrl: url.href,
      url: url.href,
      status: "unconnected",
      sources: reports.map(({ source }) => ({ source, status: "ready" })),
    },
    reports,
  );
}
const submit = async ({ get, fire }, site) => {
  get("traffic-url").value = site;
  assert.ok(fire(get("traffic-form"), "submit").defaultPrevented);
  await setImmediate();
};
const switcher = (doc) => doc.querySelector("#masthead [data-language]");

test("the English bundle runs the original mobile menu, sample plot, filters and all views", async () => {
  const {
    document: doc,
    get,
    fire,
    location,
    calls,
  } = await dashboard("/en", respond, true);
  assert.equal(calls.length, 0);
  get("menu-toggle").click();
  assert.equal(
    get("menu-toggle").getAttribute("aria-label"),
    "Close navigation",
  );
  get("menu-toggle").click();
  assert.equal(
    get("menu-toggle").getAttribute("aria-label"),
    "Open navigation",
  );
  const slider = get("preview-hour");
  const description = slider.getAttribute("aria-valuetext");
  fire(slider, "focus");
  assert.equal(slider.getAttribute("aria-valuetext"), description);
  slider.value = "0";
  fire(slider, "input");
  assert.equal(
    get("preview-reading").textContent,
    "Dec 8, 00:00 UTC · " + sample.views[0].toLocaleString("en-US") + " PV",
  );
  fire(slider, "blur");
  assert.equal(
    get("preview-amount").textContent,
    sample.views
      .slice(-24)
      .reduce((a, b) => a + b)
      .toLocaleString("en-US"),
  );
  for (const filter of doc.querySelectorAll("[data-filter]")) {
    filter.click();
    const visible = [...doc.querySelectorAll(".product:not([hidden])")];
    assert.ok(visible.length);
    if (filter.dataset.filter !== "全部")
      assert.ok(
        visible.every((el) => el.dataset.category === filter.dataset.filter),
      );
  }
  doc.querySelector('[data-theme-choice="dark"]').click();
  assert.equal(doc.documentElement.dataset.palette, "dark");
  for (const view of [
    "annual",
    "compare",
    "watch",
    "models",
    "catalog",
    "how",
    "overview",
  ]) {
    assert.ok(
      fire(doc.querySelector('a[href="#' + view + '"]'), "click")
        .defaultPrevented,
    );
    await setImmediate();
    assert.equal(location.pathname, "/en");
    assert.equal(doc.querySelector("[data-view]:not([hidden])").id, view);
    assert.equal(
      switcher(doc).getAttribute("href"),
      view === "overview" ? "/?lang=zh" : "/#" + view,
    );
    if (view === "annual") {
      assert.ok(get("cn-list").textContent.includes("19,519,093"));
      assert.equal(
        get("cn-list").querySelector("a").href,
        "/en/lookup/www.suzhou.gov.cn",
      );
      get("cn-university").click();
      get("cn-search").value = "Soochow";
      fire(get("cn-search"), "input");
      assert.match(get("cn-list").textContent, /Soochow University/);
      assert.doesNotMatch(get("cn-list").textContent, /\p{Script=Han}/u);
    }
  }
  assert.ok(get("source-catalog").childElementCount > 20);
  assert.doesNotMatch(get("source-catalog").textContent, /\p{Script=Han}/u);
  assert.doesNotMatch(
    get("wiki-split-note").textContent,
    /\p{Script=Han}|\{\d\}/u,
  );
  assert.match(get("wiki-split-note").textContent, /Training/);
});

test("a draft stays local, and the same public facts, source selection and saved data work in English", async () => {
  const app = await dashboard("/en/dashboard#domain=WWW.NASA.GOV", respond);
  const { document: doc, get, fire, location, calls, clipboard } = app;
  assert.equal(calls.length, 0);
  assert.equal(get("traffic-url").value, "www.nasa.gov");
  await submit(app, "www.nasa.gov");
  assert.equal(get("message").textContent, "Lookup complete.");
  assert.equal(location.pathname, "/en/lookup/www.nasa.gov");
  assert.equal(switcher(doc).href, "/lookup/www.nasa.gov");
  assert.equal(
    get("report-source").textContent,
    "US Digital Analytics Program",
  );
  assert.match(get("facts-grid").textContent, /Pageviews in 30 days223,443PV/);
  assert.doesNotMatch(get("traffic-report").textContent, /\p{Script=Han}/u);
  assert.equal(get("pv-panel").hidden, true);
  const cards = get("available-reports");
  assert.equal(cards.children.length, 2);
  cards.children[1].click();
  assert.match(get("report-source").textContent, /visit study/);
  assert.equal(cards.children[1].getAttribute("aria-pressed"), "true");
  get("star").click();
  get("copy-report").click();
  await setImmediate();
  assert.equal(clipboard[0], origin + "/en/lookup/www.nasa.gov");
  assert.equal(get("star").textContent, "Watching");
  fire(doc.querySelector('[data-page="watch"]'), "click");
  await setImmediate();
  assert.match(get("watch-list").textContent, /223,443 30-day PV/);
  fire(doc.querySelector('[data-page="overview"]'), "click");
  await setImmediate();
  assert.match(get("report-source").textContent, /visit study/);
  await submit(app, "www.suzhou.gov.cn");
  assert.match(get("facts-grid").textContent, /2025 pageviews19,519,093PV/);
  assert.match(get("facts-note").textContent, /3205000002/);
  await submit(app, "rsc.suda.edu.cn");
  assert.match(get("facts-grid").textContent, /Soochow University/);
  await submit(app, "localhost");
  assert.match(get("message").textContent, /public domain/);
  assert.equal(get("message").dataset.error, "true");
});

test("Chinese and English queries and comparison links retain their language and figures", async () => {
  for (const [home, path, source] of [
    ["/", "/lookup/", "美国 DAP"],
    ["/en", "/en/lookup/", "US Digital Analytics Program"],
  ]) {
    const app = await dashboard(path + "www.nasa.gov", respond);
    const { document: doc, get, fire, clipboard, location } = app;
    assert.equal(get("report-source").textContent, source);
    assert.ok(get("facts-grid").textContent.includes("223,443"));
    fire(doc.querySelector('a[href*="#compare?"]'), "click");
    await setImmediate();
    assert.equal(get("compare-metric").value, "years");
    assert.match(get("compare-rows").textContent, /19,519,093/);
    get("copy-compare").click();
    await setImmediate();
    assert.ok(
      clipboard[0].startsWith(
        origin + home + "#compare?site=www.suzhou.gov.cn",
      ),
    );
    assert.match(clipboard[0], /metric=years&date=2025-12-31$/);
    assert.equal(
      switcher(doc).href,
      (home === "/" ? "/en" : "/") + location.hash,
    );
  }
});
