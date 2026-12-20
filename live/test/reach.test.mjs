import assert from "node:assert/strict";
import test from "node:test";
import { parseHTML } from "linkedom";
import study from "./fixtures/reach-results.json" with { type: "json" };
import { domainReach } from "../src/reach.js";
import { showReach } from "../src/reach-view.js";
import { campusReport, campuses } from "../src/campus.js";
import { selectReports } from "../src/report-order.js";

const query = (h) => domainReach(new URL("https://" + h));
test("CV+ and reference names reproduce Python across the two source groups", () => {
  for (const [h, checks] of Object.entries(study.checks)) {
    const items = query(h).scenarios;
    for (const [key, { values, peers, near }] of Object.entries(checks)) {
      const row = items.find((s) => s.key === key);
      assert.equal(!!row, near);
      if (!near) continue;
      const [point, lo, hi] = values;
      assert.deepEqual(
        [row.estimate, row.low, row.high],
        [Math.round(point), Math.floor(lo), Math.ceil(hi)],
      );
      assert.deepEqual(
        row.peers.map((p) => p.name),
        peers,
      );
    }
  }
});
test("domain summaries keep missing months distinct from zero and reject page paths", () => {
  const item = query("www.suda.edu.cn");
  assert.deepEqual(item.weights, [0, 0, 1, 1, 0, 0]);
  assert.equal(item.tier, null);
  assert.equal(item.university.position, 47);
  assert.equal(item.scenarios, undefined);
  for (const input of [
    "www.suda.edu.cn/path",
    "other.suda.edu.cn",
    "suda.edu.cn.invalid",
    "suda.edu.cn?tab=x",
    "suda.edu.cn:444",
    "user@suda.edu.cn",
  ])
    assert.equal(query(input), null);
  assert.ok(query("www.edu.cn"));
  assert.equal(query("lemonde.fr").scenarios, undefined);
  assert.equal(query("www.nasa.gov").scenarios, undefined);
});
test("report changes do not expose wide point values or override disclosed statistics", () => {
  const { document } = parseHTML('<aside id="reach"></aside>');
  const panel = document.getElementById("reach");
  const reach = query("36kr.com");
  assert.equal(
    selectReports({ reach }, [{ source: "test", metric: "rank" }]).reach,
    reach,
  );
  showReach(document, reach, false);
  assert.match(panel.textContent, /2,184,848 PV/);
  assert.match(panel.textContent, /区间过宽/);
  assert.doesNotMatch(panel.textContent, /2,584,340 PV/);
  showReach(document, reach, true);
  assert.equal(panel.querySelectorAll(".reach-case").length, 0);
  showReach(document, null, false);
  assert.equal(panel.textContent, "");
  assert.equal(panel.hidden, true);
});
test("combined click counts and partial section counts never become school-wide PV", () => {
  assert.equal(campusReport(new URL("https://www.ncut.edu.cn/")), null);
  assert.equal(
    campuses.filter((r) => r.joint && r.host === "www.ncut.edu.cn").length,
    2,
  );
  const report = campusReport(new URL("https://xxgk.gzucm.edu.cn/"));
  assert.match(report.facts[1].value, /仅学校基本信息栏目/);
  assert.match(report.disclosures[1].period, /缺 2022/);
});
