import assert from "node:assert/strict";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import { dashboard } from "./fixtures/shared-dashboard.mjs";
import { disclosureReport } from "../src/disclosures.js";
import { csvText } from "../src/export.js";
import { historyRows } from "../src/history-export.js";
import { historyWindow } from "../src/history-view.js";
import { monthlyHistory } from "../src/monthly-history.js";
import { selectReports } from "../src/report-order.js";
import { trafficTarget } from "../src/traffic.js";
import { wikiMonth } from "../src/wiki-month.js";

function fixture(path, input) {
  assert.equal(path, "/api/traffic");
  const url = trafficTarget(input.url);
  const reports =
    input.scope === "references"
      ? []
      : [
          disclosureReport(url),
          wikiMonth(url, Date.parse("2026-12-22")),
        ].filter(Boolean);
  const series = monthlyHistory(url);
  return selectReports(
    {
      targetUrl: url.href,
      url: url.href,
      status: "unconnected",
      sources: reports.map(({ source }) => ({ source, status: "ready" })),
      ...(input.includeHistory && series.status === "measured"
        ? { monthlyHistory: series }
        : {}),
    },
    reports,
  );
}

async function lookup({ get, fire }, host) {
  get("traffic-url").value = host;
  fire(get("traffic-form"), "submit");
  await setImmediate();
}

test("calendar windows cross New Year without bridging gaps or dividing by zero", () => {
  const rows = [
    { month: "2024-12", value: 25 },
    { month: "2025-01", value: 30 },
    { month: "2025-03", value: 21 },
    { month: "2025-12", value: 0 },
    { month: "2026-01", value: 12 },
  ];
  const jan = historyWindow(rows, "2026-01");
  assert.equal(jan.slots.length, 12);
  assert.equal(jan.slots[0].month, "2025-02");
  assert.equal(jan.slots[0].row, undefined);
  assert.equal(jan.lastYear.change, -0.6);
  assert.equal(jan.lastMonth.change, null);
  assert.equal(jan.lastMonth.row.value, 0);
  assert.equal(historyWindow(rows, "2025-12").lastYear.change, -1);
  const mar = historyWindow(rows, "2025-03");
  assert.equal(mar.lastMonth.change, null);
  assert.equal(mar.lastMonth.row, undefined);
  assert.equal(historyWindow(rows, "2025-01").lastMonth.change, 0.2);
});

for (const language of ["en", "zh-CN"]) {
  const en = language === "en";
  test(
    language +
      " · change months, compare exact periods and export original sources",
    async () => {
      const app = await dashboard(
        (en ? "/en" : "") + "/lookup/zh.wikipedia.org",
        fixture,
        en,
      );
      const { get, fire, calls, downloads } = app;
      assert.equal(get("month-history").hidden, false);
      assert.equal(
        get("history-title").textContent,
        en ? "Monthly pageviews" : "月度浏览量",
      );
      assert.match(get("history-period").textContent, /Wikimedia · UTC · 35/);
      assert.equal(get("history-value").textContent, "328,023,200");
      assert.equal(get("history-mom").textContent, "+20.5%");
      assert.equal(get("history-yoy").textContent, "-26.5%");
      assert.match(get("history-year").textContent, /2025-11 · 446,181,119 PV/);
      assert.equal(get("history-bars").childElementCount, 12);
      const bar = get("history-bars").querySelector('[data-month="2026-10"]');
      bar.click();
      assert.equal(bar.getAttribute("aria-pressed"), "true");
      assert.equal(get("history-month").value, "2026-10");
      assert.equal(get("history-value").textContent, "272,297,245");
      assert.match(get("history-source").href, /2026100100\/2026103100$/);
      get("history-month").value = "2024-02";
      fire(get("history-month"), "change");
      assert.equal(get("history-value").textContent, "421,430,153");
      assert.equal(
        get("history-bars").firstElementChild.dataset.month,
        "2024-01",
      );
      assert.match(get("history-source").href, /2024020100\/2024022900$/);
      get("history-older").click();
      assert.equal(get("history-older").disabled, true);
      assert.equal(get("history-mom").textContent, "—");
      assert.equal(get("history-yoy").textContent, "—");
      if (en)
        assert.doesNotMatch(
          get("month-history").textContent,
          /\p{Script=Han}/u,
        );
      get("history-download").click();
      assert.equal(downloads.length, 1);
      const expected = historyRows(
        monthlyHistory(trafficTarget("zh.wikipedia.org")),
      );
      assert.equal(
        await downloads[0].text(),
        csvText(expected).replace(/^\uFEFF/u, ""),
      );
      assert.equal(calls.length, 2);
      assert.deepEqual(
        calls
          .filter(([, body]) => body.includeHistory)
          .map(([, body]) => body.scope),
        ["traffic"],
      );
    },
  );

  test(
    language +
      " · mark absent months, keep scopes clear and reset on a new URL",
    async () => {
      const app = await dashboard(en ? "/en" : "/", fixture, !en);
      const { get, downloads } = app;
      await lookup(app, "www.moecard.app");
      assert.equal(get("history-month").value, "2026-10");
      assert.equal(get("history-mom").textContent, "—");
      assert.match(get("history-last").textContent, /2026-09/);
      assert.equal(get("history-bars").childElementCount, 5);
      assert.equal(get("history-gap").hidden, false);
      assert.deepEqual(
        [...get("history-bars").querySelectorAll("button[disabled]")].map(
          (b) => b.dataset.month,
        ),
        ["2026-08", "2026-09"],
      );
      get("history-older").click();
      assert.equal(get("history-month").value, "2026-07");
      assert.equal(get("history-mom").textContent, "+11.7%");
      get("history-newer").click();
      assert.equal(get("history-newer").disabled, true);
      get("history-download").click();
      const csv = await downloads[0].text();
      assert.match(csv, /2026-07","210","false","Asia\/Shanghai","Umami"/);
      assert.doesNotMatch(csv, /2026-08|2026-09/);
      await lookup(app, "pengs.top");
      assert.match(get("history-scope").textContent, /www\.pengs\.top/);
      assert.match(
        get("history-scope").textContent,
        /(\bCombined hosts|合计范围)/,
      );
      await lookup(app, "gorpeln.top");
      assert.equal(get("history-month").childElementCount, 11);
      get("history-bars").firstElementChild.click();
      assert.equal(get("history-value").textContent, "1,591");
      await lookup(app, "vinci.sdut.edu.cn");
      assert.equal(get("history-value").textContent, "5,831");
      assert.equal(get("history-only").textContent, "2026-11");
      assert.equal(get("history-rates").hidden, true);
      assert.equal(get("history-chart").hidden, true);
      assert.equal(get("history-month").hidden, true);
      assert.match(get("history-scope").textContent, /vinci\.sdut\.edu\.cn/);
      await lookup(app, "sdut.edu.cn");
      assert.equal(get("month-history").hidden, true);
      assert.equal(get("history-source").hasAttribute("href"), false);
      assert.equal(get("history-bars").childElementCount, 0);
      await lookup(app, "sogua.com");
      assert.equal(get("history-value").textContent, "≈681,000,000");
      assert.equal(get("history-mom").textContent, "—");
      assert.match(
        get("history-scope").textContent,
        /Historical filing|历史披露/,
      );
      if (en)
        assert.doesNotMatch(
          get("month-history").textContent,
          /\p{Script=Han}/u,
        );
    },
  );
}

test("the selected month survives late replies, and a new query clears stale exports", async () => {
  let release;
  const pending = new Promise((done) => {
    release = done;
  });
  let waiting = true;
  const app = await dashboard("/en", async (path, input) => {
    if (waiting && input.scope === "references") await pending;
    return fixture(path, input);
  });
  await lookup(app, "gorpeln.top");
  const { get, downloads } = app;
  assert.equal(get("history-value").textContent, "1,330");
  get("history-older").click();
  assert.equal(get("history-month").value, "2026-10");
  waiting = false;
  release();
  await setImmediate();
  assert.equal(get("history-month").value, "2026-10");
  assert.equal(get("history-value").textContent, "1,268");
  await lookup(app, "gorpeln.top/article");
  assert.equal(get("month-history").hidden, true);
  assert.equal(get("history-value").textContent, "");
  assert.equal(get("history-month").childElementCount, 0);
  get("history-download").click();
  assert.equal(downloads.length, 0);
});

test("a public zero is a valid bar, but not a denominator", async () => {
  const { get } = await dashboard("/en/lookup/gorpeln.top", (path, input) => {
    const data = fixture(path, input);
    if (data.monthlyHistory) data.monthlyHistory.months.at(-2).value = 0;
    return data;
  });
  const zero = get("history-bars").querySelector("[data-zero]");
  assert.equal(zero.dataset.month, "2026-10");
  assert.equal(zero.disabled, false);
  assert.equal(get("history-mom").textContent, "—");
  assert.match(get("history-last").textContent, /Zero baseline/);
  zero.click();
  assert.equal(get("history-value").textContent, "0");
  assert.equal(get("history-mom").textContent, "-100%");
});

test("portal history retains credit, sources and exact addresses in both languages", async () => {
  for (const en of [false, true]) {
    const app = await dashboard(
      (en ? "/en" : "") + "/lookup/www.gov.hk",
      fixture,
      en,
    );
    for (const host of ["www.gov.hk", "www.moi.gov.tw"]) {
      await lookup(app, host);
      const series = monthlyHistory(new URL("https://" + host));
      const { get } = app;
      assert.equal(get("month-history").hidden, false);
      assert.equal(series.scope, "government-portal");
      assert.equal(series.timeZone, null);
      assert.ok(get("history-scope").textContent.includes(series.attribution));
      assert.equal(
        get("history-scope").querySelector("a").href,
        series.termsUrl,
      );
      assert.equal(get("history-source").href, series.months.at(-1).sourceUrl);
      assert.equal(
        get("history-value").textContent,
        series.months.at(-1).value.toLocaleString("en-US"),
      );
      assert.deepEqual(historyRows(series).at(-1).slice(-2), [
        series.attribution,
        series.termsUrl,
      ]);
      assert.equal(
        disclosureReport(new URL("https://" + host)).note,
        series.attribution,
      );
      await lookup(app, host.slice(4));
      assert.equal(get("month-history").hidden, true);
      assert.equal(get("history-scope").textContent, "");
    }
  }
});
