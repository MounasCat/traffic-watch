import test from "node:test";
import assert from "node:assert/strict";
import { auditedMonth, publication } from "../src/sector-report.js";
import { campusReport, campuses } from "../src/campus.js";
import { selectReports } from "../src/report-order.js";
import { fromVisits } from "../src/pv-panel.js";
import data from "../src/data/sectors.json" with { type: "json" };

test("ACPM monthly totals never become daily or subdomain traffic", () => {
  const now = Date.parse("2026-12-17T06:37:00Z");
  const url = new URL("https://www.lemonde.fr/");
  const month = auditedMonth(url, now);
  assert.equal(month.facts[0].value, 323007866);
  assert.equal(month.points.length, 0);
  assert.equal(month.periodStart, "2026-11-01");
  assert.equal(auditedMonth(url, Date.parse("2026-11-02")), null);
  assert.equal(auditedMonth(url, NaN), null);
  assert.deepEqual(
    month.facts,
    auditedMonth(new URL("https://lemonde.fr/"), now).facts,
  );
  for (const host of [
    "ouest-france.fr",
    "example.lemonde.fr",
    "lemonde.fr/article",
    "fakelemonde.fr",
    "lemonde.fr.invalid",
    "ampproject.org",
  ]) {
    assert.equal(auditedMonth(new URL("https://" + host), now), null);
  }
  assert.equal(
    publication(new URL("https://ouest-france.fr")).domains.length,
    3,
  );
  assert.equal(publication(new URL("https://ampproject.org")), null);
  const live = { source: "Direct", metric: "pageviews" };
  assert.equal(
    selectReports({ sources: [] }, [month, live]).source,
    live.source,
  );
  assert.equal(
    selectReports({ sources: [] }, [{ metric: "rank", source: "rank" }, month])
      .source,
    month.source,
  );
});
test("Joint campus figures remain separate from the main campus", () => {
  const joint = campuses.filter((r) => r.joint);
  assert.equal(joint.length, 5);
  for (const row of joint) {
    assert.match(row.scope, /合计/);
    assert.equal(campusReport(new URL("https://" + row.host)), null);
  }
});
test("Calibrated French depth models respect support and actual depth overrides", () => {
  for (const key of ["pro", "gp"]) {
    const r = data.converters[key];
    assert.equal(fromVisits(r.min - 1, null, key), null);
    assert.equal(fromVisits(r.max + 1, null, key), null);
    assert.deepEqual(fromVisits(100, 3, key), { estimate: 300 });
    for (const n of [r.min, 100000, 1000000, r.max]) {
      const prediction = fromVisits(n, null, key);
      assert.ok(
        n <= prediction.lower &&
          prediction.lower <= prediction.estimate &&
          prediction.estimate <= prediction.upper,
      );
      assert.equal(prediction.estimate, Math.round(n * prediction.depth));
      assert.equal(
        prediction.upper,
        Math.ceil(n * prediction.depth * Math.exp(r.radius)),
      );
    }
  }
  assert.equal(fromVisits(10000, null, "constructor"), null);
});
