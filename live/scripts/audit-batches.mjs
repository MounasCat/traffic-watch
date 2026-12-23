// Offline, exhaustive check. Run after updating any bundled snapshot.
import assert from "node:assert/strict";
import Ajv2020 from "ajv/dist/2020.js";
import { batchHosts, batchReport } from "../src/batch-snapshot.js";
import { analyze, parseAudit } from "../src/lab/analysis.js";
import { evidenceHosts, disclosures } from "../src/disclosures.js";
import { pageviewSnapshot } from "../src/server/estimates.js";
import spec from "../src/server/openapi.json" with { type: "json" };
import publisherSeries from "../src/data/publisher-series.json" with { type: "json" };
import homeSites from "../src/data/small-sites.json" with { type: "json" };
import examples from "../src/data/sitemap-examples.json" with { type: "json" };
import reach from "../src/data/reach-index.json" with { type: "json" };
import sparse from "../src/data/sparse-month.json" with { type: "json" };
import sectors from "../src/data/sectors.json" with { type: "json" };
import dap from "../src/data/dap.json" with { type: "json" };

const doc = "https://example.org/openapi.json";
const validator = new Ajv2020({
  allowUnionTypes: true,
  keywords: ["components"],
  formats: { date: /^\d{4}-\d\d-\d\d$/ },
}).addSchema({ components: spec.components }, doc);
const valid = validator.getSchema(doc + "#/components/schemas/BatchResponse");
const names = [
  ...new Set([
    ...Object.keys(reach.rows),
    ...Object.keys(dap.hosts),
    ...Object.keys(sparse.hosts),
    ...sectors.published.flatMap((r) => r.domains),
    ...evidenceHosts,
    ...Object.keys(examples),
    ...Object.keys(homeSites),
    ...Object.keys(publisherSeries),
    ...disclosures.flatMap((r) => r.hosts ?? []),
  ]),
].sort();

const totals = { measured: 0, estimated: 0, unavailable: 0 };
const limit = spec.components.schemas.BatchInput.properties.urls.maxItems;
let batches = 0;
for (let i = 0; i < names.length; i += limit) {
  const hosts = batchHosts(names.slice(i, i + limit));
  const data = batchReport(hosts, pageviewSnapshot);
  assert.ok(valid({ apiVersion: "v1", data }), JSON.stringify(valid.errors));
  assert.equal(data.uniqueHosts, hosts.length);
  // Verify the client with every public result, including broad intervals,
  // aliased publishers and observations that can never count as model hits.
  const audit = analyze(parseAudit(hosts.join("\n")), data.items);
  assert.deepEqual(audit.counts, { sites: hosts.length, ...data.counts });
  assert.equal(audit.groups.length, 0);
  assert.equal(audit.comparisons.length, data.comparisons.length);
  assert.ok(
    audit.records.every(
      (r) => r.factor === null && r.hit === null && r.inside === null,
    ),
  );
  for (const [status, n] of Object.entries(data.counts)) totals[status] += n;
  for (const [index, item] of data.items.entries()) {
    assert.equal(new URL(item.url).hostname, hosts[index]);
    if (item.status === "unavailable")
      assert.ok(
        !item.observation && item.estimates.length === 0 && item.reason,
      );
    for (const row of item.estimates) {
      if (
        row.flags.includes("wide-interval") ||
        row.flags.includes("interval-only")
      )
        assert.equal(row.value, null);
      if (row.value !== null)
        assert.ok(row.low <= row.value && row.value <= row.high);
    }
  }
  for (const { status, basis, model, period, entries } of data.comparisons) {
    const seen = new Set();
    for (const [position, { index, value }] of entries.entries()) {
      const item = data.items[index];
      assert.equal(status, item.status);
      const r =
        item.observation ??
        item.estimates.find((e) => e.basis === basis && e.model === model);
      assert.equal(r.source ?? r.basis, basis);
      assert.deepEqual(r.period, period);
      assert.equal(r.value, value);
      if (r.hosts) assert.equal(r.hosts.length, 1);
      if (r.flags) assert.deepEqual(r.flags, []);
      const identity = r.hosts?.[0] ?? item.domain;
      assert.ok(!seen.has(identity));
      seen.add(identity);
      if (position) assert.ok(entries[position - 1].value >= value);
    }
  }
  batches++;
}
assert.equal(
  Object.values(totals).reduce((a, b) => a + b, 0),
  names.length,
);
console.log(JSON.stringify({ hosts: names.length, batches, ...totals }));
