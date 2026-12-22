// Recreate what was eligible for display before the V25 supplement. A county
// point hidden by the product is never a successful or failed point prediction.
import reviewed from "../src/data/cn-reviewed.json" with { type: "json" };
import { priorForecasts } from "../src/domestic.js";
import { annualRows } from "../src/cn-reports.js";

const prior = priorForecasts();
const records = [];
for (const row of reviewed) {
  const host = row.host.replace(/^www\./, "");
  const f = prior[host];
  if (!f || f.year !== row.year) continue;
  const history = annualRows(host).find(([year]) => year < f.year);
  if (
    f.site &&
    (f.site !== row.site ||
      history?.[0] !== f.year - 1 ||
      history[1] !== (f.baseline ?? f.estimate) ||
      history[5] !== f.site)
  )
    throw Error("Mismatched baseline for " + host);
  const estimate = !f.site && f.group === "county" ? null : f.estimate;
  records.push({
    host,
    year: row.year,
    actual: row.pv,
    estimate,
    factor:
      estimate === null ? null : Math.max(estimate / row.pv, row.pv / estimate),
    covered: f.lower <= row.pv && row.pv <= f.upper,
    lower: f.lower,
    upper: f.upper,
    source: row.url,
  });
}
const factors = records
  .map((r) => r.factor)
  .filter((x) => x !== null)
  .sort((a, b) => a - b);
const n = factors.length;
if (!n) throw Error("No point forecasts");
const summary = {
  reports: reviewed.length,
  previouslyForecast: records.length,
  intervalsCovered: records.filter((r) => r.covered).length,
  points: n,
  under1_8: factors.filter((f) => f < 1.8).length,
  median: (factors[(n - 1) >> 1] + factors[n >> 1]) / 2,
  p90: factors[Math.ceil(n * 0.9) - 1],
  max: factors.at(-1),
};
console.log(
  JSON.stringify(
    process.argv.includes("--details") ? { summary, records } : summary,
    null,
    2,
  ),
);
