import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { batchHosts, batchReport } from "../src/batch-snapshot.js";
import { snapshotRows } from "../src/batch-export.js";
import { csvText } from "../src/export.js";
import { pageviewSnapshot } from "../src/server/estimates.js";
import { Problem } from "../src/public-url.js";

const hosts = [
  "www.nasa.gov",
  "www.nih.gov",
  "example.org",
  "lemonde.fr",
  "www.lemonde.fr",
  "blog.diqigan.cn",
  "www.nasa.gov",
];
test("exact inputs are normalized once, aliases remain distinct and repeated snapshots cost one lookup", () => {
  const names = batchHosts([
    "HTTPS://WWW.NASA.GOV./?private=x",
    "http://www.nasa.gov#anchor",
    "www.nih.gov",
    "bücher.de",
  ]);
  assert.deepEqual(names, [
    "www.nasa.gov",
    "www.nasa.gov",
    "www.nih.gov",
    "xn--bcher-kva.de",
  ]);
  let calls = 0;
  const batch = batchReport(names, (url) => {
    calls++;
    return pageviewSnapshot(url);
  });
  assert.equal(calls, 3);
  assert.equal(batch.items.length, 4);
  assert.equal(batch.items[0], batch.items[1]);
  assert.equal(batch.counts.measured, 2);
  assert.doesNotMatch(JSON.stringify(batch), /private|anchor/);
  for (const urls of [
    [],
    Array(21).fill("site.com"),
    [null],
    ["localhost"],
    ["http://user:pass@example.com"],
    ["ftp://www.nasa.gov"],
    ["www.nih.gov/a"],
    ["www.nih.gov:8080"],
    ["127.0.0.1"],
  ])
    assert.throws(() => batchHosts(urls), Problem);
});

test("comparison groups have like-for-like measurements, stable ties and no repeated publisher", () => {
  const data = batchReport(hosts, pageviewSnapshot);
  assert.deepEqual(data.counts, { measured: 4, estimated: 1, unavailable: 1 });
  assert.equal(data.comparisons.length, 1);
  const [group] = data.comparisons;
  assert.equal(group.status, "measured");
  assert.equal(group.basis, "DAP");
  assert.equal(group.period.kind, "rolling-30d");
  assert.deepEqual(group.entries.map((e) => e.index).sort(), [0, 1]);
  assert.ok(group.entries[0].value >= group.entries[1].value);
  const sample = pageviewSnapshot(new URL("https://blog.diqigan.cn/"));
  const variants = [
    "first",
    "older",
    "same",
    "hidden",
    "flag",
    "model",
    "basis",
    "alias",
  ];
  const synthetic = batchReport(
    variants.map((k) => k + ".org"),
    (url) => {
      const row = structuredClone(sample);
      row.url = url.href;
      row.domain = url.hostname === "alias.org" ? "first.org" : url.hostname;
      const e = row.estimates[0];
      if (row.domain === "older.org") e.period.start = "2026-10-01";
      if (row.domain === "hidden.org") e.value = null;
      if (row.domain === "flag.org") e.flags.push("atypical");
      if (row.domain === "model.org") e.model = "regional";
      if (row.domain === "basis.org") e.basis = "fr-publishers";
      return row;
    },
  );
  assert.equal(synthetic.comparisons.length, 1);
  assert.deepEqual(
    synthetic.comparisons[0].entries.map((e) => e.index),
    [0, 2],
  );
  const multi = batchReport(["x.org", "y.org"], (url) => {
    const item = structuredClone(data.items[0]);
    item.observation.hosts = [url.hostname, "extra.org"];
    return item;
  });
  assert.deepEqual(multi.comparisons, []);
});

test("offline CLI preserves order, sources, blanks and zeroes without reflecting rejected inputs", () => {
  const run = (input, ...args) =>
    spawnSync(
      process.execPath,
      [
        fileURLToPath(new URL("../scripts/batch.mjs", import.meta.url)),
        ...args,
      ],
      { input, encoding: "utf8", maxBuffer: 3000000 },
    );
  const text = hosts.join("\r\n");
  const json = run(text);
  assert.equal(json.status, 0, json.stderr);
  assert.deepEqual(
    JSON.parse(json.stdout),
    batchReport(hosts, pageviewSnapshot),
  );
  const csv = run(text, "--csv");
  assert.equal(csv.status, 0, csv.stderr);
  assert.match(csv.stdout, /^\ufeff"index","host","scope","status"/);
  assert.match(csv.stdout, /"blog.diqigan.cn".*"3269","524","11862"/);
  assert.match(csv.stdout, /"unavailable".*"insufficient-signals"/);
  const bad = run("www.nasa.gov\nhttps://hidden:secret@not-a-public-host/");
  assert.equal(bad.status, 1);
  assert.equal(bad.stdout, "");
  assert.doesNotMatch(bad.stderr, /secret|hidden|public-host/);
  assert.match(bad.stderr, /position 2/);
  const sample = structuredClone(
    pageviewSnapshot(new URL("https://www.nih.gov/")),
  );
  sample.observation.value = 0;
  sample.observation.source = "=1+1";
  const escaped = csvText(snapshotRows([sample]));
  assert.match(escaped, /"'=1\+1"/);
  assert.match(escaped, /"0"/);
});
