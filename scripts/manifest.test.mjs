import assert from "node:assert/strict";
import { test } from "node:test";
import { readManifest, readReplay } from "../web/manifest.js";

function fixture() {
  const descriptor = {
    id: "demo",
    source: "wiki",
    file: "series/demo-0123456789abcdef.json",
  };
  const benchmark = {
    methods: { fixed: "Fixed" },
    default_method: "fixed",
    thresholds: ["0.98"],
    operating_point: "0.98",
  };
  return {
    schema_version: 2,
    default_series: "demo",
    benchmark,
    series: [descriptor],
    sources: { wiki: "Wikimedia" },
  };
}

test("the manifest accepts an extensible method list and rejects incompatible versions", () => {
  const data = fixture();
  assert.equal(readManifest(data), data);
  assert.throws(() => readManifest({ ...data, schema_version: 3 }), /版本/);
  data.series[0].file = "../index.json";
  assert.throws(() => readManifest(data), /清单/);
});

test("a replay must provide aligned bands for every advertised quantile", () => {
  const {
    series: [descriptor],
    benchmark,
  } = fixture();
  const data = {
    id: "demo",
    source: "wiki",
    t: ["2025-01-01T00:00:00Z"],
    y: [12],
    windows: [],
    methods: {
      fixed: {
        expected: [10],
        bands: { 0.98: { lo: [5], hi: [15], alerts: [] } },
      },
    },
  };
  assert.equal(readReplay(data, descriptor, benchmark), data);
  data.methods.fixed.bands["0.98"].hi = [];
  assert.throws(() => readReplay(data, descriptor, benchmark), /格式/);
});
