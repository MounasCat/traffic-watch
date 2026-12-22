import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import { parseHTML } from "linkedom";
import { campusReport } from "../src/campus.js";
import { annualReport } from "../src/cn-reports.js";
import { dapReports } from "../src/dap.js";
import { disclosureReport } from "../src/disclosures.js";
import { domainReach } from "../src/reach.js";
import { pageviewSnapshot } from "../src/server/estimates.js";
import {
  paintShareCard,
  setupShareCard,
  shareCards,
} from "../src/share-card.js";

const page = await readFile(
  new URL("../src/traffic.html", import.meta.url),
  "utf8",
);
const gov = annualReport(new URL("https://www.suzhou.gov.cn/"));
const counter = disclosureReport(new URL("https://www.pengs.top/"));

test("cards preserve the original metric, reporting scope and date", () => {
  const [report] = shareCards({}, gov);
  assert.equal(report.value, "19,519,093 PV");
  assert.equal(report.period, "2025-01-01 至 2025-12-31");
  const [month] = shareCards({}, counter);
  assert.equal(month.value, "2,301 PV");
  assert.equal(month.period, "2026-11");
  assert.equal(month.detail, "pengs.top + www.pengs.top");
  assert.doesNotMatch(JSON.stringify(month), /share\//);
  const [school] = shareCards(
    {},
    campusReport(new URL("https://www.fudan.edu.cn/")),
  );
  assert.match(school.period, /学年/);
  assert.match(school.value, /次$/);
  assert.doesNotMatch(school.value, /PV/);
  const [dap] = dapReports(new URL("https://www.nasa.gov/"));
  const [card] = shareCards({}, dap);
  assert.equal(card.value, dap.facts[1].value.toLocaleString("zh-CN") + " PV");
  assert.match(card.scope, /滚动 30 天/);
});

test("sitemap and cross-site estimates follow the public periods, intervals and point suppression", () => {
  for (const host of ["blog.diqigan.cn", "v2ex.com", "gxust.edu.cn"]) {
    const url = new URL("https://" + host);
    const cards = shareCards({}, {}, domainReach(url));
    const { estimates } = pageviewSnapshot(url);
    assert.ok(cards.length > 0);
    assert.equal(cards.length, estimates.length);
    cards.forEach((card, i) => {
      const { period, low, high, value } = estimates[i];
      assert.equal(
        card.period,
        period.kind === "calendar-month"
          ? period.start.slice(0, 7)
          : period.start + " 至 " + period.end,
      );
      const bounds =
        [low, high].map((x) => x.toLocaleString("zh-CN")).join(" – ") + " PV";
      if (value == null) {
        assert.equal(card.value, bounds);
        assert.match(card.detail, /仅提供区间/);
      } else {
        assert.equal(card.value, value.toLocaleString("zh-CN") + " PV");
        assert.ok(card.detail.includes(bounds));
      }
    });
  }
});

test("card omits private paths, account tokens, manual hints, incomplete hours and unknown metrics", () => {
  const row = {
    status: "ready",
    metric: "pageviews",
    source: "Wikimedia Pageviews",
    bucket: "day",
    url: "https://zh.wikipedia.org/wiki/private?token=secret#me",
    sourceUrl: "https://example.com/private",
    note: "private note",
    summary: {
      last: { time: Date.UTC(2026, 10, 11), views: 0 },
      nearest: { views: 12345 },
    },
  };
  const [card] = shareCards({ calibration: "private" }, row);
  assert.equal(card.host, "zh.wikipedia.org");
  assert.match(card.detail, /单篇词条/);
  assert.equal(card.value, "0 PV");
  assert.doesNotMatch(JSON.stringify(card), /private|secret|token|12345/);
  for (const patch of [
    { status: "missing" },
    { metric: "reference" },
    { summary: { last: null } },
    { source: "malicious?token=secret" },
    { url: "invalid" },
  ])
    assert.deepEqual(shareCards({}, { ...row, ...patch }), []);
  const rank = {
    status: "ready",
    metric: "rank",
    measuredHost: "somewhere.com",
    listing: { rank: 32, date: "2026-11-01" },
  };
  const [ranked, pv] = shareCards({ reports: [row, rank] }, rank);
  assert.equal(ranked.value, "第 32 名");
  assert.deepEqual(pv, card);
});

function mockPage() {
  const { document } = parseHTML(page);
  const get = (id) => document.getElementById(id);
  const canvas = get("card-preview");
  const drawn = [];
  canvas.getContext = () => ({
    scale() {},
    createLinearGradient: () => ({ addColorStop() {} }),
    fillRect() {},
    beginPath() {},
    ellipse() {},
    stroke() {},
    moveTo() {},
    lineTo() {},
    measureText: (s) => ({ width: s.length * 15 }),
    fillText: (s) => drawn.push(s),
  });
  return { document, get, canvas, drawn };
}

test("high resolution export includes provenance, abbreviates long domains and preserves accessible full text", () => {
  const { canvas, drawn } = mockPage();
  const [card] = shareCards({}, gov);
  const host = "abcdefghijklmnopqrstuvwxy.".repeat(7) + "gov.cn";
  paintShareCard(canvas, { ...card, host });
  assert.deepEqual([canvas.width, canvas.height], [1800, 1080]);
  assert.match(canvas.getAttribute("aria-label"), /中国政府网站年报/);
  assert.ok(canvas.getAttribute("aria-label").includes(host));
  assert.ok(drawn.some((s) => s.includes("…") && s.endsWith(".gov.cn")));
  assert.ok(drawn.includes("github.com/MounasCat/traffic-watch"));
});

test("preview waits for fonts, discards stale PNGs and retains download without Web Share", async () => {
  const { document, get, canvas, drawn } = mockPage();
  const fonts = Promise.withResolvers();
  document.fonts = { ready: fonts.promise };
  const callbacks = [];
  canvas.toBlob = (cb, type) => {
    assert.equal(type, "image/png");
    callbacks.push(cb);
  };
  const update = setupShareCard(document);
  const open = get("share-report");
  const save = get("save-card");
  update({}, gov);
  open.click();
  await setImmediate();
  assert.equal(drawn.length, 0);
  fonts.resolve();
  await setImmediate();
  assert.equal(callbacks.length, 1);
  assert.equal(save.disabled, true);
  update({}, counter);
  assert.equal(get("share-card").hidden, true);
  open.click();
  await setImmediate();
  callbacks[0](new Blob(["old"]));
  await setImmediate();
  assert.equal(save.disabled, true);
  callbacks[1](new Blob(["new"]));
  await setImmediate();
  assert.equal(save.disabled, false);
  assert.equal(get("send-card").hidden, true);
  assert.match(canvas.getAttribute("aria-label"), /2,301 PV/);
  open.click();
  open.click();
  await setImmediate();
  callbacks[2](null);
  await setImmediate();
  assert.equal(save.disabled, true);
  assert.match(get("card-status").textContent, /无法生成/);
  update({}, { status: "missing" });
  assert.equal(open.hidden, true);
});

test("sharing uses only the selected PNG, with no report link or raw input", async () => {
  const { document, get, canvas } = mockPage();
  const shared = [];
  const nav = {
    canShare: ({ files }) => files[0].type === "image/png",
    share: (payload) => shared.push(payload),
  };
  const update = setupShareCard({
    getElementById: get,
    defaultView: { navigator: nav },
    createElement: (tag) => document.createElement(tag),
  });
  canvas.toBlob = (cb) => cb(new Blob([canvas.getAttribute("aria-label")]));
  const report = {
    ...gov,
    targetUrl: "https://www.suzhou.gov.cn/something-private",
    sourceUrl: "https://www.suzhou.gov.cn/doc?token=secret",
    calibration: "sample-private",
  };
  update({ reports: [report] }, report);
  get("share-report").click();
  await setImmediate();
  assert.deepEqual(shared, []);
  assert.equal(get("send-card").hidden, false);
  get("send-card").click();
  assert.equal(shared.length, 1);
  assert.deepEqual(Object.keys(shared[0]), ["files"]);
  const [file] = shared[0].files;
  assert.equal(file.name, "traffic-watch-www.suzhou.gov.cn.png");
  assert.doesNotMatch(await file.text(), /private|secret|token/);
  assert.match(await file.text(), /19,519,093 PV/);
});
