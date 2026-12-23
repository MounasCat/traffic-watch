import assert from "node:assert/strict";
import test from "node:test";
import { parseHTML } from "linkedom";
import external from "../src/data/cn-external.json" with { type: "json" };
import verified from "../src/data/cn-verified.json" with { type: "json" };
import extra from "../src/data/cn-extra-months.json" with { type: "json" };
import {
  disclosureReport,
  evidenceFor,
  branchesFor,
} from "../src/disclosures.js";
import {
  showDisclosures,
  setupDisclosures,
  setupDepth,
} from "../src/disclosure-view.js";
import { resolveTraffic } from "../src/sources.js";
import { selectReports } from "../src/report-order.js";

const url = (h) => new URL("https://" + h);
test("subsites, cumulative and single-day figures retain their units and boundaries", () => {
  const admissions = disclosureReport(url("zsb.jmu.edu.cn"));
  assert.deepEqual(
    admissions.facts.map((x) => [x.unit, x.value]),
    [["2026-07", "约9.24万"]],
  );
  assert.equal(evidenceFor(url("zsb.jmu.edu.cn")).length, 12);
  assert.equal(branchesFor(url("www.jmu.edu.cn")).length, 2);
  assert.equal(
    disclosureReport(url("www.teach.ustc.edu.cn")).facts[0].value,
    "2024万余次",
  );
  assert.match(disclosureReport(url("www.bsu.edu.cn")).sourceUrl, /#page=4$/);
  for (const name of [
    "jmu.edu.cn",
    "www.zsb.jmu.edu.cn",
    "zsb.jmu.edu.cn/post",
    "zsb.jmu.edu.cn?x=1",
    "a.bsu.edu.cn",
    "bsu.edu.cn:6001",
    "x@bsu.edu.cn",
    "bsu.edu.cn.test",
  ])
    assert.equal(disclosureReport(url(name)), null);
});
test("undated statements remain separate and current first-party measurements win", () => {
  const opinion = disclosureReport(url("www.chinanews.com.cn"));
  assert.deepEqual(
    opinion.facts.map((x) => x.value),
    ["2.3亿次", "2亿次"],
  );
  assert.equal(opinion.sourceUrl, null);
  assert.match(opinion.note, /不一致/);
  assert.equal(
    selectReports({}, [opinion, { metric: "pageviews", source: "verified" }])
      .source,
    "verified",
  );
});
test("historical citations survive an offline provider and never become daily observations", async () => {
  const db = {
    prepare: () => ({
      bind: () => ({
        first: async () => null,
        all: async () => ({ results: [] }),
      }),
    }),
  };
  const data = await resolveTraffic(db, url("autohome.com.cn"), "example.org", {
    scope: "traffic",
    fetcher: async () => new Response(null, { status: 404 }),
  });
  assert.equal(data.metric, "disclosure");
  assert.deepEqual(data.points, []);
  assert.equal(data.facts[0].value, "13250万");
  assert.equal(data.facts[1].value, "730万");
});
test("switching sites clears old quotes and the case study uses historical sources", () => {
  const { document } = parseHTML(
    '<main><div id="site-evidence"></div><div id="evidence-library"></div><div id="depth-study"></div></main>',
  );
  setupDisclosures(document);
  setupDepth(document);
  const panel = document.getElementById("site-evidence");
  showDisclosures(document, url("www.chinanews.com.cn"));
  assert.equal(panel.querySelectorAll("blockquote").length, 2);
  showDisclosures(document, url("jmu.edu.cn"));
  assert.equal(panel.querySelectorAll("blockquote").length, 0);
  assert.equal(panel.querySelectorAll("a").length, 2);
  showDisclosures(document, url("example.com"));
  assert.ok(panel.hidden);
  assert.equal(panel.textContent, "");
  assert.equal(document.querySelectorAll("#depth-study a").length, 2);
  assert.equal(
    document.querySelectorAll("#evidence-library option").length,
    36 +
      new Set(
        [...external.rows, ...extra.rows, ...verified.rows].map(
          (row) => row.host,
        ),
      ).size,
  );
});
