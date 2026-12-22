import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { runtime } from "../scripts/runtime.mjs";
import { BudgetExceeded, takeBudget } from "../src/server/budget.js";
import worker from "../dist/server/index.js";

async function database(t) {
  const mf = runtime("budget", { databaseOnly: true });
  t.after(() => mf.dispose());
  const db = await mf.getD1Database("DB");
  for (const file of ["0000_monitors.sql", "0009_budget_expiry.sql"]) {
    const migration = await readFile(
      new URL("../drizzle/" + file, import.meta.url),
      "utf8",
    );
    for (const sql of migration.split("--> statement-breakpoint"))
      await db.prepare(sql).run();
  }
  return db;
}

const request = (ip, forwarded = "unknown") =>
  new Request("https://test.invalid/", {
    headers: { "CF-Connecting-IP": ip, "X-Forwarded-For": forwarded },
  });

test("concurrent callers cannot overdraw a client or spend the shared allowance on rejection", async (t) => {
  const db = await database(t);
  const now = 111_500;
  const ip = "192.0.2.40";
  const results = await Promise.allSettled(
    Array.from({ length: 25 }, (_, i) =>
      takeBudget(db, request(ip, "192.0.2." + i), "manage", now),
    ),
  );
  assert.equal(results.filter((r) => r.status === "fulfilled").length, 20);
  for (const { reason } of results.filter((r) => r.status === "rejected")) {
    assert.ok(reason instanceof BudgetExceeded);
    assert.equal(reason.seconds, 9);
  }
  const first = (await db.prepare("SELECT * FROM request_budget").all())
    .results;
  assert.deepEqual(
    first.map((row) => row.count),
    [20, 20],
  );
  assert.ok(!JSON.stringify(first).includes(ip));
  await takeBudget(db, request("192.0.2.41"), "manage", now);
  await takeBudget(db, request(ip), "query", now);
  await takeBudget(db, request(ip), "refresh", now);
  await db
    .prepare(
      "INSERT INTO request_budget VALUES ('tracking-setup:today', 86400000, 3)",
    )
    .run();
  await takeBudget(db, request(ip), "manage", 120_000);
  const after = (
    await db.prepare("SELECT * FROM request_budget ORDER BY count").all()
  ).results;
  assert.deepEqual(
    after.map((r) => r.count),
    [1, 1, 3],
  );
  assert.ok(after.every((r) => r.expires_at > 120_000));
});

test("the last shared slot is reserved once, without leaving counters for blocked clients", async (t) => {
  const db = await database(t);
  const now = 119_999;
  await db
    .prepare(
      "INSERT INTO request_budget VALUES ('api:query:120000',120000,599)",
    )
    .run();
  const attempts = await Promise.allSettled(
    [1, 2, 3, 4].map((i) =>
      takeBudget(db, request("192.0.2." + i), "query", now),
    ),
  );
  assert.equal(attempts.filter((r) => r.status === "fulfilled").length, 1);
  assert.equal(attempts.filter((r) => r.reason?.seconds === 1).length, 3);
  const rows = await db
    .prepare("SELECT count FROM request_budget ORDER BY count")
    .all();
  assert.deepEqual(rows.results, [{ count: 1 }, { count: 600 }]);
});

test("REST and MCP share a query limit before provider work, with retry times and RPC IDs", async (t) => {
  const DB = await database(t);
  const origin = "https://test.invalid";
  const post = (path, data) =>
    new Request(origin + path, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(data),
    });
  const target = { url: "example.com" };
  const rpc = {
    jsonrpc: "2.0",
    id: 9,
    method: "tools/call",
    params: { name: "query_traffic", arguments: target },
  };
  // Use the actual built Worker. No provider tables exist, so a skipped check fails.
  const now = 111_500;
  t.mock.method(Date, "now", () => now);
  for (const [name, cap] of [
    ["query", 600],
    ["refresh", 120],
    ["manage", 120],
  ])
    await DB.prepare("INSERT INTO request_budget VALUES (?,120000,?)")
      .bind("api:" + name + ":120000", cap)
      .run();
  for (const req of [
    new Request(origin + "/api/traffic?url=example.com"),
    post("/api/traffic", { ...target, scope: "references" }),
    post("/api/watch", {}),
    post("/api/traffic/setup", { ...target, public: true }),
    post("/api/traffic/verify", { ...target, public: true }),
    post("/api/updates/refresh", {}),
    post("/api/ranks/refresh", {}),
    post("/mcp", rpc),
  ]) {
    const res = await worker.fetch(req, { DB });
    assert.equal(res.status, 429, req.url);
    assert.equal(res.headers.get("Retry-After"), "9");
    assert.equal(res.headers.get("Cache-Control"), "no-store");
    const value = await res.json();
    if (req.url.endsWith("/mcp")) {
      assert.equal(value.id, 9);
      assert.equal(value.jsonrpc, "2.0");
      assert.equal(value.error.data.retryAfter, 9);
    } else assert.match(value.error, /9 秒/);
  }
  assert.equal(
    (await worker.fetch(post("/mcp", { ...rpc, method: "tools/list" }), { DB }))
      .status,
    200,
  );
  assert.equal(
    (await worker.fetch(post("/api/traffic", { url: "" }), { DB })).status,
    400,
  );
});

test("atomic weighted reservations cannot overspend either cap on concurrent batches", async (t) => {
  const db = await database(t);
  const now = 111500;
  const req = request("192.0.2.90");
  for (const cost of [0, -1, 0.5, 61, NaN])
    await assert.rejects(takeBudget(db, req, "query", now, cost), RangeError);
  await takeBudget(db, req, "query", now, 39);
  const competing = await Promise.allSettled(
    [1, 2, 3].map(() => takeBudget(db, req, "query", now, 20)),
  );
  assert.equal(competing.filter((r) => r.status === "fulfilled").length, 1);
  const counts = async () =>
    (
      await db.prepare("SELECT count FROM request_budget ORDER BY count").all()
    ).results.map((r) => r.count);
  assert.deepEqual(await counts(), [59, 59]);
  await assert.rejects(takeBudget(db, req, "query", now, 2), BudgetExceeded);
  assert.deepEqual(await counts(), [59, 59]);
  await takeBudget(db, req, "query", now);
  assert.deepEqual(await counts(), [60, 60]);
  await db
    .prepare(
      "UPDATE request_budget SET count=599 WHERE bucket='api:query:120000'",
    )
    .run();
  await assert.rejects(
    takeBudget(db, request("192.0.2.91"), "query", now, 2),
    BudgetExceeded,
  );
  assert.deepEqual(await counts(), [60, 599]);
});

test("HTTP and MCP reserve the same per-host budget without partial results", async (t) => {
  const DB = await database(t);
  t.mock.method(Date, "now", () => 111500);
  const body = { urls: ["www.nasa.gov", "www.nih.gov"] };
  await DB.prepare(
    "INSERT INTO request_budget VALUES ('api:query:120000',120000,599)",
  ).run();
  const post = (path, payload) =>
    worker.fetch(
      new Request("https://watch.example.org" + path, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload),
      }),
      { DB },
    );
  const http = await post("/api/v1/estimates/batch", body);
  assert.equal(http.status, 429);
  assert.equal(http.headers.get("retry-after"), "9");
  assert.equal((await http.json()).error.code, "rate_limited");
  const rpc = await post("/mcp", {
    jsonrpc: "2.0",
    id: 7,
    method: "tools/call",
    params: { name: "compare_pageviews", arguments: body },
  });
  assert.equal(rpc.status, 429);
  const error = await rpc.json();
  assert.equal(error.error.data.retryAfter, 9);
  assert.equal(error.id, 7);
  assert.equal(
    (await DB.prepare("SELECT sum(count) AS n FROM request_budget").first()).n,
    599,
  );
  const single = await post("/api/v1/estimates/batch", {
    urls: ["www.nasa.gov", "WWW.NASA.GOV"],
  });
  assert.equal(single.status, 200);
  assert.equal((await single.json()).data.uniqueHosts, 1);
});
