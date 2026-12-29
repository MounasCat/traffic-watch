import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import test from "node:test";
import Ajv2020 from "ajv/dist/2020.js";
import { checkDeployment } from "../scripts/check-deployment.mjs";
import worker from "../dist/server/index.js";
import { runtime, Response as EdgeResponse } from "../scripts/runtime.mjs";
import document from "../src/server/openapi.json" with { type: "json" };
import { summarize } from "../src/traffic.js";
import { trafficResponse } from "../src/server/reports.js";

const origin = "https://watch.example.org";
const path = "/api/v1";
const specId = origin + path + "/openapi.json";
// Resolve the same $refs a generated client consumes, not a second, looser
// copy of the schema. Unexpected private fields also fail this contract.
const validator = new Ajv2020({
  allowUnionTypes: true,
  keywords: ["components"],
  formats: { date: /^\d{4}-\d\d-\d\d$/ },
}).addSchema({ components: document.components }, specId);
function checkSchema(name, value) {
  const validate = validator.getSchema(specId + "#/components/schemas/" + name);
  assert.ok(validate(value), JSON.stringify(validate.errors));
}
const call = (suffix, options, env = {}) =>
  worker.fetch(new Request(origin + path + suffix, options), env);
const post = (data, type = "application/json") => ({
  method: "POST",
  headers: { "Content-Type": type },
  body: typeof data === "string" ? data : JSON.stringify(data),
});
async function failure(response, status, code) {
  assert.equal(response.status, status);
  const result = await response.json();
  checkSchema("Error", result);
  assert.equal(result.error.code, code);
  assert.ok(result.error.requestId);
  assert.equal(result.error.requestId, response.headers.get("x-request-id"));
  assert.equal(response.headers.get("access-control-allow-origin"), "*");
  return result;
}

test("OpenAPI, method negotiation and CORS are scoped to the public routes", async () => {
  const spec = await call("/openapi.json");
  assert.deepEqual(await spec.json(), document);
  for (const resource of ["traffic", "estimates", "history", "structure"]) {
    for (const verb of ["get", "post"]) {
      const op = document.paths[path + "/" + resource][verb];
      assert.ok(op.operationId);
      for (const response of Object.values(op.responses))
        assert.ok(
          document.components.responses[response.$ref.split("/").at(-1)],
        );
    }
    const preflight = await call("/" + resource, { method: "OPTIONS" });
    assert.equal(preflight.status, 204);
    assert.equal(
      preflight.headers.get("access-control-allow-methods"),
      "GET, POST, OPTIONS",
    );
    assert.equal(
      preflight.headers.get("access-control-allow-credentials"),
      null,
    );
  }
  const head = await call("/openapi.json", { method: "HEAD" });
  assert.equal(head.status, 200);
  assert.equal(await head.text(), "");
  const wrong = await call("/traffic", { method: "PATCH" });
  assert.equal(wrong.headers.get("allow"), "GET, POST, OPTIONS");
  await failure(wrong, 405, "method_not_allowed");
  await failure(await call("/watch"), 404, "not_found");
  const old = await worker.fetch(
    new Request(origin + "/api/watch", { method: "OPTIONS" }),
    {},
  );
  assert.equal(old.headers.get("access-control-allow-origin"), null);
});

test("invalid input is rejected before a query can charge D1 or contact providers", async () => {
  for (const [suffix, opts] of [
    ["/estimates?url=example.org/article"],
    ["/traffic?url=localhost"],
    ["/traffic?url=https://user@example.net"],
    ["/traffic?url=example.com&url=example.org"],
    ["/traffic?url=example.org&scope=unknown"],
    ["/traffic?url=example.org&extra=true"],
    ["/estimates?url=v2ex.com&scope=all"],
    ["/traffic", post("{")],
    ["/traffic", post({ url: 1 })],
    ["/traffic", post([])],
    ["/traffic", post("null")],
    ["/traffic?url=a.org", post({ url: "b.org" })],
    ["/traffic", post({ url: "a.org", scope: null })],
    ["/traffic", post({ url: "a.org", debug: true })],
    ["/traffic", post({ url: "a.org?" + "x".repeat(512) })],
  ])
    await failure(await call(suffix, opts), 400, "invalid_request");
  await failure(
    await call("/traffic", post({ url: "a.org" }, "application/jsonp")),
    415,
    "unsupported_media_type",
  );
  await failure(
    await call("/traffic", post({ url: "测".repeat(1500) })),
    413,
    "payload_too_large",
  );
});

test("an accepted estimate consumes exactly one shared query reservation", async () => {
  let reservations = 0;
  const DB = {
    prepare() {
      return {
        bind(shared, limit, client, cap) {
          assert.match(shared, /^api:query:/);
          assert.ok(client.startsWith(shared + ":"));
          assert.equal(cap, 60);
          assert.equal(limit, 600);
          reservations++;
          return {
            all: async () => ({
              results: [
                { bucket: shared, count: 2 },
                { bucket: client, count: 2 },
              ],
            }),
          };
        },
      };
    },
  };
  const response = await call("/estimates?url=v2ex.com", {}, { DB });
  assert.equal(response.status, 200);
  assert.equal(reservations, 1);
});

test("rate limits carry a retry delay and unexpected failures disclose no secrets", async (t) => {
  const limited = {
    prepare: () => ({ bind: () => ({ all: async () => ({ results: [] }) }) }),
  };
  for (const route of ["/traffic", "/estimates"]) {
    const response = await call(
      route + "?url=example.org",
      {},
      { DB: limited },
    );
    const wait = Number(response.headers.get("Retry-After"));
    assert.ok(wait > 0 && wait <= 60);
    await failure(response, 429, "rate_limited");
  }
  const log = t.mock.method(console, "error", () => {});
  const DB = {
    prepare() {
      throw new Error("private-deployment-value");
    },
  };
  const result = await failure(
    await call("/estimates?url=example.org", {}, { DB }),
    500,
    "internal_error",
  );
  assert.doesNotMatch(
    JSON.stringify([result, log.mock.calls[0].arguments]),
    /private-deployment-value/,
  );
});

test("a stable projection retains zero and missing values but drops diagnostics", () => {
  const result = trafficResponse(
    {
      targetUrl: "https://example.com/",
      sources: [
        { source: "one", status: "ready", requestError: "private" },
        { source: "two", status: "unavailable" },
      ],
      reports: [
        {
          metric: "visits",
          source: "one",
          sourceKind: "platform",
          url: "https://example.com/",
          secret: "private",
          points: [{ time: 1000, views: 0, private: true }],
          facts: [{ label: "test", value: null, unit: "PV", private: true }],
        },
      ],
    },
    "traffic",
  );
  checkSchema("TrafficResponse", { apiVersion: "v1", data: result });
  assert.equal(result.status, "partial");
  assert.equal(result.reports[0].points[0].value, 0);
  assert.equal(result.reports[0].facts[0].value, null);
  assert.doesNotMatch(JSON.stringify(result), /private/);
  for (const [sourceStatus, status] of [
    ["unavailable", "unavailable"],
    ["missing", "empty"],
  ])
    assert.equal(
      trafficResponse(
        { sources: [{ source: "a", status: sourceStatus }], reports: [] },
        "all",
      ).status,
      status,
    );
});

test("PV anomalies use the last completed bucket and never apply to visits", () => {
  const now = Date.UTC(2026, 11, 20, 12);
  const points = Array.from({ length: 8 }, (_, i) => ({
    time: now - 3600000 - (7 - i) * 86400000,
    views: i === 7 ? 500 : 10,
  }));
  points.push({ time: now, views: 0 });
  const report = {
    source: "test",
    sourceKind: "first-party",
    url: "https://example.org/",
    points,
    summary: summarize(points, "hour", now),
  };
  const { reports } = trafficResponse(
    {
      sources: [],
      targetUrl: report.url,
      reports: ["pageviews", "visits"].map((metric) => ({ ...report, metric })),
    },
    "traffic",
  );
  assert.equal(reports[0].anomaly.time, now - 3600000);
  assert.equal(reports[0].anomaly.direction, "up");
  assert.equal(reports[1].anomaly, null);
});

test("deployment checks reject credentials, paths, redirects and HTML fallbacks", async () => {
  for (const url of [
    "https://user@watch.test",
    "http://watch.test",
    origin + "/en",
    origin + "/?t=1",
  ]) {
    await assert.rejects(checkDeployment(url, assert.fail), /HTTPS origin/);
  }
  await assert.rejects(
    checkDeployment("http://localhost:3000", async (url, init) => {
      assert.equal(init.redirect, "manual");
      return Response.redirect(origin);
    }),
    /HTTP 302/,
  );
  await assert.rejects(
    checkDeployment(origin, async () => new Response("<html></html>")),
    /expected application\/json/,
  );
});

test("the bundled Worker serves measured PV, safe estimates and scoped live reports", async (t) => {
  const outbound = [];
  const mf = runtime("public-api", {
    outboundService: async (req) => {
      outbound.push(new URL(req.url).hostname);
      return new EdgeResponse(null, { status: 404 });
    },
  });
  t.after(() => mf.dispose());
  const db = await mf.getD1Database("DB");
  const migrations = new URL("../drizzle/", import.meta.url);
  for (const file of (await readdir(migrations))
    .filter((f) => f.endsWith(".sql"))
    .sort()) {
    const sql = await readFile(new URL(file, migrations), "utf8");
    for (const stmt of sql.split("--> statement-breakpoint"))
      await db.prepare(stmt).run();
  }
  async function get(suffix, init) {
    const res = await mf.dispatchFetch(origin + path + suffix, init);
    const json = await res.json();
    assert.equal(res.status, 200, JSON.stringify(json).slice(0, 180));
    checkSchema(
      suffix.startsWith("/estimates") ? "SnapshotResponse" : "TrafficResponse",
      json,
    );
    return json.data;
  }
  const byHost = (host) => get("/estimates?url=" + encodeURIComponent(host));
  const cn = await byHost("www.pengs.top");
  assert.equal(cn.status, "measured");
  assert.equal(cn.observation.value, 2301);
  assert.deepEqual(cn.estimates, []);
  assert.deepEqual(cn.observation.hosts, ["pengs.top", "www.pengs.top"]);
  assert.equal((await byHost("lemonde.fr")).observation.source, "ACPM");
  assert.equal(
    (await byHost("www.nasa.gov")).observation.period.kind,
    "rolling-30d",
  );
  assert.equal((await byHost("ouest-france.fr")).reason, "group-only");
  assert.equal((await byHost("unknown-host-99.org")).status, "unavailable");
  assert.equal((await byHost("www.hoa.moe")).observation, null);
  assert.equal((await byHost("blog.diqigan.cn")).estimates[0].value, 3269);
  assert.equal((await byHost("ahjzu.edu.cn")).estimates[0].value, null);
  const wide = (await byHost("36kr.com")).estimates.find((s) =>
    s.flags.includes("wide-interval"),
  );
  assert.equal(wide.value, null);
  const sample = await byHost("v2ex.com");
  assert.equal(
    sample.estimates.find((r) => r.model === "compact").value,
    29205639,
  );
  assert.deepEqual(
    await get(
      "/estimates",
      post(
        { url: "https://v2ex.com/?tag=private#test" },
        "Application/JSON; charset=UTF-8",
      ),
    ),
    sample,
  );
  assert.equal(outbound.length, 0);
  const usage = await db
    .prepare(
      "SELECT sum(count) as used FROM request_budget WHERE bucket LIKE 'api:query:%'",
    )
    .first();
  // At a UTC minute boundary D1 expires the previous window, so only the
  // individual and shared counters from the latest window are guaranteed.
  assert.ok(usage.used >= 2 && usage.used <= 22);
  assert.equal(usage.used % 2, 0);
  await checkDeployment(origin, (url, init) => mf.dispatchFetch(url, init));
  assert.equal(outbound.length, 0);
  const dashboardReport = async (options) => {
    const response = await mf.dispatchFetch(
      origin + "/api/traffic",
      post({ url: "gorpeln.top", scope: "traffic", ...options }),
    );
    assert.equal(response.status, 200);
    return response.json();
  };
  const history = await dashboardReport({ includeHistory: true });
  assert.equal(history.monthlyHistory.months.length, 13);
  assert.equal(history.monthlyHistory.months[0].value, 793);
  for (const options of [
    {},
    { includeHistory: "true" },
    { includeHistory: true, scope: "references" },
    { includeHistory: true, url: "gorpeln.top/article" },
  ]) {
    assert.ok(!Object.hasOwn(await dashboardReport(options), "monthlyHistory"));
  }
  const traffic = await get("/traffic?url=www.suzhou.gov.cn&scope=traffic");
  const annual = traffic.reports.find((r) => r.metric === "annual-pv");
  assert.equal(annual.years.find((r) => r.year === 2025).pageviews, 19519093);
  assert.ok(!traffic.sources.some((s) => s.source === "Tranco"));
  const ref = await get(
    "/traffic",
    post({ url: "www.suda.edu.cn", scope: "references" }),
  );
  assert.equal(ref.scope, "references");
  assert.ok(ref.sources.some((s) => s.source === "Tranco"));
  assert.ok(!ref.sources.some((s) => s.source === "Similarweb API"));
  const all = await get("/traffic?url=www.nasa.gov");
  assert.equal(all.scope, "all");
  assert.ok(all.reports.some((r) => r.windows.length > 0));
  assert.ok(outbound.length > 0);
});

test("batch endpoint validates every item before I/O and accepts POST only", async () => {
  const path = "/estimates/batch";
  const allow = await call(path, { method: "OPTIONS" });
  assert.equal(
    allow.headers.get("Access-Control-Allow-Methods"),
    "POST, OPTIONS",
  );
  const get = await call(path);
  assert.equal(get.headers.get("Allow"), "POST, OPTIONS");
  await failure(get, 405, "method_not_allowed");
  const inputs = [
    {},
    null,
    [],
    { urls: [] },
    { urls: Array(21).fill("www.nasa.gov") },
    { urls: ["www.nasa.gov", "http://private:password@www.nih.gov/"] },
    { urls: ["www.nasa.gov", false] },
    { urls: ["www.nasa.gov", "example.org/post"] },
    { urls: ["www.nih.gov"], extra: true },
  ];
  for (const input of inputs) {
    const error = await failure(
      await call(path, post(input)),
      400,
      "invalid_request",
    );
    assert.doesNotMatch(JSON.stringify(error), /private|password|nasa|nih/);
  }
  await failure(
    await call(path + "?url=site.org", post({ urls: ["example.org"] })),
    400,
    "invalid_request",
  );
  await failure(
    await call(path, post({ urls: ["site.org"] }, "text/plain")),
    415,
    "unsupported_media_type",
  );
  await failure(
    await call(
      path,
      post({ urls: Array(10).fill("site.org?" + "x".repeat(420)) }),
    ),
    413,
    "payload_too_large",
  );
});

test("batch contracts reuse snapshots, return every item, and count only unique hosts", async (t) => {
  const body = {
    urls: [
      "www.nasa.gov",
      "http://www.nasa.gov./?redact=me",
      "www.nih.gov",
      "example.org",
      "blog.diqigan.cn",
      "v2ex.com",
    ],
  };
  checkSchema("BatchInput", body);
  const schema = document.paths["/api/v1/estimates/batch"].post;
  assert.equal(schema.operationId, "comparePageviews");
  assert.equal(
    schema.responses["200"].$ref,
    "#/components/responses/BatchResponse",
  );
  assert.deepEqual(Object.keys(document.paths["/api/v1/estimates/batch"]), [
    "post",
  ]);
  let debits = 0;
  const DB = {
    prepare() {
      return {
        bind(shared, limit, client, cap, expiry, cost, needed) {
          assert.equal(cost, 5);
          assert.equal(needed, cost);
          assert.equal(limit, 600);
          assert.equal(cap, 60);
          debits++;
          return {
            all: async () => ({
              results: [
                { bucket: shared, count: 10 },
                { bucket: client, count: 10 },
              ],
            }),
          };
        },
      };
    },
  };
  const network = t.mock.method(globalThis, "fetch", async () => {
    throw Error("unexpected network request");
  });
  const res = await call("/estimates/batch", post(body), { DB });
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("Access-Control-Allow-Origin"), "*");
  const result = await res.json();
  checkSchema("BatchResponse", result);
  const { items, comparisons, requested, uniqueHosts, counts } = result.data;
  assert.equal(debits, 1);
  assert.equal(network.mock.callCount(), 0);
  assert.equal(requested, 6);
  assert.equal(uniqueHosts, 5);
  assert.equal(items.length, 6);
  assert.deepEqual(items[0], items[1]);
  assert.deepEqual(counts, { measured: 2, estimated: 2, unavailable: 1 });
  assert.equal(comparisons.length, 1);
  assert.equal(comparisons[0].basis, "DAP");
  assert.doesNotMatch(JSON.stringify(result), /redact/);
  const rpc = await worker.fetch(
    new Request(
      origin + "/mcp",
      post({
        jsonrpc: "2.0",
        id: 3,
        method: "tools/call",
        params: { name: "compare_pageviews", arguments: body },
      }),
    ),
    { DB },
  );
  const response = await rpc.json();
  assert.deepEqual(response.result.structuredContent, result.data);
  assert.deepEqual(JSON.parse(response.result.content[0].text), result.data);
  assert.equal(debits, 2);
});

test("published structure snapshots use exact hosts and no live requests", async (t) => {
  const source = await import("../src/blind/snapshot.js");
  const { mcp } = await import("../src/server/mcp.js");
  const { default: catalog } = await import("../src/data/cold-catalog.json", {
    with: { type: "json" },
  });
  const network = t.mock.method(globalThis, "fetch", () => {
    throw Error("Unexpected outbound request");
  });
  let reservations = 0;
  const env = {
    DB: {
      prepare() {
        return {
          bind(shared, limit, client, cap) {
            assert.match(shared, /^api:query:/);
            assert.equal(cap, 60);
            assert.equal(limit, 600);
            reservations++;
            return {
              all: async () => ({
                results: [
                  { bucket: shared, count: 2 },
                  { bucket: client, count: 2 },
                ],
              }),
            };
          },
        };
      },
    },
  };
  for (const host of Object.keys(catalog.sites)) {
    checkSchema("StructureResponse", {
      apiVersion: "v1",
      data: source.structureSnapshot(host),
    });
  }
  for (const [url, status] of [
    ["https://AMEOW.xyz./", "estimated"],
    ["b.ncii.cn", "estimated"],
    ["blog.aiheadn.cn", "estimated"],
    ["dorck.cn", "estimated"],
    ["foldcraftlauncher.cn", "estimated"],
    ["uni-halo.925i.cn", "estimated"],
    ["catsmind.cn", "abstained"],
    ["www.ameow.xyz", "unavailable"],
  ]) {
    const data = source.structureSnapshot(url);
    assert.equal(data.status, status);
    if (url === "dorck.cn") {
      assert.equal(data.provenance, "replay");
      assert.match(data.sourceUrl, /\/small-snapshot\.json$/);
    }
    if (url === "blog.aiheadn.cn") {
      assert.equal(data.inventory.model, "v41-inventory");
      assert.equal(data.inventory.value, 1199);
      assert.equal(data.inventory.method, "archive");
      assert.equal(data.inventory.articles, 26);
      assert.match(data.inventory.sourceUrl, /cold-inventory-owners[.]json$/);
    }
    if (url === "b.ncii.cn") {
      assert.equal(data.estimate.value, 1474);
      assert.equal(data.homeLinks.value, 1606);
      assert.match(data.homeLinks.sourceUrl, /cold-link-lock\.json$/);
    }
    const start = reservations;
    for (const response of [
      await call("/structure?" + new URLSearchParams({ url }), {}, env),
      await call("/structure", post({ url }), env),
    ]) {
      assert.equal(response.status, 200);
      const result = await response.json();
      checkSchema("StructureResponse", result);
      assert.deepEqual(result.data, data);
    }
    const request = {
      jsonrpc: "2.0",
      method: "tools/call",
      params: { name: source.structureTool.name, arguments: { url } },
      id: 7,
    };
    const remote = await mcp(new Request(origin + "/mcp", post(request)), env);
    const { result } = await remote.json();
    assert.deepEqual(result.structuredContent, data);
    assert.deepEqual(JSON.parse(result.content[0].text), data);
    assert.equal(reservations - start, 3);
  }
  const original = reservations;
  for (const input of [
    {},
    { url: "example.org/report" },
    { url: "user:secret@ameow.xyz" },
    { url: "ameow.xyz", pv: 12 },
    { url: "ameow.xyz?secret=1" },
    { url: "ameow.xyz#" },
    { url: "ameow.xyz/report/.." },
  ]) {
    const response = await call("/structure", post(input), env);
    await failure(response, 400, "invalid_request");
  }
  assert.equal(reservations, original);
  assert.equal(network.mock.callCount(), 0);
});
