import transfer from "../src/data/cn-transfer.json" with { type: "json" };
import followup from "../src/data/cn-followup.json" with { type: "json" };
import assert from "node:assert/strict";
import test from "node:test";

import extra from "../src/data/cn-extra-months.json" with { type: "json" };
import external from "../src/data/cn-external.json" with { type: "json" };
import {
  branchesFor,
  disclosureReport,
  disclosures,
  evidenceFor,
  evidenceHosts,
} from "../src/disclosures.js";
import { pageviewSnapshot } from "../src/server/estimates.js";

const url = (host) => new URL("https://" + host);
const series = (host) =>
  evidenceFor(url(host)).map((r) => [r.period, r.monthlyPv]);

test("the three extra scopes contribute five distinct records and two new hosts", () => {
  assert.equal(extra.rows.length, 5);
  assert.equal(external.rows.length, 43);
  const additions = new Set([...followup.rows, ...transfer.rows]);
  const previous = new Set(
    disclosures.filter((r) => !additions.has(r)).map((r) => r.host),
  );
  const added = new Set(
    [...additions].map((r) => r.host).filter((h) => !previous.has(h)),
  ).size;
  assert.equal(
    disclosures.length,
    299 + followup.rows.length + transfer.rows.length,
  );
  assert.equal(evidenceHosts.length, 65 + added);
  const measured = disclosures.filter((row) => row.hosts);
  assert.equal(
    measured.length,
    209 + followup.rows.length + transfer.rows.length,
  );
  assert.equal(new Set(measured.map((row) => row.host)).size, 42 + added);
  assert.equal(
    new Set(measured.map((row) => row.host + "/" + row.period)).size,
    measured.length,
  );
});

test("only the robot team's own host has a November measurement", () => {
  const team = "vinci.sdut.edu.cn";
  assert.deepEqual(series(team), [["2026-11", 5831]]);
  const report = disclosureReport(url(team));
  assert.match(report.note, /机器人队分站.*不能代表学校官网/);
  assert.match(report.facts[0].label, /机器人队分站/);
  const snap = pageviewSnapshot(url(team));
  assert.equal(snap.status, "measured");
  assert.deepEqual(snap.observation.hosts, [team]);
  assert.equal(snap.observation.value, 5831);
  assert.equal(snap.observation.sourceUrl, report.sourceUrl);
  assert.deepEqual(snap.estimates, []);
  assert.ok(
    branchesFor(url("www.sdut.edu.cn")).some((row) => row.host === team),
  );
  for (const other of [
    "sdut.edu.cn",
    "www.sdut.edu.cn",
    "www.vinci.sdut.edu.cn",
    "vinci.sdut.edu.cn/post",
    "vinci.sdut.edu.cn?month=11",
    "www.bnbutech.cn",
    "moecard.app",
  ]) {
    assert.equal(disclosureReport(url(other)), null);
    assert.equal(pageviewSnapshot(url(other)).observation, null);
  }
});

test("handbook history and a product's earlier web counts cannot fill November", () => {
  assert.deepEqual(series("bnbutech.cn"), [
    ["2026-07", 1111],
    ["2026-06", 772],
  ]);
  assert.deepEqual(series("www.moecard.app"), [
    ["2026-10", 133],
    ["2026-07", 210],
    ["2026-06", 188],
  ]);
  const book = disclosureReport(url("bnbutech.cn"));
  assert.match(book.facts[0].label, /独立项目.*源码绑定/);
  assert.match(book.note, /未能访问首页.*不能代表学校官网/);
  assert.match(disclosureReport(url("www.moecard.app")).note, /不含应用内/);
  for (const host of ["bnbutech.cn", "www.moecard.app"]) {
    assert.equal(pageviewSnapshot(url(host)).observation, null);
  }
});

import { explanation, factText } from "../src/dashboard/labels.js";

test("the English dashboard explains the scope and limitations of each new report", () => {
  for (const [host, caution] of [
    ["vinci.sdut.edu.cn", /robotics team subsite/],
    ["bnbutech.cn", /homepage was unreachable/],
    ["www.moecard.app", /excludes in-app/],
  ]) {
    const report = disclosureReport(url(host));
    assert.match(explanation(report), caution);
    const [label] = factText(report.facts[0], report.metric);
    assert.match(label, /Monthly pageviews/);
    assert.doesNotMatch(label, /\p{Script=Han}/u);
  }
});
