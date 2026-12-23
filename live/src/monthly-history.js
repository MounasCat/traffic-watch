// A month is returned only when the source covers that entire calendar month.
// Rolling DAP windows, model estimates and annual PV have no place in this list.
import portals from "./data/portal-months.json" with { type: "json" };
import history from "./data/monthly-history.json" with { type: "json" };
import publishers from "./data/sectors.json" with { type: "json" };
import { evidenceFor, sourceUrl } from "./disclosures.js";
import { publication } from "./sector-report.js";
import { Problem } from "./public-url.js";
import { trafficTarget } from "./traffic.js";

const validMonth = /^[1-9]\d{3}-(?:0[1-9]|1[0-2])$/u;

export function historyInput(input) {
  if (
    !input ||
    typeof input !== "object" ||
    Array.isArray(input) ||
    Object.keys(input).some((key) => !["url", "month"].includes(key)) ||
    typeof input.url !== "string" ||
    input.url.length > 512 ||
    (Object.hasOwn(input, "month") &&
      (typeof input.month !== "string" || !validMonth.test(input.month)))
  )
    throw new Problem(
      "请输入网址和可选的年月。 / Expected url and an optional YYYY-MM month.",
    );
  const url = trafficTarget(input.url);
  if (url.pathname !== "/")
    throw new Problem("月度查询只接受网站首页。 / Expected a homepage.");
  return { url, month: input.month ?? null };
}

function wikiSource(host, month) {
  const [year, number] = month.split("-").map(Number);
  const days = new Date(Date.UTC(year, number, 0)).getUTCDate();
  const prefix = month.replace("-", "");
  return (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/aggregate/" +
    host +
    "/all-access/user/daily/" +
    prefix +
    "0100/" +
    prefix +
    days +
    "00"
  );
}

function evidence(url) {
  const host = url.hostname;
  // The publisher defines the portal. Its public address identifies the
  // record but cannot turn it into a measurement of a related hostname.
  if (Object.hasOwn(portals, host)) {
    const row = portals[host];
    return {
      source: row.provider,
      scope: "government-portal",
      hosts: [host],
      timeZone: null,
      attribution: row.attribution,
      termsUrl: row.terms,
      months: Object.entries(row.months).map(([month, value]) => ({
        month,
        value,
        sourceUrl: row.catalog,
        approximate: false,
      })),
    };
  }
  if (Object.hasOwn(history.projects, host)) {
    const values = history.projects[host];
    return {
      source: "Wikimedia",
      scope: "project",
      hosts: [host],
      timeZone: "UTC",
      months: history.months.flatMap((month, i) =>
        values[i] === null
          ? []
          : [
              {
                month,
                value: values[i],
                sourceUrl: wikiSource(host, month),
                approximate: false,
              },
            ],
      ),
    };
  }
  // The counter may explicitly cover several hosts. For historical filings
  // require the named domain, even if today's www alias resolves to it.
  const rows = evidenceFor(url).filter(
    (row) =>
      Number.isSafeInteger(row.monthlyPv) &&
      validMonth.test(row.period) &&
      (row.hosts ? row.hosts.includes(host) : row.host === host),
  );
  if (rows.length) {
    const hosts = rows[0].hosts ?? [host];
    const counter = !!rows[0].hosts;
    // Never merge different host sets or periods from different operators.
    if (
      rows.some(
        (row) =>
          Boolean(row.hosts) !== counter ||
          row.kind !== rows[0].kind ||
          (counter &&
            (row.hosts.length !== hosts.length ||
              !hosts.every((h) => row.hosts.includes(h)))),
      )
    )
      return null;
    return {
      source: counter ? "Umami" : "SEC",
      scope: counter
        ? hosts.length === 1
          ? "host"
          : "host-set"
        : "historical-domain",
      hosts,
      timeZone: counter ? "Asia/Shanghai" : null,
      months: rows.map((row) => ({
        month: row.period,
        value: row.monthlyPv,
        sourceUrl: sourceUrl(row),
        approximate: !counter && row.value.startsWith("约"),
      })),
    };
  }
  const publisher = publication(url);
  if (!publisher) return null;
  if (publisher.domains.length !== 1) return { reason: "group-only" };
  const domain = publisher.domains[0];
  const archive = history.publishers[domain] ?? {};
  return {
    source: "ACPM",
    scope: "publisher-domain",
    hosts: [domain],
    timeZone: null,
    months: Object.entries({
      ...archive,
      [publishers.start.slice(0, 7)]: publisher.pv,
    }).map(([month, value]) => ({
      month,
      value,
      sourceUrl: "https://www.acpm.fr" + publisher.path,
      approximate: false,
    })),
  };
}

// Input has already been normalized by historyInput or the homepage router.
// An empty result always describes an absence of evidence, never zero traffic.
export function monthlyHistory(url, month = null) {
  const result = url.pathname === "/" ? evidence(url) : null;
  const months = (result?.months ?? [])
    .filter((row) => !month || row.month === month)
    .sort((a, b) => a.month.localeCompare(b.month));
  if (months.some((row, i) => i && row.month === months[i - 1].month))
    throw new Error("Conflicting monthly observations");
  return {
    url: url.href,
    metric: "pageviews",
    period: "calendar-month",
    requestedMonth: month,
    status: months.length ? "measured" : "unavailable",
    reason: months.length
      ? null
      : (result?.reason ?? (result ? "month-missing" : "outside-coverage")),
    source: result?.source ?? null,
    scope: result?.scope ?? null,
    hosts: result?.hosts ?? [],
    timeZone: result?.timeZone ?? null,
    ...(result?.attribution
      ? { attribution: result.attribution, termsUrl: result.termsUrl }
      : {}),
    months,
  };
}
