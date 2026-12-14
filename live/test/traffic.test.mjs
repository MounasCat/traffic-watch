import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { Miniflare } from "miniflare";
import {
  collect,
  countPage,
  startSetup,
  summarize,
  firstPartyReport,
  trafficTarget,
  verifySite,
  wikiPoints,
  wikimediaRequest,
} from "../src/traffic.js";

const HOUR = 3_600_000;
const now = Date.parse("2026-12-11T05:10:00Z");

test("Wikimedia targets resolve to fixed hourly and daily pageview endpoints", () => {
  const project = wikimediaRequest(trafficTarget("zh.wikipedia.org"), now);
  assert.equal(project.bucket, "hour");
  assert.match(
    project.endpoint,
    /\/aggregate\/zh\.wikipedia\/all-access\/user\/hourly\/2026112600\/2026121023$/,
  );
  const article = wikimediaRequest(
    trafficTarget(
      "https://en.wikipedia.org/wiki/Python_(programming_language)?utm_campaign=demo",
    ),
    now,
  );
  assert.equal(article.bucket, "day");
  assert.match(
    article.endpoint,
    /\/per-article\/en\.wikipedia\/all-access\/user\/Python_\(programming_language\)\/daily/,
  );
  assert.equal(wikimediaRequest(trafficTarget("example.com"), now), null);
  assert.throws(() => trafficTarget("http://localhost"));
  assert.deepEqual(
    wikiPoints([
      { timestamp: "2026121100", views: 42 },
      { timestamp: "bad", views: 12 },
    ]),
    [{ time: Date.parse("2026-12-11T00:00:00Z"), views: 42 }],
  );
});

test("anomaly evaluation excludes the current incomplete hour and future values", () => {
  const latest = Date.parse("2026-12-11T04:00:00Z");
  const past = Array.from({ length: 8 }, (_, i) => ({
    time: latest - (8 - i) * 24 * HOUR,
    views: 100,
  }));
  const before = summarize(
    [...past, { time: latest, views: 400 }],
    "hour",
    now,
  );
  const after = summarize(
    [...past, { time: latest, views: 400 }, { time: latest + HOUR, views: 1 }],
    "hour",
    now,
  );
  assert.equal(before.anomaly.direction, "up");
  assert.deepEqual(before.anomaly, after.anomaly);
  assert.equal(after.last.time, latest);
  assert.equal(after.nearest.views, 1);
});

test("domain ownership gates collection and live reports expose actual incremented counts", async () => {
  const mf = new Miniflare({
    script: "export default {fetch(){return new Response('ok')}}",
    modules: true,
    d1Databases: { DB: "traffic" },
  });
  try {
    const db = await mf.getD1Database("DB");
    for (const file of ["0000_monitors.sql", "0001_traffic.sql"]) {
      const sql = await readFile(
        new URL(`../drizzle/${file}`, import.meta.url),
        "utf8",
      );
      for (const query of sql.split("--> statement-breakpoint"))
        await db.prepare(query).run();
    }
    const url = trafficTarget("analytics.example.com");
    const monitor = "monitor.example.org";
    assert.equal(
      (await firstPartyReport(db, url, monitor, now)).status,
      "unconnected",
    );
    const setup = await startSetup(db, url, "visitor", monitor, now);
    assert.equal(await collect(db, setup.collector_id, url.origin, now), false);
    const invalid = async () =>
      Response.json({
        Answer: [
          {
            type: 16,
            name: "wrong.example.com.",
            data: `"traffic-watch=${setup.proof}"`,
          },
        ],
      });
    await assert.rejects(verifySite(db, url, invalid, now), /尚未找到/);
    const resolve = async (dns) => {
      assert.equal(
        new URL(dns).searchParams.get("name"),
        "_traffic-watch.analytics.example.com",
      );
      return Response.json({
        Answer: [
          {
            type: 16,
            name: "_traffic-watch.analytics.example.com.",
            data: `"traffic-watch=${setup.proof}"`,
          },
        ],
      });
    };
    await verifySite(db, url, resolve, now);
    assert.equal(
      (await firstPartyReport(db, url, monitor, now)).status,
      "waiting",
    );
    assert.equal(
      await collect(db, setup.collector_id, "https://other.example.com", now),
      false,
    );
    assert.equal(await collect(db, setup.collector_id, url.origin, now), true);
    assert.equal(await collect(db, setup.collector_id, url.origin, now), true);
    const read = await firstPartyReport(db, url, monitor, now);
    assert.equal(read.summary.total, 2);
    assert.equal(read.summary.last, null);
    assert.equal(read.sourceKind, "first-party");
    await countPage(db, monitor, now - HOUR);
    assert.equal(
      (await firstPartyReport(db, trafficTarget(monitor), monitor, now)).summary
        .last.views,
      1,
    );
  } finally {
    await mf.dispose();
  }
});
