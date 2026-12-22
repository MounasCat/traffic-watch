import { normalizeTarget } from "../public-url.js";

export const limit = 4;
export const scopes = ["traffic", "references", "all"];
const key = "traffic-watch-dashboard-searches";
const maxSaved = 12;

// Reject unsupported parts before making a request or storing a search. This
// also limits the expanded URL when the browser encodes a non-ASCII path.
export function publicAddress(value) {
  const url = normalizeTarget(value);
  if (url.href.length > 512 || /[?#]/.test(url.href))
    throw Error("Invalid address");
  return url.href;
}

export function displayAddress(url) {
  const { host, pathname } = new URL(url);
  return host + (pathname === "/" ? "" : pathname);
}

export function readSearches(storage) {
  try {
    const rows = JSON.parse(storage?.getItem(key));
    if (!Array.isArray(rows)) return [];
    return rows.slice(0, maxSaved).flatMap((row) => {
      const { urls, scope } = row ?? {};
      if (
        !scopes.includes(scope) ||
        !Array.isArray(urls) ||
        !urls.length ||
        urls.length > limit
      )
        return [];
      try {
        const canonical = urls.map(publicAddress);
        return new Set(canonical).size === urls.length
          ? [{ urls: canonical, scope }]
          : [];
      } catch {
        return [];
      }
    });
  } catch {
    return [];
  }
}

export function setSearch(storage, current, search, save) {
  const others = current.filter((entry) => !sameSearch(entry, search));
  const next = save ? [search, ...others].slice(0, maxSaved) : others;
  try {
    if (next.length) storage.setItem(key, JSON.stringify(next));
    else storage.removeItem(key);
    return { next, persisted: true };
  } catch {
    return { next, persisted: false };
  }
}
export const sameSearch = (a, b) =>
  a.scope === b.scope &&
  a.urls.length === b.urls.length &&
  a.urls.every((url, i) => url === b.urls[i]);

const errors = new Map([
  [
    400,
    "Use a public domain or page without credentials or tracking parameters.",
  ],
  [403, "This deployment denied the request. Check your access."],
  [404, "The traffic endpoint is unavailable on this deployment."],
  [413, "The address is too long."],
]);
const failed = "Could not retrieve reports. Try again later.";

// Check the fields the UI relies on. Upstream messages can be private or
// localized, so the interface uses stable HTTP status codes instead.
function validReport(r) {
  return (
    r &&
    typeof r.source === "string" &&
    typeof r.metric === "string" &&
    typeof r.measuredHost === "string" &&
    typeof r.sourceKind === "string" &&
    typeof r.url === "string" &&
    (r.note == null || typeof r.note === "string") &&
    (r.ranking == null || Array.isArray(r.ranking.history)) &&
    [r.facts, r.points, r.windows, r.years, r.ranking?.history ?? []].every(
      (rows) =>
        Array.isArray(rows) &&
        rows.every((row) => row && typeof row === "object"),
    ) &&
    (r.sourceUrl == null || typeof r.sourceUrl === "string") &&
    (r.timezone == null || typeof r.timezone === "string") &&
    r.facts.every(
      (f) =>
        typeof f.label === "string" &&
        typeof f.unit === "string" &&
        (f.value == null || ["number", "string"].includes(typeof f.value)),
    )
  );
}

export async function loadTraffic(url, scope, signal, request = fetch) {
  try {
    const response = await request("/api/v1/traffic", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({ url, scope }),
      redirect: "error",
      signal,
    });
    if (response.status === 429) {
      const seconds = Number(response.headers.get("Retry-After"));
      return {
        url,
        limited: true,
        error:
          Number.isSafeInteger(seconds) && seconds > 0
            ? "Query limit reached. Try again in " + seconds + " seconds."
            : "Query limit reached. Try again in a minute.",
      };
    }
    if (!response.ok)
      return { url, error: errors.get(response.status) ?? failed };
    const { apiVersion, data } = await response.json();
    if (
      apiVersion !== "v1" ||
      data?.url !== url ||
      data.scope !== scope ||
      !["ready", "partial", "empty", "unavailable"].includes(data.status) ||
      !Array.isArray(data.sources) ||
      !data.sources.every(
        (s) => typeof s?.source === "string" && typeof s.status === "string",
      ) ||
      !Array.isArray(data.reports) ||
      !data.reports.every(validReport)
    )
      return {
        url,
        error: "This response did not match the requested report.",
      };
    return { url, data };
  } catch {
    return {
      url,
      error: signal.aborted ? "The request was interrupted." : failed,
    };
  }
}

// Two active requests keep a four-site comparison bounded. Each address is
// queried once. After a 429 even the remaining queue waits for a user action.
export async function loadSearch(search, signal, progress, request) {
  const { urls, scope } = search;
  let cursor = 0,
    completed = 0,
    limited = false;
  const results = [];
  async function next() {
    while (cursor < urls.length && !signal.aborted) {
      const index = cursor++;
      const url = urls[index];
      if (limited) {
        results[index] = {
          url,
          error: "Skipped after the query limit was reached.",
        };
      } else {
        const result = await loadTraffic(url, scope, signal, request);
        limited ||= result.limited === true;
        results[index] = result;
      }
      if (!signal.aborted) progress(++completed);
    }
  }
  await Promise.all([next(), next()]);
  return urls.map(
    (url, i) => results[i] ?? { url, error: "The request was interrupted." },
  );
}
