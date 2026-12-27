import assert from "node:assert/strict";
import test from "node:test";
import { mcp } from "../src/server/mcp.js";

const endpoint = "https://monitor.example.org/mcp";
const rpc = (method, params, id = 0) => ({
  jsonrpc: "2.0",
  id,
  method,
  params,
});
const call = (args) =>
  rpc("tools/call", { name: "query_traffic", arguments: args });
function post(message, headers = {}, env = {}) {
  const request = new Request(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: typeof message === "string" ? message : JSON.stringify(message),
  });
  return mcp(request, env);
}

test("MCP negotiates initialization, discovery and tool metadata without D1", async () => {
  const params = {
    clientInfo: { name: "test", version: "1" },
    capabilities: {},
  };
  for (const version of [
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "unsupported",
  ]) {
    const res = await post(
      rpc("initialize", { ...params, protocolVersion: version }, "init"),
    );
    const { result, id } = await res.json();
    assert.equal(id, "init");
    assert.equal(
      result.protocolVersion,
      version === "unsupported" ? "2025-11-25" : version,
    );
    assert.deepEqual(result.capabilities, { tools: {} });
    assert.equal(result.serverInfo.name, "traffic-watch");
  }
  const discovery = await post(rpc("server/discover"));
  assert.deepEqual((await discovery.json()).result, {
    supportedVersions: ["2026-07-28"],
    capabilities: { tools: {} },
  });
  const ping = await post(rpc("ping"), {
    Origin: new URL(endpoint).origin,
    "Content-Type": "Application/JSON; charset=utf-8",
  });
  assert.deepEqual(await ping.json(), { id: 0, jsonrpc: "2.0", result: {} });
  const list = await post(rpc("tools/list"), {
    "MCP-Protocol-Version": "2026-07-28",
  });
  const { tools } = (await list.json()).result;
  assert.equal(tools.length, 4);
  assert.equal(tools[3].name, "estimate_from_structure");
  assert.equal(tools[3].annotations.openWorldHint, false);
  assert.equal(tools[2].name, "monthly_pageviews");
  assert.deepEqual(tools[2].inputSchema.required, ["url"]);
  assert.equal(tools[2].annotations.openWorldHint, false);
  assert.equal(tools[1].name, "compare_pageviews");
  assert.equal(tools[1].annotations.readOnlyHint, true);
  assert.equal(tools[1].inputSchema.properties.urls.maxItems, 20);
  assert.equal(tools[1].inputSchema.additionalProperties, false);
  assert.equal(tools[0].name, "query_traffic");
  assert.equal(tools[0].annotations.readOnlyHint, true);
  assert.deepEqual(tools[0].inputSchema.required, ["url"]);
  assert.equal(tools[0].inputSchema.additionalProperties, false);
});

test("notifications have no body or query side effects", async () => {
  const db = { prepare: test.mock.fn() };
  for (const method of [
    "notifications/initialized",
    "notifications/cancelled",
    "tools/call",
  ]) {
    const notification = { ...call({ url: "example.org" }), method };
    delete notification.id;
    const res = await post(notification, {}, { DB: db });
    assert.equal(res.status, 202);
    assert.equal(await res.text(), "");
  }
  assert.equal(db.prepare.mock.callCount(), 0);
});

test("MCP transport validates origin, protocol, request shape and size before dispatch", async () => {
  for (const method of ["GET", "HEAD", "DELETE"]) {
    const res = await mcp(new Request(endpoint, { method }), {});
    assert.equal(res.status, 405);
    assert.equal(res.headers.get("Allow"), "POST");
    assert.equal(await res.text(), "");
  }
  const query = call({ url: "example.org" });
  for (const [message, headers, status, code] of [
    [query, { Origin: "https://other.example.org" }, 403, -32600],
    [query, { Origin: "null" }, 403, -32600],
    [query, { "MCP-Protocol-Version": "unknown" }, 400, -32600],
    [query, { "Content-Type": "text/plain" }, 415, -32600],
    [query, { "Content-Type": "application/jsonp" }, 415, -32600],
    [call({ url: "测".repeat(1400) }), {}, 413, -32600],
    ["{", {}, 400, -32700],
    [[query], {}, 400, -32600],
    [null, {}, 400, -32600],
    [{ ...query, jsonrpc: "1.0" }, {}, 400, -32600],
    [{ ...query, id: null }, {}, 400, -32600],
    [{ ...query, id: false }, {}, 400, -32600],
    [{ ...query, id: 1.5 }, {}, 400, -32600],
  ]) {
    const res = await post(message, headers);
    assert.equal(res.status, status);
    const parsed = await res.json();
    assert.equal(parsed.error.code, code);
    assert.equal(parsed.jsonrpc, "2.0");
    assert.equal(parsed.id, null);
    assert.equal(res.headers.get("Cache-Control"), "no-store");
  }
});

test("protocol errors stay distinct from URL validation and do not echo inputs", async () => {
  for (const [message, code] of [
    [rpc("unknown"), -32601],
    [rpc("initialize", {}), -32602],
    [rpc("tools/list", []), -32602],
    [rpc("tools/call", {}), -32602],
    [rpc("tools/call", { name: "unknown" }), -32601],
    [call({}), -32602],
    [call({ url: 42 }), -32602],
    [call({ url: "example.org", token: "secret" }), -32602],
  ]) {
    const res = await post(message);
    assert.equal(res.status, 200);
    const parsed = await res.json();
    assert.equal(parsed.id, 0);
    assert.equal(parsed.error.code, code);
    assert.doesNotMatch(JSON.stringify(parsed), /secret/);
  }
  const rejected = await post(
    call({ url: "http://alice:secret@example.org/" }),
  );
  const { result } = await rejected.json();
  assert.equal(result.isError, true);
  assert.doesNotMatch(result.content[0].text, /secret|alice/);
  const failure = await post(
    call({ url: "example.org" }),
    {},
    {
      DB: {
        prepare() {
          throw new Error("secret-provider-key");
        },
      },
    },
  );
  assert.equal(failure.status, 500);
  assert.deepEqual(await failure.json(), {
    id: 0,
    jsonrpc: "2.0",
    error: { code: -32603, message: "Internal error" },
  });
});

test("query_traffic retains measurements and sources while omitting raw time series", async (t) => {
  const now = Date.UTC(2026, 10, 16, 12);
  t.mock.method(Date, "now", () => now);
  t.mock.method(
    globalThis,
    "fetch",
    async () => new Response(null, { status: 404 }),
  );
  let budgets = 0;
  const DB = {
    prepare(sql) {
      return {
        bind(...args) {
          return {
            first: async () => null,
            async all() {
              if (sql.includes("request_budget")) {
                assert.match(args[0], /^api:query:/);
                budgets++;
                return { results: [{ bucket: args[0], count: 2 }] };
              }
              assert.match(sql, /FROM traffic_hourly/);
              return {
                results: [
                  { hour: now - 3600000, views: 12 },
                  { hour: now, views: 2 },
                ],
              };
            },
          };
        },
      };
    },
  };
  const res = await post(
    call({ url: "monitor.example.org/?private=secret#fragment" }),
    { "MCP-Protocol-Version": "2025-11-25" },
    { DB },
  );
  assert.equal(res.status, 200);
  const parsed = await res.json();
  assert.equal(budgets, 1);
  assert.equal(parsed.id, 0);
  assert.doesNotMatch(JSON.stringify(parsed), /secret|fragment/);
  const data = JSON.parse(parsed.result.content[0].text);
  assert.equal(data.targetUrl, "https://monitor.example.org/");
  assert.equal(data.metric, "pageviews");
  assert.equal(data.sourceKind, "first-party");
  assert.equal(data.summary.total, 14);
  assert.equal(data.buckets, 2);
  assert.equal(data.reports[0].buckets, 2);
  for (const row of [data, ...data.reports])
    assert.equal(Object.hasOwn(row, "points"), false);
  for (const source of data.sources)
    assert.deepEqual(Object.keys(source), ["source", "status"]);

  const next = await post(call({ url: "36kr.com" }), {}, { DB });
  const report = JSON.parse((await next.json()).result.content[0].text);
  const wide = report.reach.scenarios.find((row) => row.wide);
  assert.ok(wide.high > 100 * wide.low);
  assert.equal(wide.estimate, null);
  assert.equal(budgets, 2);
});

test("batch tool shape errors precede storage and private invalid values stay out of tool errors", async () => {
  const DB = { prepare: test.mock.fn() };
  for (const args of [
    { url: "site.org" },
    { urls: "site.org" },
    { urls: ["site.org"], extra: true },
  ]) {
    const reply = await post(
      rpc("tools/call", { name: "compare_pageviews", arguments: args }),
      {},
      { DB },
    );
    assert.equal((await reply.json()).error.code, -32602);
  }
  const invalid = await post(
    rpc("tools/call", {
      name: "compare_pageviews",
      arguments: {
        urls: ["www.nasa.gov", "https://credential:secret@site.org"],
      },
    }),
    {},
    { DB },
  );
  const body = await invalid.json();
  assert.equal(body.result.isError, true);
  assert.doesNotMatch(JSON.stringify(body), /secret|credential|site.org|nasa/);
  assert.equal(DB.prepare.mock.callCount(), 0);
});
