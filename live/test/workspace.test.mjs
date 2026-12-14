import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { Miniflare } from "miniflare";
import {
  weekDelta,
  normalizeSites,
  csvText,
  siteSummary,
} from "../src/workspace.js";
import { dapReports } from "../src/dap.js";
import { watch, refresh } from "../src/watch.js";
import { tranco } from "../src/rank-history.js";

test("DAP uses exact hosts and distinguishes derived results from observed sessions", () => {
  const root = dapReports(new URL("https://nasa.gov/"));
  const sub = dapReports(new URL("https://www.nasa.gov/"));
  assert.notEqual(root[0].facts[0].value, sub[0].facts[0].value);
  assert.equal(sub[1].sourceKind, "experiment");
  assert.equal(
    siteSummary("https://www.nasa.gov/", { reports: sub }).visits,
    sub[0].facts[0].value,
  );
  assert.deepEqual(dapReports(new URL("https://nasa.gov.example.org/")), []);
});

test("comparison uses exact weeks, preserves missing values and quotes CSV", () => {
  const points = Array.from({ length: 14 }, (_, i) => ({
    time: i * 86400000,
    views: i < 7 ? 20 : 30,
  }));
  assert.equal(weekDelta(points, true), -10);
  assert.equal(weekDelta(points, false), 50);
  points.splice(6, 1);
  assert.equal(weekDelta(points, true), null);
  assert.equal(weekDelta(points, false), null);
  assert.throws(() => normalizeSites(["test.org", "https://test.org/"]));
  assert.equal(
    normalizeSites(["suda.edu.cn", "nju.edu.cn"])[0],
    "https://suda.edu.cn/",
  );
  assert.equal(csvText([['"a,b"', 0, null]]), '\ufeff"""a,b""","0",""');
});

test("scheduled ranking updates deduplicate jobs, merge old days and revoke subscriptions", async () => {
  const mf = new Miniflare({
    modules: true,
    script: "export default {fetch(){return new Response()}}",
    d1Databases: { DB: "watch" },
  });
  try {
    const db = await mf.getD1Database("DB");
    for (const file of ["0002_tranco.sql", "0003_watch.sql"]) {
      const sql = await readFile(
        new URL("../drizzle/" + file, import.meta.url),
        "utf8",
      );
      for (const statement of sql.split("--> statement-breakpoint"))
        await db.prepare(statement).run();
    }
    const now = Date.parse("2026-12-13");
    const url = new URL("https://arp242.net/");
    let stamp = "2026-12-11",
      calls = 0;
    const fetcher = async (address) => {
      calls++;
      return Response.json({
        domain: new URL(address).pathname.split("/").at(-1),
        ranks: [{ date: stamp, rank: 24568 }],
      });
    };
    await tranco(url, fetcher, { db, now: now - 86400000 });
    const id = crypto.randomUUID();
    await watch(db, { id, url: url.href }, now);
    await watch(db, { id, url: url.href }, now);
    stamp = "2026-12-12";
    const result = await refresh(db, now, fetcher);
    assert.equal(result.refreshed, 7);
    assert.equal((await refresh(db, now, fetcher)).checked, 0);
    assert.equal(calls, 8);
    const history = await tranco(url, fetcher, { db, now });
    assert.equal(history.report.listing.history.length, 2);
    await watch(db, { id, remove: true }, now);
    assert.equal((await refresh(db, now + 86400000, fetcher)).checked, 6);
    assert.equal(
      (await db.prepare("SELECT count(*) AS n FROM rank_watch").first()).n,
      0,
    );
  } finally {
    await mf.dispose();
  }
});
