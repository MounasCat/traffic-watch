import { refreshSite } from "../../scripts/refresh-traffic.mjs";
import test from "node:test";
import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import { Response } from "miniflare";
import { runtime } from "../scripts/runtime.mjs";
import {
  dailySlot,
  runClock,
  activity,
  recordBatch,
} from "../src/scheduler.js";
import { startClock } from "../scripts/clock.mjs";
import snapshot from "../src/data/dap.json" with { type: "json" };

const hour = 3600000;
const ten = Date.parse("2026-12-14T02:00:00Z");
const setup = async (t, outboundService, mode = "native") => {
  const mf = runtime("clock-test", {
    variables: { UPDATE_MODE: mode },
    outboundService,
  });
  t.after(() => mf.dispose());
  const db = await mf.getD1Database("DB");
  for (const file of (await readdir("drizzle"))
    .filter((f) => f.endsWith(".sql"))
    .sort()) {
    const text = await readFile("drizzle/" + file, "utf8");
    for (const sql of text.split("--> statement-breakpoint"))
      await db.prepare(sql).run();
  }
  return { mf, db };
};

async function provider(req) {
  const url = new URL(req.url);
  if (url.hostname === "tranco-list.eu")
    return Response.json({
      domain: url.pathname.split("/").at(-1),
      ranks: [{ date: "2026-12-13", rank: 1234 }],
    });
  if (req.url === snapshot.source)
    return Response.json({
      name: "top-100000-domains-30-days",
      taken_at: "2026-12-12T01:00:00Z",
      query: {
        dateRanges: [{ startDate: "30daysAgo", endDate: "yesterday" }],
      },
      data: Object.keys(snapshot.hosts).map((hostname) => ({
        hostname,
        visits: 10,
        pageviews: 20,
      })),
    });
  return new Response("政府网站工作年度报表");
}

test("plain HTTP runner drains real D1 jobs and an immediate repeat does not hit providers", async (t) => {
  let requests = 0;
  const { mf, db } = await setup(
    t,
    async (req) => {
      requests++;
      return provider(req);
    },
    "http",
  );
  const run = () =>
    refreshSite("https://test.invalid", {
      fetcher: (url, init) => mf.dispatchFetch(url, init),
    });
  const first = await run();
  assert.equal(first.state, "updated", JSON.stringify(first));
  assert.equal(first.ranks.refreshed, 6);
  assert.ok(first.sources.batches > 1);
  assert.equal(first.pending, 0);
  const records = await activity(db, false);
  assert.ok(
    records.lastHttp.ranks.finished && records.lastHttp.sources.finished,
  );
  assert.equal(records.lastNative, null);
  const before = requests;
  const second = await run();
  assert.equal(second.state, "not-due");
  assert.equal(requests, before);
  assert.deepEqual(await activity(db, false), records);
});

test("the app clock populates D1 before any inbound HTTP and rejects manual refreshes", async (t) => {
  let requests = 0;
  const { mf, db } = await setup(t, async (req) => {
    requests++;
    return provider(req);
  });
  const worker = await mf.getWorker();
  const dispatch = (event) => worker.scheduled(event);
  const stop = startClock(dispatch);
  await stop();
  const first = await activity(db, true);
  assert.equal(first.lastNative.summary.ranks.refreshed, 6);
  assert.ok(first.lastNative.summary.sources.checked > 0);
  assert.equal(first.lastHttp.sources, null);
  assert.equal(
    (await db.prepare("SELECT count(*) AS n FROM tranco_history").first()).n,
    6,
  );
  assert.equal(
    (await db.prepare("SELECT period FROM dap_blocks WHERE id=0").first())
      .period,
    "2026-12-11",
  );
  const before = requests;
  const again = startClock(dispatch);
  await again();
  assert.equal(requests, before);
  // Only after checking the writes do we issue the first HTTP request.
  for (const path of ["ranks", "updates"]) {
    const res = await mf.dispatchFetch(
      "https://test.invalid/api/" + path + "/refresh",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      },
    );
    assert.equal(res.status, 403);
  }
  const status = await (
    await mf.dispatchFetch("https://test.invalid/api/updates/status")
  ).json();
  assert.deepEqual(status.scheduler, first);
  const records = await (
    await mf.dispatchFetch("https://test.invalid/api/annual")
  ).json();
  assert.equal(status.annual.records, records.length);
  assert.equal(status.annual.jobs, status.annual.total);
  assert.notEqual(status.annual.jobs, records.length);
  assert.equal(requests, before);
});

test("daily clock survives overlap, restarts, queue spill and retries without a visitor", async (t) => {
  const { db } = await setup(t, async () => {
    throw Error("Unexpected request");
  });
  assert.equal(dailySlot(ten - 1), ten - 24 * hour);
  assert.equal(dailySlot(ten), ten);
  let now = ten,
    remaining = 5,
    calls = 0;
  const options = {
    clock: () => now,
    ranks: async () => {
      calls++;
      if (calls === 1) throw Error("isolated provider error");
      return { checked: 0, refreshed: 0, pending: 0 };
    },
    sources: async () => ({
      checked: remaining ? 1 : 0,
      pending: remaining ? --remaining : 0,
    }),
  };
  const pair = await Promise.all([
    runClock(db, options),
    runClock(db, options),
  ]);
  assert.equal(pair.filter(Boolean).length, 1);
  const initial = pair.find(Boolean);
  assert.equal(initial.state, "pending");
  assert.equal(initial.sources.checked, 4);
  assert.equal(initial.ranks.error, true);
  assert.equal(calls, 1);
  now += 10 * 60000;
  assert.equal((await runClock(db, options)).state, "retry");
  assert.equal(remaining, 0);
  now = ten + hour - 1;
  assert.equal(await runClock(db, options), null);
  now++;
  assert.equal((await runClock(db, options)).state, "complete");
  assert.equal((await activity(db, true)).lastNative.runAfter, ten + 24 * hour);
  now += 3 * 24 * hour;
  assert.equal((await runClock(db, options)).state, "complete");
  const native = (await activity(db, true)).lastNative;
  await recordBatch(db, "ranks", ten, { checked: 2, refreshed: 2, pending: 0 });
  await recordBatch(db, "ranks", ten + 1, { checked: 0, refreshed: 0 });
  const status = await activity(db, false);
  assert.equal(status.mode, "http");
  assert.equal(status.lastHttp.ranks.started, ten);
  assert.deepEqual(status.lastNative, native);
});

test("an abandoned lease expires and a persistent failure has bounded retries", async (t) => {
  const { db } = await setup(t, async () => {
    throw Error("Unexpected request");
  });
  let now = ten;
  await db
    .prepare(
      "INSERT INTO update_activity(channel,started,run_after) VALUES('clock',?,?)",
    )
    .bind(now, now + 600000)
    .run();
  const options = {
    clock: () => now,
    ranks: async () => ({ checked: 1, refreshed: 0, pending: 0 }),
    sources: async () => ({ checked: 0, pending: 0 }),
  };
  assert.equal(await runClock(db, options), null);
  now += 600000;
  for (const expected of ["retry", "retry", "partial"]) {
    const result = await runClock(db, options);
    assert.equal(result.state, expected);
    now += hour;
  }
  assert.equal(await runClock(db, options), null);
  assert.equal((await activity(db, true)).lastNative.runAfter, ten + 24 * hour);
});

test("a running process wakes again without an HTTP caller and stops cleanly", async () => {
  const second = Promise.withResolvers();
  let calls = 0;
  const stop = startClock(
    async () => {
      if (++calls === 2) second.resolve();
    },
    { interval: 15 },
  );
  try {
    await second.promise;
  } finally {
    await stop();
  }
  await new Promise((resolve) => setTimeout(resolve, 35));
  assert.equal(calls, 2);
});
