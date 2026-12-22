import reviewed from "./data/cn-reviewed.json" with { type: "json" };

// A reviewed cross-host report is an assertion about one exact PDF, never a
// blanket permission to ingest future files published by the same authority.
const byURL = new Map(reviewed.map((row) => [row.url, row]));
export function reviewURLs(year) {
  return reviewed.filter((row) => row.year === year).map((row) => row.url);
}

export async function reviewedOutcome(url, bytes, year) {
  const row = byURL.get(url);
  if (!row || row.year !== year) return null;
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const hash = Array.from(digest, (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
  // A rewritten attachment needs a fresh review even if its first page still parses.
  return hash === row.sha256 ? "verified" : "conflict";
}
