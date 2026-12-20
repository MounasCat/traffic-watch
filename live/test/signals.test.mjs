import test from "node:test";
import assert from "node:assert/strict";
import { evidenceFor, groupSites } from "../src/signal-study.js";

test("Historical context stays within its host and is never applied to a page", () => {
  for (const path of [
    "suda.edu.cn",
    "www.suda.edu.cn",
    "data.nasa.gov",
    "nasa.gov/about",
    "edu.suzhou.gov.cn/path",
    "suzhou.gov.cn.example.org",
    "constructor",
  ]) {
    assert.equal(evidenceFor(new URL("https://" + path)), null);
  }
  const cn = evidenceFor(new URL("https://suzhou.gov.cn"));
  assert.equal(cn.entry.harmonic, 128968);
  assert.equal(cn.china, true);
  assert.deepEqual(cn, evidenceFor(new URL("https://www.suzhou.gov.cn/")));
  const us = evidenceFor(new URL("https://www.nasa.gov"));
  assert.equal(us.entry.title, "NASA");
  assert.equal(us.entry.search, 25223);
  assert.equal(us.entry.entries, 8809);
  assert.ok(!("pv" in us.entry));
});

test("All browser subsets preserve the matching holdout cohort and model columns", () => {
  for (const [scope, n] of Object.entries({
    "cn/all": 483,
    "cn/portal": 238,
    "cn/department": 245,
    "cn/previous": 307,
    "us/all": 395,
    "matched/all": 184,
    "us/sparse": 211,
    "us/withSearch": 193,
  })) {
    const { group, hosts, summary } = groupSites(scope);
    assert.equal(hosts.length, n);
    assert.equal(summary.n, n);
    assert.deepEqual(Object.keys(summary.methods), group.methods);
    for (const h of hosts)
      assert.equal(group.rows[h].length, group.methods.length + 4);
  }
  const sparse = groupSites("us/sparse"),
    matched = groupSites("matched/all");
  assert.ok(sparse.hosts.every((h) => !matched.hosts.includes(h)));
  assert.equal(matched.summary.methods.base.median, 1.771);
});
