import test from "node:test";
import assert from "node:assert/strict";
import {
  horizons,
  parseDays,
  predict,
  reportDays,
  requiredDays,
} from "../src/horizon-model.js";
import { campusReport, campusBranches } from "../src/campus.js";

test("browser forecasts reproduce the frozen Python backtests without target observations", () => {
  for (const h of [1, 7, 30]) {
    for (const s of horizons[h].examples) {
      for (const [method, expected] of Object.entries(s.predictions)) {
        const required = requiredDays(h, method);
        const forecast = predict(s.history.slice(-required), h, method);
        assert.ok(Math.abs(forecast.estimate - expected) < 1e-5);
        assert.ok(
          forecast.lower <= forecast.estimate &&
            forecast.estimate <= forecast.upper,
        );
        assert.equal(predict(s.history.slice(1 - required), h, method), null);
      }
    }
  }
});
test("demand complete daily observations, keep genuine zero days", () => {
  assert.deepEqual(parseDays("0\r\n2\r\n3\n"), [0, 2, 3]);
  for (const v of ["", "1\n\n2", "1,234", "2e5", "1.1", "-1", "1000000000001"])
    assert.equal(parseDays(v), null);
  assert.equal(predict(Array(28).fill(0), 1).estimate, 0);
  assert.equal(predict(Array(30).fill(null), 30), null);
  assert.equal(predict(Array(30).fill(2), 5), null);
  assert.equal(predict(Array(30).fill(2), 7, "invalid"), null);
});
test("outlook accepts closed root daily PV only, rejecting ranks, partial days and gaps", () => {
  const day = 86400000;
  const r = {
    status: "ready",
    metric: "pageviews",
    sourceKind: "wiki",
    bucket: "day",
    url: "https://zh.wikipedia.org/",
    points: Array.from({ length: 30 }, (_, i) => ({ time: day * i, views: i })),
  };
  const now = 29.5 * day;
  assert.equal(reportDays(r, now).days.length, 29);
  for (const change of [
    { metric: "rank" },
    { status: "missing" },
    { bucket: "hour" },
    { url: r.url + "article" },
    { points: r.points.filter((p) => p.views !== 10) },
  ]) {
    assert.equal(reportDays({ ...r, ...change }, now), null);
  }
});
test("annual, daily and cumulative education site disclosures never override their parent", () => {
  const get = (host) => campusReport(new URL("https://" + host));
  assert.equal(get("fudan.edu.cn").facts[0].value, "17,154,484次");
  assert.equal(get("xxgk.fudan.edu.cn").facts[0].value, "173万余人次");
  assert.match(get("xxgk.usst.edu.cn").facts[0].label, /日均/);
  assert.match(get("xxgk.cumt.edu.cn").facts[0].label, /累计/);
  assert.equal(get("www.nankai.edu.cn"), null);
  assert.equal(campusBranches("www.nankai.edu.cn")[0][0], "xxgk.nankai.edu.cn");
});
