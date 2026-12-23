// Local, pinned evidence only. No network calls or API key are needed.
import { historyInput, monthlyHistory } from "../src/monthly-history.js";
import { historyRows } from "../src/history-export.js";
import { csvText } from "../src/export.js";
import { Problem } from "../src/public-url.js";

const usage = "Usage: node live/scripts/history.mjs HOST [YYYY-MM] [--csv]";
const args = process.argv.slice(2);
const csv = args.at(-1) === "--csv";
if (csv) args.pop();
if (args.length === 1 && args[0] === "--help") console.log(usage);
else if (args.length < 1 || args.length > 2) {
  console.error(usage);
  process.exitCode = 2;
} else {
  try {
    const { url, month } = historyInput({
      url: args[0],
      ...(args.length === 2 ? { month: args[1] } : {}),
    });
    const data = monthlyHistory(url, month);
    console.log(
      csv ? csvText(historyRows(data)) : JSON.stringify(data, null, 2),
    );
  } catch (error) {
    console.error(
      error instanceof Problem
        ? error.message
        : "Could not process the snapshot.",
    );
    process.exitCode = 1;
  }
}
