// This endpoint is a fixed snapshot. It must not depend on provider credentials,
// current D1 observations or the availability of a third-party website.
import { domainReach } from "../reach.js";
import { evidenceFor, sourceUrl } from "../disclosures.js";
import { publication } from "../sector-report.js";
import publishers from "../data/sectors.json" with { type: "json" };
import dap from "../data/dap.json" with { type: "json" };

const calendar = {
  kind: "calendar-month",
  start: publishers.start,
  end: publishers.end,
};
const rolling = { kind: "rolling-30d", start: dap.start, end: dap.end };

// Match the reporting scope before looking up an estimate. A group's total
// cannot be assigned to one domain, and a DAP host need not cover its siblings.
function observation(url, publisher) {
  const counter = evidenceFor(url).find(
    (row) =>
      row.period === calendar.start.slice(0, 7) &&
      row.hosts?.includes(url.hostname) &&
      Number.isSafeInteger(row.monthlyPv),
  );
  if (counter)
    return {
      source: counter.kind,
      sourceUrl: sourceUrl(counter),
      hosts: counter.hosts,
      period: calendar,
      value: counter.monthlyPv,
    };
  if (publisher?.domains.length === 1)
    return {
      source: "ACPM",
      sourceUrl: "https://www.acpm.fr" + publisher.path,
      hosts: publisher.domains,
      period: calendar,
      value: publisher.pv,
    };
  if (Object.hasOwn(dap.hosts, url.hostname))
    return {
      source: "DAP",
      sourceUrl: dap.source,
      hosts: [url.hostname],
      period: rolling,
      value: dap.hosts[url.hostname][1],
    };
  return null;
}

function modelName(row) {
  if (row.key === "regional") return "regional-only";
  if (row.monthly) return "compact";
  return row.original ? "global" : "regional";
}

function scenarios(reach) {
  if (reach?.prior) {
    const { source, estimate, low, high } = reach.prior;
    return [
      {
        basis: "prior-month",
        model: "prior-weekday",
        period: calendar,
        value: estimate,
        low,
        high,
        flags: [],
        sourceUrl: source,
        peers: [],
      },
    ];
  }
  if (reach?.smallSite) {
    const { estimate, low, high, caution, url } = reach.smallSite;
    const flags = [];
    if (estimate === null) flags.push("wide-interval");
    if (caution === "extrapolation") flags.push("atypical");
    if (caution === "no-map") flags.push("no-sitemap");
    return [
      {
        basis: "small-sites",
        model: "home-structure",
        ...(reach.smallSite.stress ? { stress: reach.smallSite.stress } : {}),
        period: calendar,
        value: estimate,
        low,
        high,
        flags,
        sourceUrl: url,
        peers: [],
      },
    ];
  }
  if (reach?.sitemap) {
    const { url, estimate, low, high } = reach.sitemap;
    return [
      {
        basis: "small-sites",
        model: "sitemap",
        period: calendar,
        value: estimate,
        low,
        high,
        flags: [],
        sourceUrl: url,
        peers: [],
      },
    ];
  }
  // Same display policy as the dashboard. Do not publish the hidden point of
  // a very wide range or invent one from the middle of a regional interval.
  return (reach?.scenarios ?? []).map((row) => {
    const us = row.key === "us";
    const flags = [];
    if (row.wide) flags.push("wide-interval");
    if (row.key === "regional") flags.push("interval-only");
    if (row.atypical) flags.push("atypical");
    if (reach.university) flags.push("includes-subdomains");
    return {
      basis: us ? "us-federal" : "fr-publishers",
      model: modelName(row),
      period: us ? rolling : calendar,
      value: row.wide || row.key === "regional" ? null : row.estimate,
      low: row.low,
      high: row.high,
      flags,
      sourceUrl: null,
      peers: row.peers.map(({ name, url }) => ({
        domain: name,
        sourceUrl: url,
      })),
    };
  });
}

export function pageviewSnapshot(url) {
  const publisher = publication(url);
  const measured = observation(url, publisher);
  const reach = measured || publisher ? null : domainReach(url);
  const estimates = scenarios(reach);
  let reason = null;
  if (!measured && !estimates.length) {
    if (publisher) reason = "group-only";
    else reason = reach ? "insufficient-signals" : "outside-coverage";
  }
  return {
    url: url.href,
    domain: reach?.domain ?? url.hostname,
    metric: "pageviews",
    status: measured
      ? "measured"
      : estimates.length
        ? "estimated"
        : "unavailable",
    observation: measured,
    estimates,
    reason,
  };
}
