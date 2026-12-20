import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { parseHTML } from "linkedom";
import { setupForecast } from "../src/benchmark.js";
import { wikiMonth } from "../src/wiki-month.js";
import { domainPageviews } from "../src/pv-estimate.js";
import { fromVisits } from "../src/pv-panel.js";
import { findRank } from "../src/domain-rank.js";
import { selectReports } from "../src/report-order.js";
import forecast from "../src/data/wiki-forecast.json" with { type: "json" };
import signals from "../src/data/pv-signals.json" with { type: "json" };
import panel from "../src/data/wiki-month.json" with { type: "json" };

test("archive never attributes whole-project observations to an article or a different site", () => {
  const now = Date.parse(panel.end) + 86400000;
  const site = new URL("https://zh.wikipedia.org/");
  const report = wikiMonth(site, now);
  assert.equal(report.points.length, 30);
  assert.equal(
    report.facts[0].value,
    report.points.reduce((n, p) => n + p.views, 0),
  );
  assert.equal(report.facts[1].value, panel.rows[site.hostname].estimate);
  assert.equal(
    new Date(report.points.at(-1).time).toISOString().slice(0, 10),
    panel.end,
  );
  assert.equal(wikiMonth(new URL("/wiki/Test", site), now), null);
  assert.equal(
    wikiMonth(new URL("https://zh.wikipedia.org.example.com/"), now),
    null,
  );
  assert.equal(wikiMonth(site, now - 1), null);
  const live = { ...report, source: "Wikimedia Pageviews", bucket: "hour" };
  assert.equal(
    selectReports({ sources: [] }, [live, report]).source,
    live.source,
  );
  assert.equal(
    selectReports({ sources: [] }, [null, report]).source,
    report.source,
  );
  const short = Object.keys(panel.rows).find(
    (h) => panel.rows[h].estimate == null,
  );
  if (short)
    assert.equal(wikiMonth(new URL("https://" + short), now).facts.length, 1);
});

test("forecast table switches populations without replacing the meaning of rows", async () => {
  const html = await readFile("src/traffic.html", "utf8");
  const { document, window } = parseHTML(html);
  const select = document.getElementById("wiki-split");
  select.options[0].selected = true;
  setupForecast(document);
  const body = document.getElementById("wiki-results");
  assert.equal(body.children.length, 4);
  assert.match(body.textContent, /分档/);
  const count = () => document.getElementById("wiki-scope").textContent;
  assert.ok(count().includes(String(forecast.all.projects)));
  select.options[1].selected = true;
  select.dispatchEvent(new window.Event("change"));
  assert.ok(count().includes(String(forecast.unseen.projects)));
  assert.ok(
    body.textContent.includes(
      (forecast.unseen.methods.adaptive.wape * 100).toFixed(2) + "%",
    ),
  );
});

test("scores are tied to the public feature revision and usable beyond rank 50,000", (t) => {
  assert.equal(findRank("imaglr.com"), 100000);
  const site = "0223.com.ar";
  const row = domainPageviews(site);
  assert.ok(row.rank > 50000);
  assert.equal(row.method, "Huber + ExtraTrees");
  assert.equal(row.months.length, 3);
  const revision = signals.revision;
  t.after(() => {
    signals.revision = revision;
  });
  signals.revision = "wrong-model";
  assert.equal(domainPageviews(site), null);
});

test("host and root depth use different support and explicit depth has priority", () => {
  assert.equal(fromVisits(1), null);
  assert.equal(fromVisits(1, null, "host").estimate, 1);
  const same = fromVisits(1000, null, "host");
  assert.ok(same.lower <= same.estimate && same.estimate <= same.upper);
  assert.notEqual(same.estimate, fromVisits(1000).estimate);
  assert.equal(fromVisits(200000000, null, "host"), null);
  assert.deepEqual(fromVisits(200000000, 2, "host"), { estimate: 400000000 });
  assert.ok(
    Math.abs(
      fromVisits(99999, null, "host").estimate -
        fromVisits(100000, null, "host").estimate,
    ) < 3,
  );
});
