// Exact-host records shared by HTTP and both MCP transports. A missed host
// never falls through to a public counter or to a related publisher.
import catalog from "../data/cold-catalog.json" with { type: "json" };
import { normalizeTarget, Problem } from "../public-url.js";

const repo = "https://github.com/MounasCat/traffic-watch";
export const structureTool = {
  name: "estimate_from_structure",
  description:
    "Read the saved November 2026 estimate for one exact hostname. Uses homepage and sitemap structure without a target traffic counter. Distinguish controls and replays from pre-recorded trials. Use estimate for scoring. Activity, article count and public link estimates are exploratory. Missing data never means zero.",
  inputSchema: {
    type: "object",
    additionalProperties: false,
    required: ["url"],
    properties: {
      url: {
        type: "string",
        minLength: 1,
        maxLength: 512,
        description:
          "Public hostname or homepage without credentials, query or fragment.",
      },
    },
  },
  annotations: {
    readOnlyHint: true,
    destructiveHint: false,
    idempotentHint: true,
    openWorldHint: false,
  },
};

function provenanceOf(batch) {
  if (batch === "replay") return "replay";
  return ["control", "03", "04"].includes(batch) ? "control" : "locked";
}

export function structureSnapshot(input) {
  const uri = normalizeTarget(input);
  // URL() resolves dot segments and drops empty query delimiters. Require
  // a literal homepage so "host/secret/.." cannot silently become "host".
  if (
    input.length > 512 ||
    uri.pathname !== "/" ||
    !/^(?:https?:\/\/)?[^@/?#]+\/?$/iu.test(input.trim())
  )
    throw new Problem("只接受域名或公开首页。");
  const domain = uri.hostname;
  const scope = {
    domain,
    month: catalog.month,
    metric: "pageviews",
    scope: "exact-host",
  };
  if (!Object.hasOwn(catalog.sites, domain))
    return { ...scope, status: "unavailable", reason: "outside-snapshot" };
  const record = catalog.sites[domain];
  const [commit, file] = catalog.sources[record.batch];
  const source = {
    provenance: provenanceOf(record.batch),
    capturedDayUTC: record.day,
    sourceUrl: repo + "/blob/" + commit + "/data/studies/" + file,
  };
  if (!record.estimate)
    return {
      ...scope,
      ...source,
      status: "abstained",
      reason: "no-estimate",
    };

  const result = {
    ...scope,
    ...source,
    status: "estimated",
    basis: record.basis,
    estimate: {
      model: "v37-structure",
      value: record.estimate,
      low: record.low,
      high: record.high,
      peers: record.peers,
    },
    caution: null,
  };
  if (record.thin) result.caution = "limited-navigation";
  else if (record.basis === "peer-center") result.caution = "shared-center";
  if (record.experimental)
    result.experimental = {
      model: "v38-cadence",
      value: record.experimental,
    };
  if (record.activity) {
    const [revision, name] = catalog.sources.activity;
    result.activity = {
      model: "v40-activity",
      value: record.activity,
      sourceUrl: repo + "/blob/" + revision + "/data/studies/" + name,
    };
  }
  if (record.inventory) {
    const [revision, name] = catalog.sources.inventory;
    result.inventory = {
      model: "v41-inventory",
      value: record.inventory.estimate,
      articles: record.inventory.articles,
      method: record.inventory.method,
      sourceUrl: repo + "/blob/" + revision + "/data/studies/" + name,
    };
  }
  if (record.homeLinks) {
    const [revision, name] = catalog.sources.homeLinks;
    result.homeLinks = {
      model: "v40-home-links",
      value: record.homeLinks,
      sourceUrl: repo + "/blob/" + revision + "/data/studies/" + name,
    };
  }
  return result;
}
