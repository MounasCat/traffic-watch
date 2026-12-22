// node scripts/bench-reach.mjs <trusted local git revision or reference checkout>
// Warm Node calls only, with URL parsing, data loading and display outside the timer.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { domainReach } from "../live/src/reach.js";

const cwd = fileURLToPath(new URL("../", import.meta.url));

function checkout(ref, dir) {
  if (existsSync(join(ref, "live/src/reach.js"))) return ref;
  const git = (...args) => execFileSync("git", args, { cwd, encoding: "utf8" });
  const rev = git(
    "rev-parse",
    "--verify",
    "--end-of-options",
    ref + "^{commit}",
  ).trim();
  const file = join(dir, "base.tar");
  git("archive", "--output", file, rev, "live/src", "package.json");
  execFileSync("tar", ["-xf", file, "-C", dir]);
  return dir;
}

// Evenly spaced by host name. Extra .cn, university and sparse cases exercise
// region-only intervals and abstention. The mix does not model production usage.
function sample(hosts, n) {
  const size = Math.min(hosts.length, n);
  return Array.from(
    { length: size },
    (_, i) => hosts[Math.floor(((i + 0.5) * hosts.length) / size)],
  );
}

function scenarios(result) {
  return result?.scenarios ?? [];
}

function describe(results) {
  const tally = {};
  const count = (k) => (tally[k] = (tally[k] ?? 0) + 1);
  for (const result of results) {
    if (!scenarios(result).length) count("noScenario");
    for (const r of scenarios(result)) {
      count(r.monthly ? "month" : r.original ? "legacy-" + r.key : r.key);
    }
  }
  return tally;
}

function check(url, before, after) {
  assert.equal(after?.domain, before?.domain, url.href);
  // Match the full US, regional and unchanged fallback rows, including all peers.
  const monthly = [before, after].some((r) =>
    scenarios(r).some((s) => s.monthly),
  );
  const stable = (result) =>
    scenarios(result).filter((s) => s.key !== "fr" || !monthly);
  assert.deepEqual(stable(after), stable(before), url.href);
  for (const { low, estimate, high, key } of scenarios(after)) {
    assert.ok(
      Number.isSafeInteger(low) &&
        Number.isSafeInteger(high) &&
        0 <= low &&
        low <= high,
      url.href,
    );
    if (key === "regional") assert.equal(estimate, undefined, url.href);
    else
      assert.ok(
        Number.isSafeInteger(estimate) && low <= estimate && estimate <= high,
        url.href,
      );
  }
}

function benchmark(urls, reference) {
  function time(run) {
    const start = performance.now();
    for (const url of urls) run(url);
    return (1000 * (performance.now() - start)) / urls.length;
  }

  const old = [],
    current = [];
  // Two warm-up pairs, then alternate which implementation is timed first.
  for (let i = -2; i < 10; i++) {
    const first = i % 2 === 0;
    const a = time(first ? reference : domainReach);
    const b = time(first ? domainReach : reference);
    if (i >= 0) {
      old.push(first ? a : b);
      current.push(first ? b : a);
    }
  }
  function median(values) {
    values.sort((a, b) => a - b);
    const i = values.length / 2;
    return Number(((values[i - 1] + values[i]) / 2).toFixed(2));
  }
  return {
    count: urls.length,
    beforeUsPerQuery: median(old),
    afterUsPerQuery: median(current),
  };
}

async function compare(base) {
  const { domainReach: reference, sparseHosts } = await import(
    pathToFileURL(join(base, "live/src/reach.js"))
  );
  const index = join(base, "live/src/data/reach-index.json");
  const hosts = Object.keys(
    JSON.parse(readFileSync(index, "utf8")).rows,
  ).sort();
  const names = new Set([
    ...sample(hosts, 512),
    ...sample(
      hosts.filter((h) => h.endsWith(".cn")),
      128,
    ),
    ...sample(
      hosts.filter((h) => h.endsWith(".edu.cn")),
      128,
    ),
    ...sample(sparseHosts.toSorted(), 32),
    "36kr.com",
    "v2ex.com",
    "pku.edu.cn",
    "ahjzu.edu.cn",
    "noneback.github.io",
    "unlisted.invalid",
    "v2ex.com/path",
  ]);
  const urls = [...names].map((h) => new URL("https://" + h));
  const before = urls.map((url) => reference(url));
  const after = urls.map((url) => domainReach(url));
  urls.forEach((url, i) => check(url, before[i], after[i]));
  const monthly = urls.filter((_, i) =>
    scenarios(before[i]).some((s) => s.monthly),
  );
  assert.ok(
    monthly.length,
    "Expected monthly predictions in the reference build",
  );
  console.log(
    JSON.stringify(
      {
        node: process.version,
        base: process.argv[2],
        scenarios: { before: describe(before), after: describe(after) },
        mixed: benchmark(urls, reference),
        referenceMonthly: benchmark(monthly, reference),
      },
      null,
      2,
    ),
  );
}

if (!process.argv[2])
  throw new Error("Provide a trusted local revision or reference checkout.");
const temp = mkdtempSync(join(tmpdir(), "traffic-watch-bench-"));
try {
  await compare(checkout(process.argv[2], temp));
} finally {
  rmSync(temp, { recursive: true, force: true });
}
