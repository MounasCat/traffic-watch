import assert from "node:assert/strict";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import { dashboard } from "./fixtures/shared-dashboard.mjs";
import sites from "../src/data/small-sites.json" with { type: "json" };
import { trafficTarget } from "../src/traffic.js";
import { domainReach } from "../src/reach.js";
import { disclosureReport } from "../src/disclosures.js";
import { selectReports } from "../src/report-order.js";
import { monthlyHistory } from "../src/monthly-history.js";
import { batchReport } from "../src/batch-snapshot.js";
import { pageviewSnapshot } from "../src/server/estimates.js";
import { challengeText } from "../src/challenge-text.js";
import { shareCards } from "../src/share-card.js";
import { analyze, parseAudit } from "../src/lab/analysis.js";

const site = (host) => new URL("https://" + host);
const hostOf = (key) =>
  Object.keys(sites).find((h) => sites[h].caution === key);
const missing = hostOf("no-map");
const outside = hostOf("extrapolation");
const clean = Object.keys(sites).filter((host) => !sites[host].caution);

test("every small-site record agrees across the snapshot, challenge and share card", () => {
  assert.equal(Object.keys(sites).length, 470);
  assert.equal(clean.length, 255);
  for (const [host, row] of Object.entries(sites)) {
    const url = site(host);
    const reach = domainReach(url);
    const data = pageviewSnapshot(url);
    const [reading] = data.estimates;
    assert.equal(data.observation, null);
    assert.equal(data.status, "estimated");
    assert.equal(monthlyHistory(url).status, "unavailable");
    assert.equal(reading.model, "home-structure");
    assert.equal(reading.basis, "small-sites");
    assert.equal(reading.sourceUrl, url.href);
    const wide = row.high > 100 * row.low;
    assert.equal(wide, Boolean(row.caution));
    assert.equal(reading.value, wide ? null : row.estimate);
    if (wide) {
      assert.equal(row.stress, undefined);
      assert.ok(reading.flags.includes("wide-interval"));
    } else {
      assert.deepEqual(reading.stress, row.stress);
      assert.ok(row.stress.low <= row.low && row.stress.high >= row.high);
      assert.ok(row.stress.low * 100 < row.stress.high);
      assert.ok(row.low <= row.estimate && row.estimate <= row.high);
    }
    assert.equal(reading.low, row.low);
    assert.equal(reading.high, row.high);
    assert.equal(reach.smallSite.estimate, reading.value);
    assert.deepEqual(
      reading.flags.filter((flag) => flag !== "wide-interval"),
      row.caution === "no-map"
        ? ["no-sitemap"]
        : row.caution
          ? ["atypical"]
          : [],
    );
    if (row.sitemapUrl) assert.equal(new URL(row.sitemapUrl).hostname, host);
    const [card] = shareCards({}, {}, reach);
    assert.equal(card.period, "2026-11");
    if (wide) {
      assert.match(card.label, /区间/);
      assert.ok(card.value.includes(reading.low.toLocaleString("zh-CN")));
      assert.ok(card.value.includes(reading.high.toLocaleString("zh-CN")));
    } else {
      assert.equal(card.value, reading.value.toLocaleString("zh-CN") + " PV");
    }
    for (const lang of ["en", "zh-CN"]) {
      const words = challengeText(lang);
      assert.doesNotMatch(words.estimateNote(reading), /undefined|null/);
      assert.doesNotMatch(words.scopeHint(reading, host), /子域|subdomains/);
    }
  }
});

test("warnings disallow leaderboard placement, never a direct owner check", () => {
  const names = [missing, outside, ...clean.slice(0, 2)];
  const data = batchReport(names, pageviewSnapshot);
  assert.equal(data.comparisons.length, 1);
  assert.deepEqual(
    data.comparisons[0].entries.map((r) => r.index).sort(),
    [2, 3],
  );
  assert.equal(
    analyze(parseAudit(names.join("\n")), data.items).records.length,
    4,
  );
  for (const host of [missing, outside]) {
    for (const other of ["www." + host, host + "/article", host + "?debug"]) {
      assert.equal(domainReach(site(other))?.smallSite, undefined);
    }
  }
});

const ownerHost = "blog.zhheo.com";
const appHost = "playlistout.lengxiqwq.com";

test("publisher totals are distinct from hostname measurements", () => {
  const root = site(ownerHost);
  const data = monthlyHistory(root);
  assert.equal(data.scope, "publisher-site");
  assert.equal(data.timeZone, null);
  assert.equal(data.months.length, 11);
  assert.equal(data.months[0].month, "2026-01");
  assert.equal(data.months.at(-1).value, 53182);
  assert.equal(data.months.at(-1).sourceUrl, "https://blog.zhheo.com/stats/");
  assert.equal(pageviewSnapshot(root).observation, null);
  assert.match(disclosureReport(root).note, /未注明统计时区/);
  assert.equal(monthlyHistory(site("zhheo.com")).status, "unavailable");
  assert.equal(disclosureReport(site(ownerHost + "/posts")), null);
});

test("the application is not offered as an exact-host measurement", () => {
  const result = monthlyHistory(site(appHost));
  assert.equal(result.scope, "web-application");
  assert.equal(result.timeZone, "UTC");
  assert.deepEqual(
    result.months.map(({ value }) => value),
    [3019, 5230],
  );
  assert.equal(pageviewSnapshot(site(appHost)).observation, null);
  for (const other of [
    "playlistout.com",
    "www.playlistout.com",
    "lengxiqwq.com",
    appHost + "/about",
  ]) {
    assert.equal(monthlyHistory(site(other)).status, "unavailable");
    assert.equal(disclosureReport(site(other)), null);
  }
});

function response(path, input) {
  assert.equal(path, "/api/traffic");
  const url = trafficTarget(input.url);
  const history = monthlyHistory(url);
  const reports =
    input.scope === "references" ? [] : [disclosureReport(url)].filter(Boolean);
  return selectReports(
    {
      url: url.href,
      targetUrl: url.href,
      reach: domainReach(url),
      status: "unconnected",
      sources: reports.map(({ source }) => ({ source, status: "ready" })),
      ...(input.includeHistory && history.status === "measured"
        ? { monthlyHistory: history }
        : {}),
    },
    reports,
  );
}

test("both built dashboards show evidence limits, then clear them for app-level PV", async () => {
  for (const en of [true, false]) {
    const { get, fire } = await dashboard(
      (en ? "/en" : "") + "/lookup/" + missing,
      response,
      en,
    );
    for (const host of [missing, outside, clean[0], ownerHost, appHost]) {
      get("traffic-url").value = host;
      fire(get("traffic-form"), "submit");
      await setImmediate();
      const area = get("reach");
      if (host === ownerHost) {
        assert.equal(area.hidden, true);
        assert.equal(get("month-history").hidden, false);
        assert.match(
          get("history-scope").textContent,
          en ? /daily coverage/ : /每日覆盖/,
        );
        assert.equal(get("history-value").textContent, "53,182");
        continue;
      }
      if (host === appHost) {
        assert.equal(area.hidden, true);
        assert.equal(get("month-history").hidden, false);
        assert.match(
          get("history-scope").textContent,
          en ? /without a hostname filter/ : /未按主机筛选/,
        );
        assert.equal(get("history-value").textContent, "5,230");
        continue;
      }
      assert.equal(area.hidden, false);
      assert.match(
        area.textContent,
        en ? /homepage structure/ : /首页结构估算/,
      );
      if (en) assert.doesNotMatch(area.textContent, /\p{Unified_Ideograph}/u);
      assert.equal(area.querySelectorAll("a").length, host === missing ? 1 : 2);
      assert.equal(get("month-history").hidden, true);
      if (host === clean[0])
        assert.match(area.textContent, en ? /largest errors/ : /最极端的误差/);
      if (host === missing)
        assert.match(area.textContent, en ? /No usable sitemap/ : /未取得/);
      if (host === outside)
        assert.match(
          area.textContent,
          en ? /outside the reference/ : /超出参考站/,
        );
    }
  }
});
