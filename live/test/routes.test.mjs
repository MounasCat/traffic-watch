import assert from "node:assert/strict";
import test from "node:test";
import worker from "../dist/server/index.js";
import { comparisonRows } from "../src/workspace/export-rows.js";
import { siteSummary } from "../src/workspace/metrics.js";
import { body } from "../src/server/http.js";

const request = (path, options = {}) =>
  new Request("https://test.invalid" + path, options);
const post = (path, data) =>
  request(path, {
    method: "POST",
    headers: { "content-type": "application/json; charset=utf-8" },
    body: JSON.stringify(data),
  });

test("built assets and deep links support HEAD without recording a pageview", async () => {
  for (const path of [
    "/",
    "/lookup/example.com",
    "/traffic.css",
    "/traffic.js",
    "/tracker.js",
    "/theme.js",
    "/style.css",
  ]) {
    const head = await worker.fetch(request(path, { method: "HEAD" }), {});
    assert.equal(head.status, 200, path);
    assert.equal(await head.text(), "");
    assert.ok(head.headers.get("content-security-policy"));
    if (!path.includes(".js") && !path.endsWith(".css")) continue;
    const actual = await worker.fetch(request(path), {});
    assert.equal(
      actual.headers.get("content-type"),
      head.headers.get("content-type"),
    );
    assert.ok((await actual.text()).length > 50);
  }
  assert.equal((await worker.fetch(request("/missing.js"), {})).status, 404);
});

test("both query adapters reject invalid input before accessing a provider", async () => {
  const rest = await worker.fetch(post("/api/traffic", { url: "" }), {});
  assert.equal(rest.status, 400);
  const rpc = await worker.fetch(
    post("/mcp", {
      jsonrpc: "2.0",
      id: 37,
      method: "tools/call",
      params: { name: "query_traffic", arguments: { url: "" } },
    }),
    {},
  );
  const { id, result } = await rpc.json();
  assert.equal(id, 37);
  assert.equal(result.isError, true);
  assert.equal(result.content[0].text, (await rest.json()).error);
});

test("request limits count UTF-8 bytes and manual jobs never accept arbitrary targets", async () => {
  await assert.rejects(body(post("/api/traffic", { url: "测".repeat(1500) })), {
    status: 413,
  });
  for (const path of ["/api/updates/refresh", "/api/ranks/refresh"]) {
    const response = await worker.fetch(post(path, { url: "example.com" }), {});
    assert.equal(response.status, 400);
  }
});

test("comparison exports keep DAP dates, counts, missing sites and zero values distinct", () => {
  const first = siteSummary("https://www.nasa.gov/", null);
  first.rolling = [
    { start: "2026-11-11", end: "2026-12-10", views: 23, visits: 12 },
  ];
  first.daily = [{ time: Date.UTC(2026, 11, 10), views: 0 }];
  const second = siteSummary("https://example.com/", null);
  const rows = comparisonRows([first, second]);
  assert.deepEqual(
    rows.slice(1).map((row) => row[5]),
    [0, 12, 23, ""],
  );
  assert.deepEqual(rows[3].slice(3, 7), [
    "30 天 PV",
    "2026-12-10",
    23,
    "2026-11-11",
  ]);
  assert.equal(rows.at(-1)[3], "暂无数据");
});
