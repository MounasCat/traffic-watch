import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import { runtime } from "../scripts/runtime.mjs";
import {
  annualIndex,
  annualReport,
  benchmarkIndex,
  sectorFor,
} from "../src/cn-reports.js";
import { profileFor } from "../src/domestic.js";
import { discoverReports, directories, parsePortal } from "../src/cn-ingest.js";
import { reviewedOutcome, reviewURLs } from "../src/reviewed.js";
import { updateStatus, refreshSources } from "../src/updates.js";
import { dapUrl } from "../src/dap.js";
import reviewed from "../src/data/cn-reviewed.json" with { type: "json" };

const now = Date.parse("2026-12-23T02:00:00Z");
test("curated annual records do not change training data or republish old forecasts", () => {
  const base = benchmarkIndex();
  const rows = annualIndex();
  for (const r of reviewed) {
    const same = (other) => r.site === other.site && r.year === other.year;
    assert.ok(!base.some(same));
    assert.equal(rows.filter(same).length, 1);
    assert.equal(sectorFor(r.site), r.sector);
    const url = new URL("https://" + r.host);
    const result = annualReport(url);
    assert.equal(result.metric, "annual-pv");
    assert.equal(result.periodStart, "2025-01-01");
    assert.equal(result.asOf, "2025-12-31");
    assert.equal(profileFor(url, result).category, r.sector);
    assert.equal(profileFor(url, result).forecast, undefined);
    if (r.declaredKind) assert.notEqual(r.sector, "政府门户");
  }
  const child = spawnSync(
    process.execPath,
    [new URL("../scripts/score-reviewed.mjs", import.meta.url).pathname],
    { encoding: "utf8" },
  );
  assert.equal(child.status, 0, child.stderr);
  const audit = JSON.parse(child.stdout);
  assert.equal(audit.reports, reviewed.length);
  assert.equal(audit.points, 17);
  assert.equal(audit.under1_8, 13);
  assert.equal(audit.intervalsCovered, 27);
  assert.ok(audit.p90 > 12 && audit.max > 14);
});

test("archived links count only for the given season and cannot expand the crawl", () => {
  const url = reviewed[0].url;
  const html = '<a href="' + url + '">政府网站年度报表</a>';
  assert.deepEqual(discoverReports(html, "https://www.baoji.gov.cn/", 1, now), {
    links: [],
    covered: true,
  });
  assert.deepEqual(
    discoverReports(
      html,
      "https://www.baoji.gov.cn/",
      1,
      Date.parse("2027-02-01"),
    ),
    { links: [], covered: false },
  );
  assert.equal(
    discoverReports(
      html.replace(".gov.cn/", ".example/"),
      "https://www.baoji.gov.cn/",
      1,
      now,
    ).covered,
    false,
  );
  assert.equal(
    parsePortal(
      "（2025年度）网站名称新县人民政府首页网址https://www.newcounty.gov.cn/主办单位县政府网站类型政府门户网站政府网站标识码1234512345独立用户访问总量5网站总访问量10总数1",
      url,
      now,
    ),
    null,
  );
});

test("only a matching review can wake an old job, revised PDFs stay in conflict", async () => {
  const [url, failed] = reviewURLs(2025);
  const bytes = new TextEncoder().encode("%PDF replacement");
  assert.equal(await reviewedOutcome(url, bytes, 2026), null);
  assert.equal(await reviewedOutcome(url + "x", bytes, 2025), null);
  assert.equal(await reviewedOutcome(url, bytes, 2025), "conflict");
  const mf = runtime("reviewed", { databaseOnly: true });
  try {
    const db = await mf.getD1Database("DB");
    const migration = await readFile(
      new URL("../drizzle/0004_updates.sql", import.meta.url),
      "utf8",
    );
    for (const sql of migration.split("--> statement-breakpoint"))
      await db.prepare(sql).run();
    const later = now + 86400000;
    const insert = db.prepare(
      "INSERT OR IGNORE INTO source_jobs(url,depth,season,checked,due,outcome) VALUES(?,?,2025,?,?,?)",
    );
    await db.batch(
      [dapUrl, ...directories(now)].map((u) =>
        insert.bind(u, 0, now, later, "scanned"),
      ),
    );
    const listing = "https://www.baoji.gov.cn/reports.html";
    await db.batch([
      insert.bind(url, 1, now - 86400000, later, "unverified"),
      insert.bind(failed, 1, now - 86400000, later, "failed:http-503"),
      insert.bind(listing, 1, now - 86400000, later, "unverified"),
      insert.bind(
        "https://www.baoji.gov.cn/other.pdf",
        1,
        now - 86400000,
        later,
        "unverified",
      ),
    ]);
    const batch = await refreshSources(db, now, async (u) => {
      if (u === listing)
        return new Response('<a href="' + url + '">政府网站年度报表</a>');
      assert.equal(u, url);
      return new Response(bytes);
    });
    assert.equal(batch.checked, 2);
    const { annual } = await updateStatus(db, now);
    assert.equal(annual.review, 2);
    assert.equal(annual.conflicts, 1);
    assert.equal(annual.unverifiedPDF, 1);
    assert.equal(annual.archived, 1);
    assert.equal(annual.httpErrors, 1);
    assert.equal(annual.added, 0);
    assert.equal(
      (
        await refreshSources(db, now + 1, () => {
          throw new Error("unexpected fetch");
        })
      ).checked,
      0,
    );
  } finally {
    await mf.dispose();
  }
});

test("a dated same-site report article can follow two directories but cannot start another crawl", () => {
  const url = "https://www.bjdch.gov.cn/ztzl/wzgzndbb/";
  const link =
    "https://www.bjdch.gov.cn/ztzl/wzgzndbb/2025ndgzbb/202601/t20260114_4430839.html";
  const html =
    '<a href="' +
    link +
    '">北京市东城区人民政府网站工作年度报表（2025年度）</a>';
  assert.deepEqual(discoverReports(html, url, 2, now).links, [link]);
  for (const bad of [
    html.replace("2025年度", "2024年度"),
    html.replace("www.bjdch", "www.baoji"),
    html.replace("t20260114_4430839", "index"),
    html.replace("网站工作年度报表", "信息公开工作年度报告"),
  ])
    assert.deepEqual(discoverReports(bad, url, 2, now).links, []);
  assert.deepEqual(discoverReports(html, url, 3, now).links, []);
});
