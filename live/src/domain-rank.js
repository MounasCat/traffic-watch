import { getDomain } from "tldts";
import ranked, { snapshot } from "./data/tranco.js";

export function registeredDomain(host) {
  return getDomain(host, { allowPrivateDomains: true }) ?? host;
}

let rankRows;
export function findRank(host) {
  rankRows ??= ranked.trimEnd().split("\n");
  let low = 0,
    high = rankRows.length - 1;
  while (low <= high) {
    const mid = (low + high) >> 1;
    const [domain, value] = rankRows[mid].split("\t", 2);
    if (domain === host) return Number(value);
    if (domain < host) low = mid + 1;
    else high = mid - 1;
  }
  return null;
}

export function ranksFor(url) {
  const root = registeredDomain(url.hostname);
  for (const host of new Set([url.hostname, root])) {
    const rank = findRank(host);
    if (rank)
      return {
        url: `${url.origin}/`,
        status: "ready",
        metric: "rank",
        source: "Tranco",
        sourceKind: "ranking",
        sourceUrl: `https://tranco-list.eu/list/${snapshot.listId}`,
        measuredHost: host,
        points: [],
        listing: { rank, ...snapshot },
      };
  }
  return null;
}
