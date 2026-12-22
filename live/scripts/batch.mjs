// Offline stream client. It loads the checked-in snapshot only and has no
// network fallback. Never echo rejected input, even to a local error log.
import { batchHosts, batchReport } from "../src/batch-snapshot.js";
import { snapshotRows } from "../src/batch-export.js";
import { csvText } from "../src/export.js";
import { Problem } from "../src/public-url.js";
import { pageviewSnapshot } from "../src/server/estimates.js";

const help = `Usage: node live/scripts/batch.mjs [--csv] < sites.txt
Read up to 1,000 public homepages, one per line. Works offline.
Output is JSON by default. CSV retains every scenario and unavailable site.`;
async function input() {
  const chunks = [];
  let size = 0;
  for await (const part of process.stdin) {
    size += part.byteLength;
    if (size > 1024 * 1024) throw new Problem("Input exceeds 1 MiB.");
    chunks.push(part);
  }
  const text = new TextDecoder("utf-8", { fatal: true }).decode(
    Buffer.concat(chunks),
  );
  return text
    .split(/\r\n?|\n/)
    .map((row) => row.trim())
    .filter(Boolean);
}
const args = process.argv.slice(2);
if (args.length === 1 && args[0] === "--help") console.log(help);
else if (args.length > 1 || (args.length && args[0] !== "--csv")) {
  console.error(help);
  process.exitCode = 2;
} else {
  try {
    const hosts = batchHosts(await input(), 1000);
    const report = batchReport(hosts, pageviewSnapshot);
    console.log(
      args[0] === "--csv"
        ? csvText(snapshotRows(report.items))
        : JSON.stringify(report, null, 2),
    );
  } catch (error) {
    console.error(
      error instanceof Problem
        ? error.message
        : "Could not read UTF-8 input or process the snapshot.",
    );
    process.exitCode = 1;
  }
}
