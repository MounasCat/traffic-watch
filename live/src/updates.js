import {
  decodeReport,
  directories,
  discoverReports,
  firstPage,
  parsePortal,
  savePortal,
  reportYear,
} from "./cn-ingest.js";
import { reviewedOutcome, reviewURLs } from "./reviewed.js";
import { dapUrl, initialEnd, storeDap } from "./dap.js";

const hour = 3600000;
const day = 24 * hour;
const insertJobs = (db, urls, depth, now) =>
  db
    .prepare(
      "INSERT OR IGNORE INTO source_jobs(url,depth,season) SELECT value,?,? FROM json_each(?)",
    )
    .bind(depth, reportYear(now), JSON.stringify(urls));

async function download(url, fetcher) {
  const dap = url === dapUrl;
  const response = await fetcher(url, {
    redirect: "manual",
    signal: AbortSignal.timeout(dap ? 18000 : 8000),
    headers: {
      Accept: dap ? "application/json" : "text/html, application/pdf",
    },
  });
  if (!response.ok || !response.body) throw Error("http-" + response.status);
  const limit = dap ? 16000000 : 3000000;
  const chunks = [];
  let size = 0;
  for await (const chunk of response.body) {
    size += chunk.byteLength;
    if (size > limit) throw Error("size");
    chunks.push(chunk);
  }
  const bytes = new Uint8Array(size);
  let at = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, at);
    at += chunk.length;
  }
  return bytes;
}

async function ingest(db, { url, depth }, now, fetcher) {
  const bytes = await download(url, fetcher);
  const decoder = new TextDecoder();
  if (url === dapUrl)
    return storeDap(db, JSON.parse(decoder.decode(bytes)), now);
  const pdf = decoder.decode(bytes.slice(0, 4)) === "%PDF";
  if (!pdf && /\.pdf$/i.test(url)) throw Error("format");
  if (pdf) {
    const result = await reviewedOutcome(url, bytes, reportYear(now));
    if (result) return result;
  }
  const text = pdf ? await firstPage(bytes) : decodeReport(bytes);
  const row = parsePortal(text, url, now);
  if (row) return savePortal(db, row);
  if (pdf) return "unverified";
  // A government information-disclosure annual report is a different form.
  if (
    /<title[^>]*>\s*政府信息公开(?:工作)?年(?:度)?报/.test(text) &&
    !/网站工作年度报表|网站年度工作报表/.test(text)
  )
    return "excluded";
  if (!/(?:网站.{0,16}年[度报]|年度报表|政府网.{0,10}工作年|\.pdf)/i.test(text))
    throw Error("format");
  const { links, covered } = discoverReports(text, url, depth, now);
  if (links.length) await insertJobs(db, links, depth + 1, now).run();
  if (depth && !links.length) return covered ? "archived" : "unverified";
  return "scanned";
}

export async function updateStatus(db, now = Date.now()) {
  const rows = await db.batch([
    db
      .prepare(
        `SELECT count(*) AS total, max(checked) AS checked, max(succeeded) AS succeeded,
      count(CASE WHEN outcome LIKE 'failed:%' THEN 1 END) AS failed,
      count(CASE WHEN outcome='archived' THEN 1 END) AS archived,
      count(CASE WHEN outcome='verified' THEN 1 END) AS verified,
      count(CASE WHEN outcome='conflict' THEN 1 END) AS conflicts,
      count(CASE WHEN outcome='unverified' AND lower(url) LIKE '%.pdf' THEN 1 END) AS unverifiedPDF,
      count(CASE WHEN outcome LIKE 'failed:http-%' THEN 1 END) AS httpErrors,
      count(CASE WHEN outcome='excluded' THEN 1 END) AS excluded,
      count(CASE WHEN outcome IN ('conflict','unverified') THEN 1 END) AS review
      FROM source_jobs WHERE url<>?`,
      )
      .bind(dapUrl),
    db.prepare("SELECT count(*) AS added FROM cn_extra"),
    db
      .prepare("SELECT checked,succeeded,outcome FROM source_jobs WHERE url=?")
      .bind(dapUrl),
    db.prepare("SELECT period,matched FROM dap_blocks WHERE id=0"),
    db
      .prepare(
        `SELECT count(CASE WHEN due<=? THEN 1 END) AS pending,
      count(CASE WHEN outcome='running' AND due>? THEN 1 END) AS inFlight FROM source_jobs`,
      )
      .bind(now, now),
  ]);
  const [cn, count, dap, latest, queue] = rows.map((r) => r.results[0]);
  return {
    annual: { ...cn, ...count },
    dap: { period: initialEnd, ...latest, ...dap },
    ...queue,
  };
}

// There are no caller-supplied targets, values or override flags. The UPDATE
// leases one batch at a time so independent triggers cannot parse PDFs
// concurrently in the same Worker. An interrupted batch expires in two minutes.
export async function refreshSources(db, now = Date.now(), fetcher = fetch) {
  const roots = directories(now);
  await db.batch([
    db
      .prepare("DELETE FROM source_jobs WHERE season < ? AND url<>?")
      .bind(reportYear(now), dapUrl),
    insertJobs(db, [dapUrl, ...roots], 0, now),
    // Recheck only unresolved legacy entries. Keep the regular lease and
    // upstream retry timers. Never mark a job successful without fetching it.
    db
      .prepare(
        `UPDATE source_jobs SET due=0 WHERE season=? AND depth>0
      AND outcome='unverified' AND failures=0 AND due>?
      AND (url IN (SELECT value FROM json_each(?)) OR
        (lower(url) NOT LIKE '%.pdf' AND checked<?))`,
      )
      .bind(
        reportYear(now),
        now,
        JSON.stringify(reviewURLs(reportYear(now))),
        Date.UTC(2026, 11, 22, 17, 35),
      ),
    // A terminated Worker cannot run a catch block. Delay interrupted documents
    // so that one oversized PDF cannot starve the rest of the daily queue.
    db
      .prepare(
        `UPDATE source_jobs SET failures=failures+1,
      outcome=CASE WHEN failures>=1 THEN 'unverified' ELSE 'failed:interrupted' END,
      due=CASE WHEN failures>=1 THEN ? ELSE ? END
      WHERE outcome='running' AND due<=? AND depth>0`,
      )
      .bind(Date.UTC(reportYear(now) + 2, 0, 1), now + 20 * hour, now),
  ]);
  const lease = now + 120000;
  const { results: jobs } = await db
    .prepare(
      `UPDATE source_jobs SET due=?, outcome='running'
    WHERE NOT EXISTS (SELECT 1 FROM source_jobs WHERE outcome='running' AND due>?)
    AND url IN (
    SELECT url FROM (SELECT url,due,depth,
    row_number() OVER (PARTITION BY lower(url) LIKE '%.pdf' ORDER BY due,url) AS n
    FROM source_jobs WHERE due<=?)
    WHERE lower(url) NOT LIKE '%.pdf' OR n<=2
    ORDER BY url=? DESC,due,depth,url LIMIT 6
  ) AND due<=? RETURNING url,depth,failures`,
    )
    .bind(lease, now, now, dapUrl, now)
    .all();
  const counts = { checked: jobs.length, failed: 0, added: 0, review: 0 };
  async function processJob(job) {
    let outcome;
    try {
      outcome = await ingest(db, job, now, fetcher);
    } catch (e) {
      outcome =
        "failed:" +
        (/^(http-\d{3}|coverage|size|older|duplicate|format)$/.test(e.message)
          ? e.message
          : "upstream");
    }
    const fail = outcome.startsWith("failed:");
    const review = ["unverified", "conflict"].includes(outcome);
    if (fail) counts.failed++;
    if (review) counts.review++;
    if (outcome === "added") counts.added++;
    const season = new Date(now + 8 * hour).getUTCMonth() < 2;
    let due =
      now +
      (job.url === dapUrl || fail || season ? 20 * hour : 7 * day - 4 * hour);
    if (fail && job.failures >= 2 && job.url !== dapUrl)
      due = now + 7 * day - 4 * hour;
    if (
      job.depth &&
      ["verified", "added", "conflict", "archived"].includes(outcome)
    )
      due = Date.UTC(reportYear(now) + 2, 0, 1);
    await db
      .prepare(
        `UPDATE source_jobs SET due=?,checked=?,outcome=?,
      failures=?, succeeded=CASE WHEN ? THEN ? ELSE succeeded END WHERE url=? AND due=?`,
      )
      .bind(
        due,
        now,
        outcome,
        fail ? job.failures + 1 : 0,
        Number(!fail && !review),
        now,
        job.url,
        lease,
      )
      .run();
  }
  // Avoid parsing PDFs and the much larger DAP export at the same time.
  await Promise.all(
    jobs
      .filter((j) => j.url !== dapUrl && !/\.pdf$/i.test(j.url))
      .map(processJob),
  );
  for (const job of jobs.filter(
    (j) => j.url === dapUrl || /\.pdf$/i.test(j.url),
  ))
    await processJob(job);
  const status = await updateStatus(db, now);
  return {
    ...counts,
    pending: status.pending,
    inFlight: status.inFlight,
    dap: status.dap,
  };
}
