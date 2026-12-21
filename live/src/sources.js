import { communityReport } from "./cn-sites.js";
import { disclosureReport } from "./disclosures.js";
import { domainReach } from "./reach.js";
import { auditedMonth } from "./sector-report.js";
import { campusReport } from "./campus.js";
import { wikiMonth } from "./wiki-month.js";
import { profileFor, portalEstimate } from "./domestic.js";
import { dailyCounter } from "./counter-report.js";
import { annualReportFor } from "./cn-reports.js";
import { dapReportsFor } from "./dap.js";
import {
  estimatedMonths,
  requestJson,
  simpleAnalytics,
} from "./public-analytics.js";
import { domainReferences } from "./domain-references.js";
import { registeredDomain } from "./domain-rank.js";
import { serviceResults } from "./service-providers.js";
import { selectReports } from "./report-order.js";

export { registeredDomain, findRank } from "./domain-rank.js";
import { firstPartyReport, wikiTraffic, wikimediaRequest } from "./traffic.js";

const wikiAbout =
  "https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html";
const similarAbout =
  "https://developers.similarweb.com/reference/total-traffic";
const about = (source, status) => ({ source, status });

async function similarWeb(url, now, key, fetcher) {
  if (!key) return { status: "disabled" };
  const domain = registeredDomain(url.hostname);
  const endpoint = new URL(
    `https://api.similarweb.com/v1/website/${domain}/total-traffic-and-engagement/visits`,
  );
  // Drop the in-progress month and keep a short comparable window.
  const date = new Date(now);
  const month = (offset) =>
    new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() - offset, 1))
      .toISOString()
      .slice(0, 7);
  endpoint.search = new URLSearchParams({
    api_key: key,
    start_date: month(6),
    end_date: month(1),
    granularity: "monthly",
    main_domain_only: "true",
  }).toString();
  const result = await requestJson(fetcher, endpoint);
  if (result.status !== "ready") return result;
  const points = estimatedMonths(result.data);
  if (!points.length) return { status: "missing" };
  const nearest = points.at(-1);
  return {
    status: "ready",
    report: {
      status: "ready",
      url: `${url.origin}/`,
      metric: "estimated-visits",
      bucket: "month",
      source: "Similarweb API",
      sourceKind: "estimate",
      measuredHost: domain,
      sourceUrl: similarAbout,
      points,
      summary: {
        last: nearest,
        nearest,
        recent: nearest.views,
        total: points.reduce((sum, { views }) => sum + views, 0),
        anomaly: null,
      },
    },
  };
}

export async function resolveTraffic(db, url, host, options = {}) {
  const {
    now = Date.now(),
    similarwebKey = "",
    config = {},
    fetcher = (address, init) => fetch(address, init),
  } = options;
  const sources = [];
  const reports = [];
  const externalEstimateUrl = `https://www.similarweb.com/website/${registeredDomain(url.hostname)}/`;
  const references =
    options.scope === "traffic"
      ? []
      : domainReferences(url, fetcher, { db, now });
  if (options.scope === "references") {
    const rows = await references;
    const meta = {
      profile: profileFor(url, null, { referencesOnly: true }),
      url: url.href,
      targetUrl: url.href,
      externalEstimateUrl,
      status: "missing",
      points: [],
      sources: rows.map(({ report, ...row }) => row),
    };
    return selectReports(
      meta,
      rows.map((row) => row.report),
    );
  }
  const wiki = wikimediaRequest(url, now);
  const external = serviceResults(url, { now, fetcher, config });
  const first = firstPartyReport(db, url, host, now);
  const published = wiki
    ? wikiTraffic(wiki).catch(() => ({ status: "unavailable" }))
    : Promise.resolve(null);
  const publicData = simpleAnalytics(url, now, fetcher);
  const estimated = similarWeb(url, now, similarwebKey, fetcher);
  const [local, wikipedia, analytics, estimates, platform, referenceRows] =
    await Promise.all([
      first,
      published,
      publicData,
      estimated,
      external,
      references,
    ]);
  if (wikipedia) {
    sources.push(about("Wikimedia Pageviews", wikipedia.status));
    if (wikipedia.status === "ready")
      reports.push({ ...wikipedia, metric: "pageviews", sourceUrl: wikiAbout });
  }
  const archived = wikiMonth(url, now);
  if (archived) {
    sources.push(about(archived.source, archived.status));
    reports.push(archived);
  }
  sources.push(about("站点授权统计", local.status));
  if (local.status === "ready") reports.push({ ...local, metric: "pageviews" });
  const certified = auditedMonth(url, now);
  if (certified) {
    reports.push(certified);
    sources.push(about(certified.source, "ready"));
  }
  const counter = dailyCounter(url, now);
  if (counter) {
    reports.push(counter);
    sources.push(about(counter.source, "ready"));
  }
  const community = communityReport(url);
  if (community) {
    reports.push(community);
    sources.push(about(community.source, "ready"));
  }
  const evidence = disclosureReport(url);
  if (evidence) {
    reports.push(evidence);
    sources.push(about(evidence.source, "ready"));
  }
  const annual = campusReport(url) ?? (await annualReportFor(db, url));
  if (annual) {
    reports.push(annual);
    sources.push(about(annual.source, "ready"));
  }
  const profile = profileFor(url, annual);
  const reach = domainReach(url);
  const estimatedPortal = portalEstimate(url, profile);
  if (estimatedPortal) {
    reports.push(estimatedPortal);
    sources.push(about(estimatedPortal.source, "ready"));
  }
  for (const report of await dapReportsFor(db, url)) {
    sources.push(about(report.source, "ready"));
    reports.push(report);
  }
  sources.push(about("Simple Analytics", analytics.status));
  reports.push(analytics.report);
  sources.push(about("Similarweb API", estimates.status));
  reports.push(estimates.report);
  for (const {
    source,
    status,
    report,
    browser,
    upstreamStatus,
    requestError,
  } of [...platform, ...referenceRows]) {
    sources.push({ source, status, browser, upstreamStatus, requestError });
    reports.push(report);
  }
  const status = sources.some((row) => row.status === "unavailable")
    ? "retry"
    : wiki && local.status !== "waiting"
      ? "missing"
      : local.status;
  return selectReports(
    {
      ...local,
      ...(reach ? { reach } : {}),
      profile,
      status,
      sources,
      targetUrl: url.href,
      externalEstimateUrl,
    },
    reports,
  );
}
