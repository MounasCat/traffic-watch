import test from "node:test";
import assert from "node:assert/strict";
import {
  campusBranches,
  campuses,
  campusReport,
  campusValue,
  campusLink,
} from "../src/campus.js";
import { annualIndex, annualReportFor } from "../src/cn-reports.js";
import { selectRecords, exportAnnual } from "../src/cn-directory.js";
import { discover, parsePortal } from "../src/cn-ingest.js";
import { selectReports } from "../src/report-order.js";

test("campus figures preserve scope, units, qualifiers and citations", () => {
  const seen = new Set();
  for (const r of campuses) {
    const id = r.host + "/" + r.year;
    assert.ok(!seen.has(id));
    seen.add(id);
    assert.match(r.sha256, /^[0-9a-f]{64}$/);
    assert.equal(new URL(r.url).protocol, "https:");
    assert.ok(
      new URL(r.url).hostname.endsWith(
        "." + r.host.split(".").slice(-3).join("."),
      ),
    );
    assert.ok(r.quote.replaceAll(",", "").includes(r.value));
    assert.equal(campusValue(r).replaceAll(",", ""), r.value);
    if (r.page) assert.ok(campusLink(r).endsWith("#page=" + r.page));
    assert.ok(!("pv" in r));
  }
  assert.ok(campuses.some((r) => r.value.includes("余")));
  const report = campusReport(new URL("https://fudan.edu.cn"));
  assert.equal(report.metric, "campus-annual");
  assert.equal(report.facts[0].value, "17,154,484次");
  assert.ok(!report.years);
  assert.equal(
    selectReports({}, [{ source: "rank", metric: "rank" }, report]).source,
    report.source,
  );
  for (const h of [
    "news.fudan.edu.cn",
    "www.fudan.edu.cn/page",
    "fudan.edu.cn.invalid",
    "www.suda.edu.cn",
    "suda.edu.cn",
    "other.edu.cn",
  ])
    assert.equal(campusReport(new URL("https://" + h)), null);
});

test("university departments are kept separate and export the source wording", () => {
  assert.equal(campusBranches("www.suda.edu.cn").length, 2);
  assert.deepEqual(campusBranches("rsc.suda.edu.cn"), []);
  const report = campusReport(new URL("https://rsc.suda.edu.cn/"));
  assert.equal(report.facts[0].value, "107.03万次");
  const matches = selectRecords(campuses, "2025", "财务", "苏州大学");
  assert.equal(matches.length, 1);
  assert.equal(matches[0].host, "cwc.suda.edu.cn");
  const [labels, values] = exportAnnual(matches, true);
  assert.equal(labels.length, values.length);
  assert.equal(values[4], "145万次");
  assert.ok(!labels.join("").includes("PV"));
});

test("government directory, category filter and next-year observations agree", async () => {
  const [edu] = selectRecords(
    annualIndex(),
    "2025",
    "edu.xa.gov.cn",
    "教育科技",
  );
  assert.equal(edu.pv, 817566);
  assert.equal(selectRecords([edu], "", "", "政府门户").length, 0);
  const lines = exportAnnual([edu], false);
  assert.equal(lines[0].length, lines[1].length);
  const db = {
    prepare: () => ({
      bind: () => ({
        all: async () => ({ results: [{ ...edu, year: 2026, pv: 932100 }] }),
      }),
    }),
  };
  const next = await annualReportFor(db, new URL("https://edu.xa.gov.cn/"));
  assert.match(next.note, /教育科技/);
  assert.equal(next.facts[0].value, 932100);
});

test("only known department-host-source triples may refresh from an official form", () => {
  const now = Date.parse("2027-01-04T08:00Z");
  const link = "https://www.xa.gov.cn/2027/01/annual.pdf";
  const text =
    "政府网站工作年度报表（2026年度）网站名称西安市教育局首页网址https://edu.xa.gov.cn/主办单位西安市教育局网站类型□政府门户网站☑部门网站□专项网站政府网站标识码6101000038独立用户访问总量550000网站总访问量932100信息发布总数1875概况";
  assert.deepEqual(
    discover(
      '<a href="' + link + '">市教育局</a>',
      "https://www.xa.gov.cn/2026/",
      0,
      now,
    ),
    [link],
  );
  assert.equal(parsePortal(text, link, now).pv, 932100);
  for (const bad of [
    text.replace("☑部门", "□部门"),
    text.replace("6101000038", "6101000099"),
    text.replace("edu.xa", "alt.xa"),
    text.replace(".cn/", ".cn/a/"),
  ])
    assert.equal(parsePortal(bad, link, now), null);
  assert.equal(
    parsePortal(text, "https://www.beijing.gov.cn/wrong.pdf", now),
    null,
  );
});
